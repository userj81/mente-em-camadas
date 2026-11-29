#!/bin/sh
# Baixa o three.js (MIT) e a cabeça de exemplo (modelo "Face Cap", usado no exemplo webgl_morphtargets_face do three.js)
# para vendor/, que fica fora do repositório. Rodar uma vez, dentro desta pasta.
set -e
V=0.187.0
T=$(mktemp -d)
curl -fsSL -o "$T/three.tgz" "https://registry.npmjs.org/three/-/three-$V.tgz"
tar -xzf "$T/three.tgz" -C "$T"
for f in build/three.module.js build/three.core.js LICENSE \
  examples/jsm/loaders/GLTFLoader.js examples/jsm/loaders/KTX2Loader.js examples/jsm/math/ColorSpaces.js \
  examples/jsm/libs/meshopt_decoder.module.js examples/jsm/libs/ktx-parse.module.js examples/jsm/libs/zstddec.module.js \
  examples/jsm/utils/WorkerPool.js examples/jsm/utils/BufferGeometryUtils.js examples/jsm/utils/SkeletonUtils.js \
  examples/jsm/environments/RoomEnvironment.js \
  examples/jsm/libs/basis/basis_transcoder.js examples/jsm/libs/basis/basis_transcoder.wasm; do
  mkdir -p "vendor/three/$(dirname "$f")" && cp "$T/package/$f" "vendor/three/$f"
done
curl -fsSL -o vendor/facecap.glb https://raw.githubusercontent.com/mrdoob/three.js/dev/examples/models/gltf/facecap.glb
rm -rf "$T"
echo "pronto: vendor/"
