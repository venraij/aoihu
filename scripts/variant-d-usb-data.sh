#!/usr/bin/env bash
# Variant D - the USB data port, with the laptop as the USB HOST.
#
# A fem-to-fem "data" (host-to-host) cable makes the laptop kernel act as the
# USB *host* and the car becomes the *device*, so the unit's own USB descriptor
# strings and any FAT volumes it presents show up on our side as kernel log
# lines and block devices. This is where the FAT32 volume named `HDD2` (root
# `MAP_DATA` tree) in docs/updates/ihu-usb-contract.md would be seen from.
#
# READ-ONLY by construction: we enumerate and mount `ro` only. No writes, no
# fsck, no dd against the car's device - the car stays untouched.
#
#   sudo ./scripts/variant-d-usb-data.sh            # snapshot + watch
#   sudo ./scripts/variant-d-usb-data.sh --mount    # + ro-mount new FAT volumes
#
set -uo pipefail
cd "$(dirname "$0")/.."
SINCE=$(date +%s)
SNAP=/tmp/usb-before.$$.txt
OUTDIR=artifacts/usb
MOUNT=0
[ "${1:-}" = "--mount" ] && MOUNT=1
[ "$(id -u)" -eq 0 ] || { echo "needs root to read the kernel log + block devices: sudo $0"; exit 1; }
mkdir -p "$OUTDIR"

lsblk -blno NAME,SIZE,FSTYPE,LABEL,TYPE > "$SNAP" 2>/dev/null
echo "== variant D: USB data port, laptop as host =="
echo "-- baseline block devices:"
cat "$SNAP"
echo
echo "-- now plug the fem-to-fem data cable into the car's data port,"
echo "   then watch. Ctrl-C stops."
echo "-- kernel USB lines (device descriptor: Manufacturer/Product/Serial):"
journalctl -k --since "@$SINCE" -f -o short-iso 2>/dev/null \
  | grep -Ei --line-buffered "usb|ueac|udot|fatsi|vfat|dos-fs" &
JID=$!

echo "-- new volumes after the handshake:"
(
  sleep 12
  while true; do
    lsblk -blno NAME,SIZE,FSTYPE,LABEL,TYPE 2>/dev/null > /tmp/usb-now.txt
    NEW=$(comm -13 "$SNAP" /tmp/usb-now.txt)
    if [ -n "$NEW" ]; then
      echo "NEW:"
      echo "$NEW"
      break
    fi
    sleep 2
  done
) &
NID=$!

trap 'kill $JID $NID 2>/dev/null
      echo; echo "log the descriptor strings you saw; they are the finding"' EXIT

if [ "$MOUNT" -eq 1 ]; then
  echo "-- ro-mounting new FAT volumes into $OUTDIR (read-only, no fsck, no writes)"
  sleep 12
  comm -13 "$SNAP" <(lsblk -blno NAME,SIZE,FSTYPE,LABEL,TYPE 2>/dev/null) |
  while read -r line; do
    dev="/dev/$(echo "$line" | awk '{print $1}')"
    fs=$(echo "$line" | awk '{print $3}')
    case "$fs" in fat*|vfat)
      mp="$OUTDIR/$(basename "$dev")"
      mkdir -p "$mp"
      mount -o ro,fshortname_lower "$dev" "$mp" && {
        echo "mounted $dev -> $mp"
        ls -la "$mp" | head -30
        find "$mp" -maxdepth 2 | head -30
        umount "$mp"
      }
      ;;
    *) echo "skipping $dev (fstype=$fs) - only FAT volumes are read" ;;
    esac
  done
fi

wait
