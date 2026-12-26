#!/bin/sh
# Builds the plugin. SDK = X-Plane SDK folder (https://developer.x-plane.com/sdk/)
cd "$(dirname "$0")" || exit 1
SDK=${SDK:-$HOME/xpsdk/SDK}
gcc -O2 -Wall -Wextra -std=gnu11 -fPIC -shared -fvisibility=hidden -DLIN=1 -DIBM=0 -DAPL=0 -DXPLM200 -DXPLM210 -DXPLM300 \
    -I"$SDK/CHeaders/XPLM" denzysound.c -o ../64/lin.xpl -ldl -lm -pthread
