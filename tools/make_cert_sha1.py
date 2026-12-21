#!/usr/bin/env python3
"""
make_cert_sha1.py — re-sign the honey cert with SHA-1 (OpenSSL 4 refuses to
SIGN SHA-1 certs itself: "invalid digest"; only ancient clients like the IHU
legacy stack need it). Pure stdlib: parse the existing cert DER, keep the
TBSCertificate bytes, swap the AlgorithmIdentifier to sha1 (OID 1.2) and
RSA-PKCS1v15-sign the SHA-1 DigestInfo with the same private key.

    python3 tools/make_cert_sha1.py [in.pem out.pem]
"""
import base64, hashlib, re, subprocess, sys

def der_tlv(b, i):
    """return (tag, content_start, content_end) for the TLV at i"""
    tag = b[i]
    pos = i + 1
    first = b[pos]
    if first < 0x80:
        L = first
        pos += 1
    else:
        n = first & 0x7f
        L = int.from_bytes(b[pos+1:pos+1+n], "big")
        pos += 1 + n
    return tag, pos, pos + L

def der_elements(b, start, end):
    out = []
    i = start
    while i < end:
        tag, c0, c1 = der_tlv(b, i)
        out.append((tag, i, c1))   # full element = b[i:c1] (tag+length+content)
        i = c1
    return out

def main(inp, outp):
    pem = open(inp, "rb").read()
    m = re.search(rb"-----BEGIN CERTIFICATE-----(.*?)-----END CERTIFICATE-----", pem, re.S)
    cert = base64.b64decode(re.sub(rb"\s", b"", m.group(1)))
    assert cert[0] == 0x30
    tag, c0, c1 = der_tlv(cert, 0)
    elems = der_elements(cert, c0, c1)
    # [0]=TBSCertificate [1]=AlgorithmIdentifier [2]=signature BIT STRING
    tbs_full = cert[elems[0][1]:elems[0][2]]

    # AlgorithmIdentifier SEQUENCE { OID 1.2.840.100.65.1.3 (sha1WithRSA), NULL }
    alg_der = bytes.fromhex("300b06072a8648644101030500")

    # TBSCertificate ALSO carries its own AlgorithmIdentifier (telems[2]) —
    # swap that to sha1 too and rebuild the wrapper length, then sign THOSE
    # bytes (that is what a client checks against the outer algid).
    _, tbs_c0, tbs_c1 = der_tlv(tbs_full, 0)
    telems = der_elements(tbs_full, tbs_c0, tbs_c1)
    tbs_body = tbs_full[tbs_c0:telems[2][1]] + alg_der + tbs_full[telems[2][2]:tbs_c1]
    tbs_full = tbs_full[:1] + der_enc_len(len(tbs_body)) + tbs_body
    tbs = tbs_full

    # private key -> (d, n) via openssl (allowed to READ the key)
    txt = subprocess.run(["openssl", "rsa", "-in", inp, "-noout", "-text"],
                         capture_output=True, text=True, check=True).stdout
    def bignum(label):
        i = txt.index(label)
        lines = txt[i:].splitlines()[1:]
        hexs = ""
        for ln in lines:
            s = ln.strip()
            if not s or (":" in s and not set(s) <= set("0123456789ABCDEFabcdef:")):
                break
            hexs += s.replace(":", "")
        return int(hexs, 16)
    n = bignum("modulus:")
    d = bignum("privateExponent:")
    keybits = n.bit_length()
    k = (keybits + 7) // 8

    sha1 = hashlib.sha1(tbs).digest()
    # DigestInfo ::= SEQUENCE { SEQUENCE { OID 1.3 (sha1), NULL }, OCTET STRING }
    # DER prefix: 30 1d | 30 05 06 01 2b 05 00 | 04 14  (NOT 3013020100050500...)
    digest_info = bytes.fromhex("301d300506012b05000414") + sha1
    padlen = k - 3 - len(digest_info)
    em = b"\x00\x01" + b"\xff" * padlen + b"\x00" + digest_info
    sig = pow(int.from_bytes(em, "big"), d, n)
    sigb = sig.to_bytes(k, "big")
    # BIT STRING: if top bit of sig set, prepend 0x00 pad byte, pad-bits=1
    pad = 1 if (sigb[0] & 0x80) else 0
    content = (b"\x00" + sigb if pad else sigb)
    # BIT STRING: <tag><length(1+len(content))><padbits><content>
    sig_der = bytes([0x03]) + der_enc_len(1 + len(content)) + bytes([pad]) + content
    # AlgorithmIdentifier SEQUENCE { OID 1.2.840.100.65.1.3 (sha1WithRSA), NULL }
    alg_der = bytes.fromhex("300b06072a8648644101030500")
    body = tbs + alg_der + sig_der
    new_cert = bytes([0x30]) + der_enc_len(len(body)) + body

    b64 = base64.encodebytes(new_cert)
    with open(outp, "wb") as fh:
        fh.write(re.search(rb"-----BEGIN.*?-----END PRIVATE KEY-----", pem, re.S).group(0))
        fh.write(b"\n-----BEGIN CERTIFICATE-----\n" + b64 + b"-----END CERTIFICATE-----\n")
    print(f"wrote {outp}")

def der_enc_len(L):
    if L < 128:
        return bytes([L])
    hb = L.to_bytes((L.bit_length() + 7) // 8, "big")
    return bytes([0x80 | len(hb)]) + hb

if __name__ == "__main__":
    args = sys.argv[1:] or ["artifacts/mitm/tls-honey.pem", "artifacts/mitm/tls-honey-sha1.pem"]
    main(*args)
