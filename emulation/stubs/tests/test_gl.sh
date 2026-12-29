#!/bin/sh
# Tests both GL drivers on Linux, without a VM. Needs gcc, g++ and an EGL driver (Mesa).
set -e
cd "$(dirname "$0")"
G=../glremote
T=$(mktemp -d)
trap 'kill $PID 2>/dev/null; rm -rf "$T"' EXIT

echo "== softgl"
g++ -std=c++98 -Wall -o "$T/softgles" test_softgles.cpp ../softgl/softgles.cpp
"$T/softgles"

python3 $G/gen_gl.py
git diff --exit-code --stat -- $G/ops.inc $G/client_auto.inc $G/host_auto.inc
gcc -O2 -Wall -Wextra -Wno-sign-compare -o "$T/glhost" $G/glhost.c $G/pvr_caps.c $G/pvr_quant.c -lEGL -lGLESv2 -lm
g++ -std=c++98 -O1 -g -Wall -Wno-parentheses -o "$T/test" test_glremote.cpp $G/gles_client.cpp
truncate -s 64M "$T/ram"
"$T/glhost" --ram "$T/ram" & PID=$!
for bits in 32 16; do echo "== glremote, $bits bpp"; "$T/test" "$T/ram" $bits; done
