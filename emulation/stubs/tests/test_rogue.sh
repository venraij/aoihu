#!/bin/sh
# Rogue-profile behaviour tests, on Linux, without a VM. Needs gcc, g++ and an
# EGL driver (Mesa). Complements test_gl.sh: same harness, glhost in --rogue mode.
set -e
cd "$(dirname "$0")"
G=../glremote
T=$(mktemp -d)
trap 'kill $PID 2>/dev/null; rm -rf "$T"' EXIT

gcc -O2 -Wall -Wextra -o "$T/glhost" $G/glhost.c $G/pvr_caps.c $G/pvr_quant.c -lEGL -lGLESv2 -lm
g++ -std=c++98 -O1 -g -Wall -o "$T/test" test_glremote.cpp $G/gles_client.cpp
truncate -s 64M "$T/ram"
"$T/glhost" --rogue --ram "$T/ram" > "$T/glhost.log" 2>&1 & PID=$!
sleep 1
grep -q "profile rogue" "$T/glhost.log" || { cat "$T/glhost.log"; exit 1; }
"$T/test" "$T/ram" 32 --rogue
gcc -O2 -Wall -o "$T/quant" test_quant.c $G/pvr_quant.c -lm
"$T/quant"
