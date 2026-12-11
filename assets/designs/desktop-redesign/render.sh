#!/bin/bash
# usage: render.sh name [height]
n=$1; h=${2:-900}
google-chrome --headless=new --no-sandbox --disable-gpu --hide-scrollbars --force-device-scale-factor=2 --window-size=1440,$h --virtual-time-budget=3000 --screenshot=/workspace/brand/tincan/desktop-redesign/$n.png file:///workspace/brand/tincan/desktop-redesign/html/$n.html >/dev/null 2>&1
