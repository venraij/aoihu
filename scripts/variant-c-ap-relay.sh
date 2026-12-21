#!/usr/bin/env bash
# Variant C - our AP + our own DNS answers. No uplink needed, so this is the
# car-side default with only a phone present.
#
# READ-ONLY: the HTTP side keeps install-triggering paths blocked (no
# --allow-install), so the unit is never told to download or install.
#
#   sudo ./scripts/variant-c-ap-relay.sh            # AP + relay + capture
#   sudo ./scripts/variant-c-ap-relay.sh --undo     # remove rules, AP down
#
set -uo pipefail
cd "$(dirname "$0")/.."
IFACE="${IFACE:-wlp195s0}"
CON="${CON:-ihu-hotspot}"
SSID="${SSID:-CAR-HOTSPOT}"
# RULES env or default file: pin names to a public honeypot (see
# artifacts/mitm/rules-honeypot.txt). Defaulted on purpose: a bare `sudo
# ./scripts/variant-c-ap-relay.sh` must not silently drop the rules —
# `RULES=... sudo ...` would set them for sudo, not the script (env_reset).
RULES="${RULES:-artifacts/mitm/rules-honeypot.txt}"
HONEYPOT=""
if [ -n "$RULES" ] && [ -f "$RULES" ]; then
  HONEYPOT=$(awk '!/^[[:space:]]*#/ && NF>=3 {print $3; exit}' "$RULES")
fi
STAMP=$(date +%Y%m%d-%H%M%S)
OUT="artifacts/captures/C-$STAMP.pcap"
mkdir -p artifacts/captures

ap()  { python3 tools/hotspot_host.py --iface "$IFACE" --con "$CON" --ssid "$SSID" "$@"; }
mitm(){ python3 tools/ihu_mitm.py "$@"; }
# NM 1.58.1 hotspots use ipv4.method=shared: `nmcli -g ipv4.addresses connection
# show` returns EMPTY for them (the kernel holds the real value), so fall back
# to the radio's own inet line - accepted only if it is the hotspot pool.
island(){ a=$(nmcli -g ipv4.addresses connection show "$CON" 2>/dev/null | awk '{print $1}')
  if [ -z "$a" ]; then
    a=$(ip -4 addr show "$IFACE" | awk '/inet /{print $2}')
    case "$a" in 10.42.*) : ;; *) a= ;; esac
  fi
  printf '%s\n' "$a"
}

if [ "${1:-}" = "--undo" ]; then
  [ "$(id -u)" -eq 0 ] || { echo "sudo $0 --undo"; exit 1; }
  NET=$(island); IP=${NET:-10.42.0.1/24}; IP=${IP%%/*}
  iptables -t nat -D PREROUTING -p udp -s "${NET:-10.42.0.0/24}" --dport 53 \
      -j DNAT --to-destination "$IP:53" 2>/dev/null || echo "no udp rule"
  iptables -t nat -D PREROUTING -p tcp -s "${NET:-10.42.0.0/24}" --dport 53 \
      -j DNAT --to-destination "$IP:53" 2>/dev/null || echo "no tcp rule"
  if [ -n "$HONEYPOT" ]; then
    iptables -t nat -D PREROUTING -p tcp -s "${NET:-10.42.0.0/24}" -d "$HONEYPOT" --dport 80 -j DNAT --to-destination "$IP:80" 2>/dev/null
    iptables -t nat -D PREROUTING -p tcp -s "${NET:-10.42.0.0/24}" -d "$HONEYPOT" -j DNAT --to-destination "$IP:53" 2>/dev/null
  fi
  sysctl -w net.ipv4.conf.all.forwarding=0
  ap down
  exit 0
fi

[ "$(id -u)" -eq 0 ] || { echo "needs root (radio + iptables): sudo $0"; exit 1; }

FWD_PRIOR=$(sysctl -n net.ipv4.conf.all.forwarding 2>/dev/null || echo 0)
echo "== variant C: AP + our own DNS answers (forwarding was $FWD_PRIOR) =="
echo "-- SSID '$SSID' + the PSK printed below must be typed into the CAR by you;"
echo "   never paste the key into chat, files or commits."
ap up --wait 0 || echo "(no client joined yet - expected; keep going)"

NET=""
for i in $(seq 1 15); do
  NET=$(island) && [ -n "$NET" ] && break
  sleep 1
done
[ -n "$NET" ] || { echo "AP never got an address - hotspot is not up; aborting"
  ap down; exit 1; }
IP=${NET%%/*}
echo "-- island: $NET (router $IP) after ${i}s"

sysctl -w net.ipv4.conf.all.forwarding=1
iptables -t nat -A PREROUTING -p udp -s "$NET" --dport 53 -j DNAT --to-destination "$IP:53"
iptables -t nat -A PREROUTING -p tcp -s "$NET" --dport 53 -j DNAT --to-destination "$IP:53"
if [ -n "$HONEYPOT" ]; then
  # any TCP from the island to the pinned honeypot lands on OUR listeners:
  # http GETs (:80) to the HTTP logger, everything else to the TCP DNS side.
  iptables -t nat -A PREROUTING -p tcp -s "$NET" -d "$HONEYPOT" --dport 80 \
      -j DNAT --to-destination "$IP:80"
  iptables -t nat -A PREROUTING -p tcp -s "$NET" -d "$HONEYPOT" \
      -j DNAT --to-destination "$IP:53"
fi

echo "-- relay + logger + capture; Ctrl-C stops everything"
# Stale listeners from a crashed run hold :53/:80 and EADDRINUSE this run's
pkill -f 'ihu_mitm\.py dns' 2>/dev/null
pkill -f 'ihu_mitm\.py http' 2>/dev/null
sleep 0.5
mitm dns --addr "$IP" --listen-ip "$IP" --seed ${RULES:+--rules "$RULES"} &
DNSID=$!
mitm http --listen-ip "$IP" --port 80 &
HTTPID=$!
tcpdump -n -nn -tttt -i "$IFACE" -s 0 -w "$OUT" 'udp or tcp or icmp or arp' &
CAPID=$!

stop() {
  for p in "$DNSID" "$HTTPID" "$CAPID"; do kill "$p" 2>/dev/null; done
  iptables -t nat -D PREROUTING -p udp -s "$NET" --dport 53 -j DNAT --to-destination "$IP:53" 2>/dev/null
  iptables -t nat -D PREROUTING -p tcp -s "$NET" --dport 53 -j DNAT --to-destination "$IP:53" 2>/dev/null
  if [ -n "$HONEYPOT" ]; then
    iptables -t nat -D PREROUTING -p tcp -s "$NET" -d "$HONEYPOT" --dport 80 -j DNAT --to-destination "$IP:80" 2>/dev/null
    iptables -t nat -D PREROUTING -p tcp -s "$NET" -d "$HONEYPOT" -j DNAT --to-destination "$IP:53" 2>/dev/null
  fi
  sysctl -w net.ipv4.conf.all.forwarding="$FWD_PRIOR"
  ap down
}
trap stop EXIT INT
sleep 2
for pair in "dns $DNSID" "http $HTTPID"; do
  n=${pair%% *}; p=${pair##* }
  kill -0 "$p" 2>/dev/null || echo "!! $n listener DIED - nothing will be answered"
done

wait "$CAPID"

echo "-- what the unit asked us for:"
mitm report
echo "-- packet analysis: python3 tools/ihu_sniff.py parse --out $OUT --ap $IP"
echo "   if DNS answers but no TCP appears, the connectivity check validates the"
echo "   ANSWER itself - retry with public IPs pinned:"
echo "   python3 tools/ihu_mitm.py dns --addr $IP --rules FILE   (see --rules format)"
