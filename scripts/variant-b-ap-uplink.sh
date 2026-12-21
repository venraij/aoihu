#!/usr/bin/env bash
# Variant B - our AP, plus a real uplink, so the unit reaches REAL servers while
# every packet it sends still passes through this laptop.
#
# Needs a second path off the island: the wired interface at the desk, or a USB
# WiFi dongle in the car. One radio cannot be AP and client at once.
# UNTESTED: the routing combo below has never been exercised - doubt it first
# if DNS stops resolving.
#
# Capture is `-i any`: the answers this variant is supposed to prove are packets
# the LAPTOP sends (forwarded out the uplink), and a per-interface capture does
# not record those.
#
#   sudo ./scripts/variant-b-ap-uplink.sh            # AP + uplink + capture
#   sudo ./scripts/variant-b-ap-uplink.sh --undo     # remove rules, AP down
#
set -uo pipefail
cd "$(dirname "$0")/.."
IFACE="${IFACE:-wlp195s0}"
CON="${CON:-ihu-hotspot}"
UPDEV="${UPDEV:-enp196s0f0}"          # in the car: a dongle iface
SSID="${SSID:-CAR-HOTSPOT}"
UPADDR=$(ip -4 addr show "$UPDEV" 2>/dev/null | awk '/inet /{print $2}' | cut -d/ -f1)
FWD_PRIOR=$(sysctl -n net.ipv4.conf.all.forwarding 2>/dev/null || echo 0)

ap() { python3 tools/hotspot_host.py --iface "$IFACE" --con "$CON" --ssid "$SSID" "$@"; }

island() {  # the pool address, derived - never hardcoded
  nmcli -g ipv4.addresses connection show "$CON" 2>/dev/null | awk '{print $1}'
}

if [ "${1:-}" = "--undo" ]; then
  [ "$(id -u)" -eq 0 ] || { echo "sudo $0 --undo"; exit 1; }
  NET=$(island); IP=${NET%/*}
  echo "-- uplink island: ${NET:-none}"
  iptables -t nat -D POSTROUTING -s "${NET:-10.42.0.0/24}" -j SNAT \
      --to-source "${UPADDR:-none}" 2>/dev/null || echo "no SNAT rule matched"
  ip route del default via "${IP:-10.42.0.1}" dev "$IFACE" 2>/dev/null
  echo "-- forwarding restored to $FWD_PRIOR"
  sysctl -w net.ipv4.conf.all.forwarding="$FWD_PRIOR"
  ap down
  exit 0
fi

[ "$(id -u)" -eq 0 ] || { echo "needs root: sudo $0"; exit 1; }
[ -n "$UPADDR" ] || { echo "no address on $UPDEV: in the car, set UPDEV=<dongle iface>"; exit 1; }

echo "== variant B: AP + uplink via $UPDEV ($UPADDR), forwarding was $FWD_PRIOR =="
if ! ap up --wait 0; then
  echo "(note: up exits non-zero when no client joined yet - that is normal here)"
fi
NET=$(island); IP=${NET%/*}
[ -n "$NET" ] || { echo "AP has no address: hotspot did not come up - abort"; exit 1; }
echo "-- island network: $NET (router $IP)"

sysctl -w net.ipv4.conf.all.forwarding=1
ip route add default via "$IP" dev "$IFACE"
iptables -t nat -A POSTROUTING -s "$NET" -j SNAT --to-source "$UPADDR"

STAMP=$(date +%Y%m%d-%H%M%S); OUT="artifacts/captures/B-$STAMP.pcap"
mkdir -p artifacts/captures
cleanup() {
  echo "-- tearing down: SNAT, route, forwarding, AP"
  iptables -t nat -D POSTROUTING -s "$NET" -j SNAT --to-source "$UPADDR" 2>/dev/null
  ip route del default via "$IP" dev "$IFACE" 2>/dev/null
  sysctl -w net.ipv4.conf.all.forwarding="$FWD_PRIOR"
  ap down
}
trap cleanup EXIT INT
echo "-- capturing on ALL interfaces; Ctrl-C stops"
tcpdump -n -nn -tttt -i any -s 0 -w "$OUT" &
CPID=$!
wait $CPID

echo "-- analysis: python3 tools/ihu_sniff.py parse --out $OUT --ap $IP"
echo "   on this capture: the unit's requests come from $IP-side, the answers we"
echo "   forward leave from $UPADDR - both legs are in the same file"
