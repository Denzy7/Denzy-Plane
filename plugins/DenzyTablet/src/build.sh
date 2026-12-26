#!/bin/sh
# Builds the plugin. SDK = X-Plane SDK folder (https://developer.x-plane.com/sdk/). font.bin comes from make_font.py
cd "$(dirname "$0")" || exit 1
SDK=${SDK:-$HOME/xpsdk/SDK}
gcc -O2 -Wall -Wextra -Wno-format-truncation -std=gnu11 -fPIC -shared -fvisibility=hidden -DLIN=1 -DIBM=0 -DAPL=0 -DXPLM200 -DXPLM210 -DXPLM300 -DXPLM301 -DXPLM_DEPRECATED \
    -I"$SDK/CHeaders/XPLM" denzytablet.c -o ../64/lin.xpl -lm -lGL
