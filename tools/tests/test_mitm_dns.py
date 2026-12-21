#!/usr/bin/env python3
"""Tests for the traffic interception tool in tools/ihu_mitm.py.

Covers: DNS codec (parse/answer/truncation/AAAA), rules-file validation,
the UDP intercept round-trip, the HTTP install gate + webroot containment,
and the per-subcommand port defaults that the docs rely on.

Run: python3 tools/tests/test_mitm_dns.py
"""

import ipaddress
import os
import shutil
import socket
import subprocess
import struct
import sys
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from tools import ihu_mitm as m  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TMPWEB = os.path.join(REPO, "artifacts", "mitm", "test-webroot")


def setUpModule():
    # CI clones (and the public repo) have no artifacts/ — the log and
    # webroot writes below need the directory to exist.
    os.makedirs(os.path.join(REPO, "artifacts", "mitm"), exist_ok=True)


def make_query(tid, name, qdcount=1):
    labels = b"".join(bytes([len(p)]) + p.encode() for p in name.split(".")) + b"\x00"
    return (tid + b"\x01\x20" + struct.pack("!4H", qdcount, 0, 0, 0) + labels * qdcount)


class Codec(unittest.TestCase):
    def test_query_roundtrip(self):
        q = make_query(b"\x12\x34", "cnep.volvocars.com")
        tid, name, raw, qcount = m.parse_query(q)
        self.assertEqual(tid, b"\x12\x34")
        self.assertEqual(name, "cnep.volvocars.com")
        self.assertEqual(raw, q[12:])
        self.assertEqual(qcount, 1)

    def test_answer_is_final_and_carries_our_ip(self):
        tid, name, raw, qcount = m.parse_query(
            make_query(b"\xab\xcd", "1.cep.eu.prod.c3.volvocars.com"))
        pkt = m.build_answer(tid, raw, [m.rr(name, "10.42.0.1")], qcount)
        self.assertEqual(pkt[0:2], tid)
        self.assertEqual(pkt[2] & 0x80, 0x80, "QR must be set")
        self.assertEqual(pkt[2] & 0x10, 0, "RD must be clear: final answer")
        self.assertEqual(struct.unpack("!4H", pkt[4:12]), (1, 1, 0, 0))
        self.assertIn(socket.inet_aton("10.42.0.1"), pkt, "A record points at us")
        self.assertLessEqual(len(pkt), 512)

    def test_qdcount_is_preserved(self):
        tid, name, raw, qcount = m.parse_query(make_query(b"\x07\x07", "a.test", 2))
        self.assertEqual(qcount, 2)
        pkt = m.build_answer(tid, raw, [m.rr(name, "10.42.0.1")], qcount)
        self.assertEqual(struct.unpack("!4H", pkt[4:12])[0], 2, "must echo 2 questions")

    def test_truncation_when_answer_too_big(self):
        tid, name, raw, qcount = m.parse_query(make_query(b"\x01\x02", "a.example.com"))
        many = [m.rr(name, f"10.42.0.{i}") for i in range(1, 60)]
        pkt = m.build_answer(tid, raw, many, qcount)
        self.assertLessEqual(len(pkt), 512, "UDP answers must fit 512 B")
        self.assertLess(struct.unpack("!4H", pkt[4:12])[1], len(many))
        self.assertEqual(pkt[2] & 0x20, 0x20, "TC bit lives in octet 3")

    def test_refuse_and_nxdomain(self):
        tid, name, raw, qcount = m.parse_query(make_query(b"\x09\x09", "x.test"))
        pkt = m.nxdomain(tid, raw, qcount)
        self.assertEqual(pkt[0:2], tid)
        self.assertEqual((pkt[2] & 0x0F) << 4 | pkt[3], 3, "rcode=3 NXDOMAIN")

    def test_aaaa_record(self):
        rec = m.rr("v6.test", "2001:db8::1", 60, 28)
        self.assertIn(ipaddress.ip_address("2001:db8::1").packed, rec)
        with self.assertRaises(ValueError):
            m.rr("bad.test", "10.42.0.1", 60, 5)

    def test_rules_file(self):
        import tempfile
        path = tempfile.mktemp(suffix=".txt")
        with open(path, "w") as fh:
            fh.write("cnep.volvocars.com 1 10.42.0.1 60\n")
            fh.write("events.analytics.reloadedtech.com refuse\n")
            fh.write("# comment\n")
        rules = m.load_rules(path)
        self.assertEqual(rules["cnep.volvocars.com"], ["1", "10.42.0.1", "60"])
        self.assertIsNone(rules["events.analytics.reloadedtech.com"])
        os.unlink(path)

    def test_bad_rules_fail_loudly(self):
        import tempfile
        for bad in ("cnep 1", "cnep x 10.0.0.1", "cnep 1 notanip",
                    "cnep 5 10.0.0.1", "cnep 1 10.0.0.1 abc"):
            path = tempfile.mktemp(suffix=".txt")
            with open(path, "w") as fh:
                fh.write(bad + "\n")
            with self.subTest(bad):
                with self.assertRaises(SystemExit) as ctx:
                    m.load_rules(path)
                self.assertIn(":1:", str(ctx.exception), "error names the line")
            os.unlink(path)


class UdpIntercept(unittest.TestCase):
    def test_udp_answer_comes_back(self):
        port = 15353
        log = os.path.join(REPO, "artifacts", "mitm", "test-dns.log")
        srv = m.DnsServer("127.0.0.1", port, {}, log, "127.0.0.1")
        threading.Thread(target=srv.udp_loop, daemon=True).start()
        c = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        c.bind(("127.0.0.2", 0))
        c.sendto(make_query(b"\x7f\x01", "cnep.volvocars.com"), ("127.0.0.1", port))
        c.settimeout(5)
        data, addr = c.recvfrom(4096)
        c.close()
        self.assertEqual(addr, ("127.0.0.1", port))
        self.assertEqual(data[0:2], b"\x7f\x01")
        self.assertIn(socket.inet_aton("127.0.0.1"), data)
        with open(log) as fh:
            self.assertIn("cnep.volvocars.com", fh.read())

    def test_port_clash_is_reported_not_traced(self):
        srv = m.DnsServer("127.0.0.1", 15354, {}, "/tmp/x.log", "127.0.0.1")
        with self.assertRaises(SystemExit) as ctx:
            m.DnsServer("127.0.0.1", 15354, {}, "/tmp/x.log", "127.0.0.1")
        self.assertIn("already answers", str(ctx.exception))


class HttpGate(unittest.TestCase):
    def setUp(self):
        shutil.rmtree(TMPWEB, ignore_errors=True)
        os.makedirs(os.path.join(TMPWEB, "nodes"))
        open(os.path.join(TMPWEB, "x.xml"), "wb").write(b"<ok/>")
        open(os.path.join(TMPWEB, "nodes", "51f9.xml"), "wb").write(b"<node/>")
        open(os.path.join(REPO, "artifacts", "mitm", "outside.txt"), "wb").write(b"nope")
        m.HttpLogger.root = TMPWEB
        m.HttpLogger.logpath = os.path.join(REPO, "artifacts", "mitm", "test-http.log")
        m.HttpLogger.allow_install = False
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), m.HttpLogger)
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        time.sleep(0.1)

    def tearDown(self):
        self.srv.shutdown()

    def get(self, path):
        try:
            with urllib.request.urlopen(self.base + path, timeout=5) as r:
                return r.status, r.headers.get("Content-Type"), r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.headers.get("Content-Type"), e.read()

    def test_plain_file_serves_with_type(self):
        code, ctype, body = self.get("/x.xml")
        self.assertEqual((code, ctype, body), (200, "text/xml", b"<ok/>"))

    def test_install_paths_blocked_until_flag(self):
        for p in ("/nodes/51f9.xml", "/manifests/current.xml", "/packages/a/b/7.c7z"):
            os.makedirs(os.path.dirname(os.path.join(TMPWEB, p.lstrip("/"))), exist_ok=True)
            open(os.path.join(TMPWEB, p.lstrip("/")), "wb").write(b"<x/>")
            self.assertEqual(self.get(p)[0], 403, f"{p} must be refused by default")
        m.HttpLogger.allow_install = True
        self.assertEqual(self.get("/nodes/51f9.xml")[0], 200, "flag opens it")

    def test_traversal_stays_inside_webroot(self):
        for p in ("/../outside.txt", "/%2e%2e/outside.txt", "/..%2foutside.txt",
                  "/x.xml/../../outside.txt", "//etc/passwd"):
            self.assertIn(self.get(p)[0], (403, 404), f"{p} escaped")

    def test_head_mirrors_existence(self):
        req = urllib.request.Request(self.base + "/missing.xml", method="HEAD")
        try:
            urllib.request.urlopen(req, timeout=5)
            self.fail("HEAD 200 on a missing file")
        except urllib.error.HTTPError as e:
            self.assertEqual(e.code, 404)
        req = urllib.request.Request(self.base + "/x.xml", method="HEAD")
        with urllib.request.urlopen(req, timeout=5) as r:
            self.assertEqual(r.status, 200)


class CliDefaults(unittest.TestCase):
    def test_dns_defaults_to_53_and_http_to_80(self):
        # the docs' DNAT rules target :53, so `dns` must bind 53 with no flags
        # (it binds --addr); the request logger binds --listen-ip on 80.
        tool = os.path.join(REPO, "tools", "ihu_mitm.py")
        for name, args, want in (
                ("dns", ["--addr", "127.0.0.99"], "127.0.0.99:53"),
                ("http", ["--listen-ip", "127.0.0.1"], "127.0.0.1:80")):
            out = subprocess.run([sys.executable, tool, name] + args,
                                 capture_output=True, text=True, timeout=15)
            joined = out.stdout + out.stderr
            self.assertIn(want, joined, f"{name} must default to port {want}:\n{joined}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
