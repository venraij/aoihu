import hashlib, os, subprocess, sys, tempfile, unittest

LAB = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, LAB)

from tools import verify_cert_sha1  # noqa: E402


def openssl_ok():
    try:
        subprocess.run(["openssl", "req", "-help"], capture_output=True)
        return True
    except Exception:
        return False


class MakeCertSha1Test(unittest.TestCase):
    """The SHA-1 honey cert must carry a STRUCTURALLY VALID DigestInfo.
    (A circular check that compared against the same malformed constant it
    signed with once shipped `30 13 02 01 00 05...` — invalid DER.)"""

    def setUp(self):
        if not openssl_ok():
            self.skipTest("openssl missing")
        self.tmp = tempfile.TemporaryDirectory()
        self.base = os.path.join(self.tmp.name, "t.pem")
        subprocess.run(
            ["openssl", "req", "-x509", "-newkey", "rsa:1024", "-nodes",
             "-keyout", self.base, "-out", self.base, "-days", "5",
             "-subj", "/CN=T"],
            check=True, capture_output=True)

    def tearDown(self):
        self.tmp.cleanup()

    def _make(self):
        out = os.path.join(self.tmp.name, "sha1.pem")
        subprocess.run([sys.executable, os.path.join(LAB, "tools",
                                                     "make_cert_sha1.py"),
                        self.base, out],
                       check=True, capture_output=True)
        return out

    def test_re_signed_cert_has_valid_digest_info(self):
        out = self._make()
        # must not raise: full structural walk + digest equality
        verify_cert_sha1.verify(out)

    def test_both_algorithm_identifiers_are_sha1_oid(self):
        out = self._make()
        txt = subprocess.run(["openssl", "x509", "-in", out, "-noout", "-text"],
                             capture_output=True, text=True, check=True).stdout
        self.assertIn("1.2.840.100.65.1.3", txt)
        self.assertNotIn("sha256WithRSA", txt)

    def test_rejects_tampered(self):
        out = self._make()
        raw = bytearray(open(out, "rb").read())
        # flip one base64 char inside the cert block
        i = raw.index(b"-----BEGIN CERTIFICATE-----") + 40
        raw[i] = b"A"[0] if raw[i] != b"A"[0] else b"B"[0]
        tam = os.path.join(self.tmp.name, "tam.pem")
        open(tam, "wb").write(bytes(raw))
        with self.assertRaises(Exception):
            verify_cert_sha1.verify(tam)


if __name__ == "__main__":
    unittest.main()
