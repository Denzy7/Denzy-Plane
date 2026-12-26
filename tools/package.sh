#!/bin/sh
# Packs the plane for flying, without the sources: build/DenzyPlane2-<version>.zip, unzip it in X-Plane's Aircraft folder.   tools/package.sh [version]
# NEED="lin win": stop if the plugins for one of these are missing
set -e
cd "$(dirname "$0")/.."; V=${1:-$(git describe --tags --always)}; D="build/pack/DenzyPlane 2"
rm -rf build/pack; mkdir -p "$D"
git ls-files -z -- . ':!blender' ':!tools' ':!CMakeLists.txt' ':!.github' ':!.gitignore' ':!.gitattributes' ':!plugins/*/src/*' ':!plugins/*/64/*' | tar cf - --null -T - | tar xf - -C "$D"
for n in DenzySound DenzyTablet DenzyRain; do
    mkdir -p "$D/plugins/$n/64"
    for o in lin win mac; do
        if [ -f "plugins/$n/64/$o.xpl" ]; then cp "plugins/$n/64/$o.xpl" "$D/plugins/$n/64/"
        else case " $NEED " in *" $o "*) echo "missing plugins/$n/64/$o.xpl"; exit 1;; *) echo "note: no $o.xpl for $n";; esac; fi
    done
done
find "$D" -type d -exec chmod 755 {} +; find "$D" -type f -exec chmod 644 {} +
rm -f "build/DenzyPlane2-$V.zip"; (cd build/pack && zip -qr "../DenzyPlane2-$V.zip" "DenzyPlane 2"); ls -l "build/DenzyPlane2-$V.zip"
