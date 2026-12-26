# The car's ACTUAL question packet (UDP DNS payload), bytes verified raw from
# artifacts/captures/ihu-20261213-173058.pcap 2026-12-15: 7 questions, RFC1035
# message compression (only _ftp._tcp.local spelled out, the rest first-label
# + 2-byte 0xC0 pointer); each record = NAME TERM TYPE(2) + 0x0001.
CAR_QM = bytes.fromhex(
 "000000000007000000000000"
 "045f667470045f746370056c6f63616c00" "0c0001"
 "045f6e6673c011" "00" "0c0001"
 "0b5f6166706f766572746370c011" "00" "0c0001"
 "045f736d62c011" "00" "0c0001"
 "095f736674702d737368c011" "00" "0c0001"
 "085f77656264617673c011" "00" "0c0001"
 "075f776562646176c011" "00" "0c0001")
