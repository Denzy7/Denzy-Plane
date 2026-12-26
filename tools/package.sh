#!/bin/sh
# Packs the plane for flying, without the sources: build/DenzyPlane2-<version>.zip, unzip it in X-Plane's Aircraft folder.   tools/package.sh [version]
# ALL=1: stop unless the plugins for Linux, Windows and Mac are all there
set -e
cd "$(dirname "$0")/.."; V=${1:-$(git describe --tags --always)}; D="build/pack/DenzyPlane 2"
rm -rf build/pack; mkdir -p "$D"
git ls-files -z -- . ':!blender' ':!tools' ':!CMakeLists.txt' ':!.github' ':!.gitignore' ':!.gitattributes' ':!plugins/*/src/*' ':!plugins/*/64/*' | tar cf - --null -T - | tar xf - -C "$D"
for n in DenzySound DenzyTablet; do
    mkdir -p "$D/plugins/$n/64"
    for o in lin win mac; do
        if [ -f "plugins/$n/64/$o.xpl" ]; then cp "plugins/$n/64/$o.xpl" "$D/plugins/$n/64/"
        elif [ -n "$ALL" ]; then echo "missing plugins/$n/64/$o.xpl"; exit 1; else echo "note: no $o.xpl for $n"; fi
    done
done
find "$D" -type d -exec chmod 755 {} +; find "$D" -type f -exec chmod 644 {} +
rm -f "build/DenzyPlane2-$V.zip"; (cd build/pack && zip -qr "../DenzyPlane2-$V.zip" "DenzyPlane 2"); ls -l "build/DenzyPlane2-$V.zip"
