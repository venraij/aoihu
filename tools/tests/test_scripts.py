#!/usr/bin/env python3
"""Guard the shell layer: scripts must parse, must not decide from `arp -a`,
and teardown must be complete. Cheap, no root, no network."""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = sorted((ROOT / "scripts").glob("variant-*.sh"))


def check(name, ok):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    return 0 if ok else 1  # failures are counted, passes are not


def main():
    rc = 0
    for s in SCRIPTS:
        p = subprocess.run(["bash", "-n", str(s)], capture_output=True, text=True)
        rc += check(f"bash -n {s.name}", p.returncode == 0)

    text = {s.name: s.read_text() for s in SCRIPTS}

    # `arp -a` prints the ARP CACHE (stale entries from other sessions), so it
    # may only appear in comments warning about that - never as a condition.
    for name, body in text.items():
        live = [ln for ln in body.splitlines()
                if "arp -a" in ln and not ln.lstrip().startswith("#")
                and "ARP CACHE" not in ln]
        rc += check(f"{name}: arp -a only in comments", not live)

    # variant A's verdict must be computed from the pcap, after the capture.
    a = text["variant-a-sniff.sh"]
    cap = a.find("wait $CPID")
    verdict = a.find("variant A works")
    rc += check("variant-a: verdict comes AFTER the capture", cap < verdict)

    # island address must be derived, not baked into the routing rules
    for name in ("variant-b-ap-uplink.sh", "variant-c-ap-relay.sh"):
        body = text[name]
        rc += check(f"{name}: derives island addr via nmcli",
                    "nmcli -g ipv4.addresses" in body)
        rules = [ln for ln in body.splitlines()
                 if re.search(r"(SNAT|DNAT|route add default via)", ln)]
        bad = [ln for ln in rules if "10.42.0" in ln and "${" not in ln]
        rc += check(f"{name}: no hardcoded 10.42.0.x in rules", not bad)

    # teardown must restore the one global these variants flip
    for name in ("variant-b-ap-uplink.sh", "variant-c-ap-relay.sh"):
        rc += check(f"{name}: restores net.ipv4.conf.all.forwarding",
                    'forwarding="$FWD_PRIOR"' in text[name])

    p = subprocess.run([sys.executable, str(ROOT / "tools" / "ihu_mitm.py"),
                        "stage", "--undo"], capture_output=True, text=True)
    rc += check("ihu_mitm stage --undo restores forwarding",
                "forwarding=0" in p.stdout)
    return 1 if rc else 0


if __name__ == "__main__":
    sys.exit(main())
