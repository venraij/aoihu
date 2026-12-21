import socket, struct, sys
# self-test: send the car's REAL compressed QM query (bytes verified from the
# Dec-13 pcap, RFC1035 message compression) to the responder at :5453 and
# inspect the answer that comes back.
CAR_QM = bytes.fromhex(
 "000000000007000000000000"
 "045f667470045f746370056c6f63616c00" "0c0001"
 "045f6e6673c011" "00" "0c0001"
 "0b5f6166706f766572746370c011" "00" "0c0001"
 "045f736d62c011" "00" "0c0001"
 "095f736674702d737368c011" "00" "0c0001"
 "085f77656264617673c011" "00" "0c0001"
 "075f776562646176c011" "00" "0c0001")
u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
u.sendto(CAR_QM, ("127.0.0.1", 5453))
u.settimeout(3)
try:
    data, peer = u.recvfrom(65535)
except socket.timeout:
    print("NO ANSWER")
    sys.exit(1)
flags, qd, an = struct.unpack("!3H", data[2:8])
print(f"answer {len(data)} B flags={flags:#06x} qd={qd} an={an}")
if not (flags == 0x8400 and qd == 0 and an == 3):
    print("SELF-TEST FAILED (header)"); sys.exit(1)
i = 12
for r in range(3):
    labs = []
    while data[i]:
        ln = data[i]
        labs.append(data[i + 1:i + 1 + ln].decode())
        i += 1 + ln
    i += 1
    typ = data[i]
    cls, ttl, rdlen = struct.unpack("!HIH", data[i + 1:i + 9])
    rdata = data[i + 9:i + 9 + rdlen]
    print(f"  rec{r}: {'.'.join(labs)} type={typ:#x} class={cls:#x} "
          f"ttl={ttl} rdata={rdata!r}")
    i += 9 + rdlen
if i != len(data):
    print("SELF-TEST FAILED (walk)", i, len(data)); sys.exit(1)
print("mDNS loopback self-test OK")
