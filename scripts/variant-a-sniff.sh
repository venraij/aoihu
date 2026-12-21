#!/usr/bin/env bash
# Variant A - passive sniff: car and laptop join the SAME existing network.
#
# No AP, no iptables, nothing we create. On a phone/home network we are just a
# second client; whether we can SEE the car's packets depends on that network's
# client isolation, and the sensor is the CAPTURE, not `arp -a`: arp prints the
# ARP CACHE, which on this box is full of stale entries with no car present, so
# any arp-based pre-check is a guaranteed false positive (docs/updates/
# ihu-inplace-access.md "In-car constraint").
#
#   sudo ./scripts/variant-a-sniff.sh "iPhone hotspot"
#   sudo ./scripts/variant-a-sniff.sh NPHome_Buiten
#
set -uo pipefail
cd "$(dirname "$0")/.."
IFACE="${IFACE:-wlp195s0}"
PROFILE="${1:-}"
[ -n "$PROFILE" ] || { echo "usage: $0 '<network profile>'"; exit 2; }
STAMP=$(date +%Y%m%d-%H%M%S)
OUT="artifacts/captures/A-$STAMP.pcap"
mkdir -p artifacts/captures

echo "== variant A: join '$PROFILE' and listen =="
echo "-- the CAR must already be set to the same SSID + key (typed on the phone /"
echo "-- in the car UI); this script only joins the laptop and captures."

[ "$(id -u)" -eq 0 ] || { echo "needs root to read the wireless capture: sudo $0"; exit 1; }

echo "-- joining (fail loudly: an iPhone re-keys its hotspot per session)"
if ! nmcli con up id "$PROFILE"; then
  echo "JOIN FAILED. Saved profiles go stale: read the CURRENT SSID + key on the"
  echo "phone's Hotspot screen and refresh the profile, then re-run."
  exit 1
fi
ADDR=$(ip -4 addr show "$IFACE" | awk '/inet /{print $2}' | cut -d/ -f1)
[ -n "$ADDR" ] || { echo "joined but no address on $IFACE: not on a network"; exit 1; }
GW=$(ip -4 route get 1.1.1.1 dev "$IFACE" 2>/dev/null | awk '/via/{print $3; exit}')
echo "our address: $ADDR   gateway: ${GW:-none}   interface: $IFACE"

echo "-- capturing; Ctrl-C stops"
tcpdump -n -nn -tttt -vvv -i "$IFACE" -s 0 -w "$OUT" &
CPID=$!
trap 'kill $CPID 2>/dev/null' EXIT INT
wait $CPID

echo
echo "== verdict from the capture (this is the real sensor) =="
echo "-- foreign packets in the pcap (not ours):"
PEERS=$(tcpdump -r "$OUT" -nn 2>/dev/null | grep -v "$ADDR" | head -20)
if [ -n "$PEERS" ]; then
  echo "   FOREIGN packets ARE visible -> flat network, variant A works:"
  echo "$PEERS"
else
  echo "   only our own packets -> client isolation is ON, variant A cannot"
  echo "   observe the car on this network: use variant C in the car (or B at"
  echo "   the desk with the wire/dongle). If the car had not joined at all,"
  echo "   the pcap will also be empty - check its Wi-Fi settings and re-run."
fi
echo "-- ARP view (macs/addresses of anything seen):"
tcpdump -r "$OUT" -nn -e arp 2>/dev/null | head -12
echo "-- analysis: python3 tools/ihu_sniff.py parse --out $OUT --ap ${GW:-$ADDR}"
