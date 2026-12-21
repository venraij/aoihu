#!/usr/bin/env python3
"""
smb_dialect_probe.py — listen on TCP :139 and LOG what the SMB client sends.

Round-1 goal for the Bonjour chain is OBSERVATION, not service: if the IHU
follows our `_smb._tcp.local` answer, the first thing it sends on :139 is the
SMB1 Negotiation request — 70 bytes: 0xFF COM_NEGOTIATION, 0x02, then a
comma/0x00-terminated list of dialect candidates (LM, Win9xNT, NT, WindowsNT,
Windows95Workgroup, ..., NTLMSSPNEGREQ). The list itself tells us the WCE7
client's SMB dialect set; we do NOT have to answer correctly for the chain
question. Answers with a proper SMB1 negotiation response are optional and
left OFF by default (round 2, once pysmb tests us vs a real client).

    sudo python3 tools/smb_dialect_probe.py [--port 139] [--reply-negotiate]

Every connection: ip, port, hex dump of first bytes, and a line appended to
artifacts/mitm/smb139.log. Requires root when the port is < 1000.
"""
import argparse
import os
import socket
import sys
import threading
import time

MIDDIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "artifacts", "mitm")

def hexlog(who, blob, name="smb139.log"):
    line = blob.hex(" ")
    with open(os.path.join(MIDDIR, name), "a") as fh:
        fh.write(f"smb\t{time.time():.3f}\t{who}\t{len(blob)} B\t{line}\n")
    print(f"[{who}] {len(blob)} B: {line}", flush=True)

NEGREQ_OK = bytes.fromhex("ff720000002400") + b"\x02"  # COM_NEGOTIATION, min dialect
def serve_one(conn, ip, args):
    try:
        conn.settimeout(10)
        blob = conn.recv(160)
        hexlog(f"{ip}:{args.port}", blob, f"smb{args.port}.log")
        if args.reply_negotiate and blob[:1] == b"\xff":
            # minimal SMB1 negotiation response: COM_NEGOTIATION(0xFF), 70 B,
            # protocol=NT LM 0x02, SecurityMode=3, no sign-encryption, no
            # ExtendedSecurity -> classic SMB1 server handshake (UNTESTED
            # against this client; just the canonical 70 B reply).
            body = (bytes.fromhex("0000000000000024"
                                  "0054010200000000"
                                  "0000000000000000"
                                  "6200ffff00000000000000")
                    + b"NT LM 0x02\x00" + bytes(10))
            conn.sendall(bytes.fromhex("ff72000000460002") + body[:63])
    except Exception as e:
        print(f"[{ip}] probe error: {e}", file=sys.stderr, flush=True)
    finally:
        conn.close()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=139)
    ap.add_argument("--reply-negotiate", action="store_true",
                    help="send a classic SMB1 negotiation reply (UNTESTED)")
    args = ap.parse_args()
    if os.geteuid() != 0 and args.port < 1000:
        sys.exit("port <1000 needs root")
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("0.0.0.0", args.port))
    s.listen(8)
    print(f"SMB dialect probe listening on :{args.port}", flush=True)
    while True:
        conn, ipport = s.accept()
        threading.Thread(target=serve_one, args=(conn, ipport[0], args),
                         daemon=True).start()

if __name__ == "__main__":
    main()
