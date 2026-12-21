#!/usr/bin/env python3
"""
verify_cert_sha1.py — check that a honey cert's RSA signature decodes to a
STRUCTURALLY VALID SHA-1 DigestInfo (not merely "ends with the constant we
signed with" — that circular check shipped a malformed DigestInfo once).

DER contract enforced:
  DigestInfo = SEQUENCE(0x30) len 0x1d {
      SEQUENCE(0x30) len 0x05 { OID(0x06) len 1 = 2b (1.3), NULL(0x05 00) },
      OCTET STRING(0x04) len 0x14 + 20 B
  }
Exit 0 + prints OK, else raises AssertionError. Pure stdlib + openssl for
the RSA public numbers.
"""
import base64, re, subprocess, sys

def tlv(b, i):
    tag = b[i]; pos = i + 1; first = b[pos]
    if first < 0x80:
        L = first; pos += 1
    else:
        n = first & 0x7f
        L = int.from_bytes(b[pos+1:pos+1+n], "big")
        pos += 1 + n
    return tag, pos, pos + L

def cert_parts(pem_bytes):
    m = re.search(rb"-----BEGIN CERTIFICATE-----(.*?)-----END CERTIFICATE-----",
                  pem_bytes, re.S)
    cert = base64.b64decode(re.sub(rb"\s", b"", m.group(1)))
    _, c0, c1 = tlv(cert, 0)
    i, tbs, sig = c0, None, None
    while i < c1:
        t, s, e = tlv(cert, i)
        if tbs is None:
            tbs = cert[i:e]          # full TLV incl tag+length
        if t == 0x03:
            sig = cert[s:e]          # BIT STRING content
        i = e
    sb = sig[1:] if sig[0] == 1 else sig   # drop disambiguation byte
    return tbs, sb

def rsa_pub_numbers(pem_path):
    out = subprocess.run(["openssl", "x509", "-in", pem_path, "-noout", "-text"],
                         capture_output=True, text=True, check=True).stdout
    lines = out.splitlines()
    i = next(k for k, ln in enumerate(lines) if ln.strip().startswith("Modulus:")) + 1
    hexs = ""
    while i < len(lines):
        s = lines[i].strip().rstrip(":")
        if not s:
            i += 1
            continue
        if set(s.upper()) <= set("0123456789ABCDEF:") and s:
            hexs += s.replace(":", "")
            i += 1
        else:
            break
    n = int(hexs, 16)
    j = next(k for k, ln in enumerate(lines) if ln.strip().startswith("Exponent:"))
    e = int(lines[j].split(":")[1].strip().split()[0])
    return n, e

def verify(path):
    pem = open(path, "rb").read()
    tbs, sigb = cert_parts(pem)
    n, e = rsa_pub_numbers(path)
    k = (n.bit_length() + 7) // 8
    dec = pow(int.from_bytes(sigb, "big"), e, n).to_bytes(k, "big")
    # PKCS1 v1.5: 00 01 FF.. 00 || DigestInfo
    assert dec[0] == 0 and dec[1] == 1, "bad block type"
    sep = dec.index(b"\x00", 2)
    di = dec[sep+1:]
    assert len(di) == 31, f"DigestInfo len {len(di)} != 31 (11 B DER prefix + 20 B sha1)"
    # structural DER walk (THE check that was missing)
    tag, c0, c1 = tlv(di, 0)
    assert tag == 0x30 and c1 == len(di), "outer DigestInfo SEQUENCE malformed"
    inner = [tlv(di, c0)]
    t2, s2, e2 = tlv(di, c0)
    assert t2 == 0x30, "inner AlgorithmIdentifier SEQ missing"
    oid = [tlv(di, s2)]
    t3, s3, e3 = tlv(di, s2)
    assert t3 == 0x06 and e3 - s3 == 1 and di[s3] == 0x2b, "OID 1.3 missing"
    t4, s4, e4 = tlv(di, e3)
    assert t4 == 0x05 and di[s4 - 1] == 0, "NULL missing"
    t5, s5, e5 = tlv(di, e4)
    assert t5 == 0x04 and e5 - s5 == 20, "OCTET STRING(20) missing"
    assert di[s5:e5] == __import__("hashlib").sha1(tbs).digest(), "digest mismatch"
    print(f"OK {path}: DigestInfo DER valid, digest matches TBSCertificate")

if __name__ == "__main__":
    verify(sys.argv[1] if len(sys.argv) > 1 else "artifacts/mitm/tls-honey-sha1.pem")
