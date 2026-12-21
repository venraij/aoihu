# Variant E - the Bonjour/SMB honeypot: answer the unit's boot-time
# `_smb._tcp.local` mDNS scan with OUR instance and observe the unit's SMB
# handshake on :139.
#
# Chain (docs/updates/research-bonjour-smb-ports.md once the research agent
# lands): unit multicasts QM for _smb._tcp.local -> tools/mdns_responder.py
# answers PTR IHUShare -> unit resolves IHUShare via DNS (our :53 relay,
# --seed default answers A->us) -> unit dials TCP <us>:139 ->
# tools/smb_dialect_probe.py logs the SMB1 negotiation (OBSERVATION, not
# service; smbd is NOT started). NO car-side settings, NO telnet.
#
# Needs an IHU boot to re-arm the mDNS scan (EEL doc lever: pull+refit fuse
# 36002-3 = CD 53, wait 30 s; or ignition cycle if that recovers the unit).
#
#   sudo ./scripts/variant-e-bonjour-smb.sh            # full stack
#   sudo ./scripts/variant-e-bonjour-smb.sh --undo     # teardown
#
# READ-ONLY: nothing is ever written toward the car.
set -uo pipefail
cd "$(dirname "$0")/.."
IFACE="${IFACE:-wlp195s0}"
CON="${CON:-ihu-hotspot}"
SSID="${SSID:-CAR-HOTSPOT}"
RULES="${RULES:-artifacts/mitm/rules-honeypot.txt}"
CONF="artifacts/mitm/smb-honeypot.conf"
SHARE="artifacts/mitm/smb-share"
HONEYPOT=""
[ -f "$RULES" ] && HONEYPOT=$(awk '!/^[[:space:]]*#/ && NF>=3 {print $3; exit}' "$RULES")
# node for the TLSv1 honey server: sudo PATH has none; try user nvm + system.
NODE="$(command -v node 2>/dev/null || true)"
[ -x "$NODE" ] || NODE=$(ls -1 /home/*/.nvm/versions/node/*/bin/node /usr/local/bin/node 2>/dev/null | tail -1)
[ -x "$NODE" ] || { echo "no node binary found - :443/:8883 taps will not start"; NODE=""; }

ap()  { python3 tools/hotspot_host.py --iface "$IFACE" --con "$CON" --ssid "$SSID" "$@"; }
mitm(){ python3 tools/ihu_mitm.py "$@"; }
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
  pkill -x smbd 2>/dev/null
  pkill -f 'mdns_responder.py' 2>/dev/null
  pkill -f 'smb_dialect_probe' 2>/dev/null
  pkill -f 'tls_tap' 2>/dev/null
  pkill -f 'ihu_mitm\.py dns' 2>/dev/null
  pkill -f 'ihu_mitm\.py http' 2>/dev/null
  for spec in "-p udp --dport 53 -j DNAT --to-destination $IP:53" \
              "-p tcp --dport 53 -j DNAT --to-destination $IP:53" \
              "-p tcp --dport 139 -j DNAT --to-destination $IP:139" \
              "-p tcp --dport 443 -j DNAT --to-destination $IP:443" \
              "-p tcp --dport 8883 -j DNAT --to-destination $IP:8883"; do
    iptables -t nat -D PREROUTING -s "${NET:-10.42.0.0/24}" $spec 2>/dev/null || echo "no rule: $spec"
  done
  sysctl -w net.ipv4.conf.all.forwarding=0
  ap down
  exit 0
fi

[ "$(id -u)" -eq 0 ] || { echo "needs root (radio + ports <1000 + iptables): sudo $0"; exit 1; }
# Tailscale keeps a :443 listener alive in the tailscale0 namespace even when
# its client reports "stopped" — the tls taps then die EADDRINUSE. Stop the
# service for the run; restore it at exit ONLY if it was running before.
TAILSCALE_WAS_ON=0
if systemctl is-active --quiet tailscaled; then
  TAILSCALE_WAS_ON=1
  systemctl stop tailscaled && echo "-- tailscaled stopped for this run (:443 free for the taps)"
fi
mkdir -p artifacts/captures "$SHARE"
[ -f "$SHARE/README.txt" ] || printf 'aoihu lab SMB honeypot. If the IHU lists this share, the Bonjour chain works.\n' > "$SHARE/README.txt"

NET=""
ap up --wait 0 || echo "(no client joined yet - expected; keep going)"
for i in $(seq 1 15); do NET=$(island) && [ -n "$NET" ] && break; sleep 1; done
[ -n "$NET" ] || { echo "AP never got an address - hotspot is not up; aborting"; ap down; exit 1; }
IP=${NET%%/*}
echo "-- island: $NET (router $IP) after ${i}s"

sysctl -w net.ipv4.conf.all.forwarding=1
iptables -t nat -A PREROUTING -p udp -s "$NET" --dport 53 -j DNAT --to-destination "$IP:53"
iptables -t nat -A PREROUTING -p tcp -s "$NET" --dport 53 -j DNAT --to-destination "$IP:53"
iptables -t nat -A PREROUTING -p tcp -s "$NET" --dport 139 -j DNAT --to-destination "$IP:139" 2>/dev/null || true
# MEASURED 2026-12-15 (E-214313): after a real-DNS session the unit CACHES
# resolved IPs and TCP-dials them directly (52.18.243.11:443, 46.51.166.40:8883
# = MQTTS port) with no DNS first. Name-pinned rules don't cover those; tap
# BY dport so the cached endpoints land on the TLS honey servers
# (tools/tls_tap.py: completes handshake, logs decrypted app data).
iptables -t nat -A PREROUTING -p tcp -s "$NET" --dport 443  -j DNAT --to-destination "$IP:443" 2>/dev/null || true
iptables -t nat -A PREROUTING -p tcp -s "$NET" --dport 8883 -j DNAT --to-destination "$IP:8883" 2>/dev/null || true
if [ -n "$HONEYPOT" ]; then
  iptables -t nat -A PREROUTING -p tcp -s "$NET" -d "$HONEYPOT" --dport 80 -j DNAT --to-destination "$IP:80"
  iptables -t nat -A PREROUTING -p tcp -s "$NET" -d "$HONEYPOT" -j DNAT --to-destination "$IP:53"
fi

pkill -f 'ihu_mitm\.py dns' 2>/dev/null
pkill -f 'ihu_mitm\.py http' 2>/dev/null
pkill -x smbd 2>/dev/null
pkill -f 'mdns_responder.py' 2>/dev/null
pkill -f 'smb_dialect_probe' 2>/dev/null
pkill -f 'tls_tap' 2>/dev/null
# honey cert = SHA-224: node's OpenSSL 3.5.x refuses SHA-1-signed certs
# ("do_sigver_init: invalid digest"), while old OpenSSL ~1.0.x parses sha224WithRSA
# fine and host OpenSSL 4 signs it natively (proven e2e Dec 16)
[ -f artifacts/mitm/tls-honey-224.pem ] || openssl req -x509 -newkey rsa:2048 -sha224 -nodes \
  -keyout artifacts/mitm/tls-honey-224.pem -out artifacts/mitm/tls-honey-224.pem -days 60 -subj /CN=IHUShare 2>/dev/null
sleep 0.5

STAMP=$(date +%Y%m%d-%H%M%S)
OUT="artifacts/captures/E-$STAMP.pcap"
echo "-- mDNS + DNS + SMB honeypot + capture; Ctrl-C stops everything"
mitm dns --addr "$IP" --listen-ip "$IP" --seed ${RULES:+--rules "$RULES"} &
DNSID=$!
mitm http --listen-ip "$IP" --port 80 &
HTTPID=$!
python3 tools/mdns_responder.py &
DNS4ID=$!
python3 tools/smb_dialect_probe.py --port 139 &
SMBID=$!
"$NODE" tools/tls_tap_node.js --port 443 &
TLSID=$!
"$NODE" tools/tls_tap_node.js --port 8883 &
MQTTID=$!
tcpdump -n -nn -tttt -i "$IFACE" -s 0 -w "$OUT" 'udp or tcp or icmp or arp or ip6' &
CAPID=$!

stop() {
  for p in "$DNSID" "$HTTPID" "$DNS4ID" "$SMBID" "$TLSID" "$MQTTID" "$CAPID"; do kill "$p" 2>/dev/null; done
  iptables -t nat -D PREROUTING -p udp -s "$NET" --dport 53 -j DNAT --to-destination "$IP:53" 2>/dev/null
  iptables -t nat -D PREROUTING -p tcp -s "$NET" --dport 53 -j DNAT --to-destination "$IP:53" 2>/dev/null
  iptables -t nat -D PREROUTING -p tcp -s "$NET" --dport 139 -j DNAT --to-destination "$IP:139" 2>/dev/null
  iptables -t nat -D PREROUTING -p tcp -s "$NET" --dport 443 -j DNAT --to-destination "$IP:443" 2>/dev/null
  iptables -t nat -D PREROUTING -p tcp -s "$NET" --dport 8883 -j DNAT --to-destination "$IP:8883" 2>/dev/null
  if [ -n "$HONEYPOT" ]; then
    iptables -t nat -D PREROUTING -p tcp -s "$NET" -d "$HONEYPOT" --dport 80 -j DNAT --to-destination "$IP:80" 2>/dev/null
    iptables -t nat -D PREROUTING -p tcp -s "$NET" -d "$HONEYPOT" -j DNAT --to-destination "$IP:53" 2>/dev/null
  fi
  sysctl -w net.ipv4.conf.all.forwarding=0
  ap down
  if [ "$TAILSCALE_WAS_ON" = "1" ]; then
    systemctl start tailscaled && echo "-- tailscaled restored (it was running before this run)"
  fi
}
trap stop EXIT INT
sleep 2
for pair in "dns $DNSID" "http $HTTPID" "mdns $DNS4ID" "smbd $SMBID" "tls443 $TLSID" "mqtt8883 $MQTTID"; do
  n=${pair%% *}; p=${pair##* }
  kill -0 "$p" 2>/dev/null || echo "!! $n listener DIED - nothing will be answered"
done
echo "-- self-check (probe only logs; expect bytes in smb139.log when the unit dials in):"
echo "   tail -f artifacts/mitm/smb139.log   # round 2: serve SMB1 properly once the dialect is known (pysmb client in .venv-smb1)"
wait "$CAPID"
echo "-- pcap: python3 tools/ihu_sniff.py parse --out $OUT --ap $IP"
echo "-- SMB access log: testparm? no - check journalctl -u smbd or smbd's log, and mdns.log:"
tail -8 artifacts/network/mdns.log 2>/dev/null
