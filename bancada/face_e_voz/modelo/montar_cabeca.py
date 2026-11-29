"""Monta no Blender uma cabeça com pele, olhos, dentes, cílios, sobrancelhas e cabelo, com os 52 canais de face,
e exporta em GLB para a página do rosto.

Requisitos (gratuitos): Blender 4.2 ou mais novo, o complemento MPFB e três pacotes do MakeHuman instalados na pasta
de dados do MPFB: makehuman_system_assets, skins01 e faceunits01 (todos CC0 segundo o site do MakeHuman).

Uso:  blender --background --python montar_cabeca.py -- saida.glb [pele] [cabelo] [olhos]
"""

import os
import sys

import bmesh
import bpy

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SAIDA = os.path.abspath(args[0] if args else "cabeca.glb")
PELE = args[1] if len(args) > 1 else "callharvey3d_midtoned_female"
CABELO = args[2] if len(args) > 2 else "ponytail01"
OLHOS = args[3] if len(args) > 3 else "grey"

import addon_utils  # noqa: E402

MOD = next(m.__name__ for m in addon_utils.modules() if m.__name__.endswith(".mpfb") or m.__name__ == "mpfb")
addon_utils.enable(MOD, default_set=False)
servicos = __import__(MOD + ".services", fromlist=["x"])
from importlib import import_module  # noqa: E402

HumanService = import_module(MOD + ".services.humanservice").HumanService
TargetService = import_module(MOD + ".services.targetservice").TargetService
FaceService = import_module(MOD + ".services.faceservice").FaceService
LocationService = import_module(MOD + ".services.locationservice").LocationService
ObjectService = import_module(MOD + ".services.objectservice").ObjectService

bpy.ops.wm.read_factory_settings(use_empty=True)
addon_utils.enable(MOD, default_set=False)
DADOS = LocationService.get_user_data()


def peca(*partes):
    caminho = os.path.join(DADOS, *partes)
    if not os.path.exists(caminho):
        raise SystemExit(f"Falta a peça {caminho}. Instale os pacotes do MakeHuman na pasta de dados do MPFB.")
    return caminho


macro = TargetService.get_default_macro_info_dict()
macro.update({"gender": 0.0, "age": 0.5, "muscle": 0.45, "weight": 0.45})
base = HumanService.create_human(mask_helpers=False, detailed_helpers=False, extra_vertex_groups=True,
                                 feet_on_ground=True, scale=0.1, macro_detail_dict=macro)
TargetService.bake_targets(base)  # a forma do corpo vira a malha de repouso; sobram livres os canais da face

HumanService.set_character_skin(peca("skins", PELE, PELE + ".mhmat"), base, skin_type="GAMEENGINE",
                                material_instances=False)
PECAS = [("Eyes", ("eyes", "high-poly", "high-poly.mhclo")), ("Eyelashes", ("eyelashes", "eyelashes02", "eyelashes02.mhclo")),
         ("Eyebrows", ("eyebrows", "eyebrow001", "eyebrow001.mhclo")), ("Teeth", ("teeth", "teeth_base", "teeth_base.mhclo")),
         ("Tongue", ("tongue", "tongue01", "tongue01.mhclo")), ("Hair", ("hair", CABELO, CABELO + ".mhclo"))]
for tipo, caminho in PECAS:
    HumanService.add_mhclo_asset(peca(*caminho), base, asset_type=tipo, subdiv_levels=0, material_type="GAMEENGINE",
                                 set_up_rigging=False, interpolate_weights=False, import_subrig=False,
                                 import_weights=False)

# Cor dos olhos: troca a imagem da íris no material que o MPFB criou.
iris = bpy.data.images.load(peca("eyes", "materials", OLHOS + "_eye.png"))
for o in bpy.data.objects:
    if o.type == "MESH" and ObjectService.get_object_type(o) == "Eyes":
        for m in o.data.materials:
            for no in m.node_tree.nodes:
                if no.type == "TEX_IMAGE":
                    no.image = iris

FaceService.load_targets(base, load_microsoft_visemes=False, load_arkit_faceunits=True)
FaceService.interpolate_targets(base)

# Fica só a cabeça e o pescoço; sai a geometria auxiliar do MakeHuman.
grupos = {g.index: g.name for g in base.vertex_groups}
topo = max(v.co.z for v in base.data.vertices if any(grupos[g.group] == "body" for g in v.groups))
corte = topo - 0.31
bm = bmesh.new()
bm.from_mesh(base.data)
camada = bm.verts.layers.deform.verify()
ind_corpo = next(i for i, n in grupos.items() if n == "body")
fora = [v for v in bm.verts if ind_corpo not in v[camada] or v.co.z < corte]
bmesh.ops.delete(bm, geom=fora, context="VERTS")
bm.to_mesh(base.data)
bm.free()
for mod in list(base.modifiers):
    base.modifiers.remove(mod)

malhas = [o for o in bpy.data.objects if o.type == "MESH"]
for o in malhas:
    o.name = {"Eyes": "olhos", "Eyelashes": "cilios", "Eyebrows": "sobrancelhas", "Teeth": "dentes", "Tongue": "lingua",
              "Hair": "cabelo"}.get(ObjectService.get_object_type(o), "cabeca")
    for mod in list(o.modifiers):
        o.modifiers.remove(mod)
    for p in o.data.polygons:
        p.use_smooth = True
    print("MALHA", o.name, len(o.data.vertices), "vértices,",
          len(o.data.shape_keys.key_blocks) - 1 if o.data.shape_keys else 0, "canais")

# Origem no meio da cabeça, para a página girar o pescoço.
cab = bpy.data.objects["cabeca"]
zs = [v.co.z for v in cab.data.vertices]
centro = (min(zs) + max(zs)) / 2
bpy.context.view_layer.update()
for o in malhas:
    mundo = o.matrix_world.copy()
    o.parent = None
    o.matrix_world = mundo
    print("POSE", o.name, [round(x, 3) for x in o.location], [round(x, 3) for x in o.scale])
bpy.ops.object.select_all(action="DESELECT")
for o in malhas:
    o.select_set(True)
bpy.context.view_layer.objects.active = cab
bpy.ops.export_scene.gltf(filepath=SAIDA, export_format="GLB", use_selection=True, export_morph=True,
                          export_morph_normal=False, export_apply=False, export_yup=True, export_animations=False,
                          export_skins=False, export_image_format="AUTO")
print("EXPORTADO", SAIDA, round(os.path.getsize(SAIDA) / 1e6, 1), "MB")
