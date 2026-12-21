#!/usr/bin/env bash
# Round-2 readiness self-test WITHOUT the car and WITHOUT root:
# 1) mdns_responder answers the unit's boot-time 7-PTR-QM scan (port 5453)
# 2) smb_dialect_probe captures a legacy SMB1 negotiation request (port 13900,
#    pysmb as the SMB1-speaking client — same bytes the IHU client will send)
# The real smbd SMB1 serving test needs root (corepath) -> smb1_capability_check.sh
set -uo pipefail
cd "$(dirname "$0")/../.."
trap 'kill "${R1:-}" "${P1:-}" 2>/dev/null; rm -rf /tmp/smbcap /tmp/r2mdns.log' EXIT
mkdir -p artifacts/mitm/smb-share
[ -f artifacts/mitm/smb-share/README.txt ] || printf 'aoihu lab SMB honeypot.\n' > artifacts/mitm/smb-share/README.txt

echo "== 1. mDNS responder =="
python3 tools/mdns_responder.py --port 5453 >/tmp/mdns.out 2>&1 &
R1=$!
sleep 0.7
python3 tools/tests/_mdns_query.py || { echo "mDNS self-test FAILED"; cat /tmp/mdns.out; exit 1; }
kill "$R1" 2>/dev/null; R1=""
tail -2 artifacts/network/mdns.log 2>/dev/null

echo "== 2. SMB dialect probe =="
python3 tools/smb_dialect_probe.py --port 13900 >/tmp/probe.out 2>&1 &
P1=$!
sleep 0.7
python3 tools/tests/_probe_capture.py
kill "$P1" 2>/dev/null; P1=""
echo "-- probe log (first bytes of a SMB1 negotiation request):"
tail -2 artifacts/mitm/smb139.log 2>/dev/null
