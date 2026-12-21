import socket, sys
# round-2 test for smb_dialect_probe: send 16 marker bytes to :13900, verify
# the probe logged them verbatim (that is all the probe claims to do; a real
# SMB1 handshake test lives in smb1_capability_check.sh, which needs root).
s = socket.socket(); s.settimeout(3)
s.connect(("127.0.0.1", 13900))
s.sendall(b"\x11" * 16)
s.close()
log = open("artifacts/mitm/smb139.log").read().strip().splitlines()[-1]
blob = bytes.fromhex(log.split("\t")[-1])
if b"\x11" * 16 not in blob:
    print("PROBE DID NOT CAPTURE MARKER:", log[:200]); sys.exit(1)
print("probe captured 16 B verbatim:", log.split("\t")[:5])
