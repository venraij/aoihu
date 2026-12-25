#!/usr/bin/env python3
"""
hotspot_host.py — turn the laptop into the WiFi access point the car joins.

Phase-0 inversion of docs/updates/ihu-inplace-access.md: on the car's own
network every TCP service we probed was silent (1145/1145 ports, Q1 pass
2026-12-13). Broadcasting our own AP puts the laptop in the privileged
position instead — the IHU becomes the client, we see the address its lease
gives it, and the service probe runs on our terms.

Laptop-side only. This tool never touches the car: making the car look for
this SSID is a car-side settings change, always your decision. It waits
(--wait) rather than causing it.

Commands:
    plan    print the exact commands, no privileges, no changes
    up      broadcast the hotspot, then watch for a lease and probe it
    watch   DHCP/lease watcher only, on an already-active hotspot
    down    remove the hotspot, restore whatever was up before

Stdlib only; up/watch/down need root (nmcli + binding the AP address), plan
does not. Lease detection has two paths: NetworkManager's own hotspot DHCP
server, or our own RFC 2131 server (`--serve-dhcp`, which stops NM's
dnsmasq and binds the standard 67/68); the packet codec here is
round-trip tested offline only, so capture the real client with `--tcpdump`
on the first live run before trusting the interpretation.
"""

import argparse
import json
import os
import re
import select
import shutil
import socket
import struct
import subprocess
import sys
import time

STATE_DIR = os.path.join(os.path.expanduser("~"), ".local", "state", "sensus-update")
STATE_FILE = os.path.join(STATE_DIR, "hotspot_host.json")

DISCOVER, OFFER, REQUEST, ACK, NACK = 0x10, 0x20, 0x30, 0x40, 0x50
OPT_MASK, OPT_LEASE, OPT_HOST, OPT_INIT_IP = 1, 2, 0xF9, 3
# Standard DHCP: server :67, client :68. The old (211, 614) pair was a
# non-collision guess, killed by grounding on 2026-12-16: zero packets on
# udp 211/614 across all 20 captures while every real lease runs 67<->68 —
# a server bound elsewhere never sees a standard client's DISCOVER, which
# is broadcast to :67.
DHCP_PORTS = (67, 68)

DEFAULT_IFACE = "wlp195s0"
DEFAULT_CON = "ihu-hotspot"
DEFAULT_SSID = "IHU-HOST"
DEFAULT_ADDRESS = "192.168.55.1/28"        # the shape our car used, on purpose
DEFAULT_LEASE = 600                        # short: cheap to re-acquire
DEFAULT_WAIT = 900


# ---------------------------------------------------------------- DHCP wire format

def parse_dhcp(data):
    """xid(4) flags(1) seconds(2) client_ip(4) then code/len/value options."""
    if len(data) < 11:
        return None
    opts, i = {}, 11
    while i + 2 <= len(data):
        code, length = data[i], data[i + 1]
        if code == 0 and length == 0:
            break
        value = data[i + 2:i + 2 + length]
        if len(value) != length:
            break
        opts[code] = value
        i += 2 + length
    return {"xid": data[0:4], "type": data[4] & 0xF0,
            "seconds": struct.unpack("!H", data[5:7])[0],
            "client_ip": data[7:11],          # 4 raw octets, dotted by inet_ntoa
            "options": opts}


def build_dhcp(xid, msg_type, client_ip, options):
    out = bytearray(xid)
    out.append(msg_type)                  # flags byte carries the message type
    out += struct.pack("!H", 0)
    out += socket.inet_aton(client_ip)
    for code, value in options.items():
        out.append(code)
        out.append(len(value))
        out += value
    return bytes(out)


def mask_to_bytes(prefix_len):
    """The DHCP subnet-mask option carries 4 raw network-order octets."""
    return struct.pack("!I", (0xFFFFFFFF << (32 - prefix_len)) & 0xFFFFFFFF)


def offer_for(req, prefix_len, lease, hostname):
    return build_dhcp(req["xid"], OFFER, socket.inet_ntoa(req["client_ip"]), {
        OPT_MASK: mask_to_bytes(prefix_len),
        OPT_LEASE: struct.pack("!I", lease),
        OPT_HOST: hostname.encode("utf-8"),
    })


def ack_for(req, lease):
    return build_dhcp(req["xid"], ACK, socket.inet_ntoa(req["client_ip"]), {
        OPT_MASK: req["options"][OPT_MASK],
        OPT_LEASE: struct.pack("!I", lease),
        OPT_INIT_IP: req["client_ip"],
    })


def net_addr(text):
    """'192.168.55.1/28' -> (ip, prefix_len)."""
    ip, _, pfx = text.partition("/")
    return ip, (int(pfx) if pfx else 24)


# ---------------------------------------------------------------- NetworkManager

def nmcli(*args, check=True):
    if not shutil.which("nmcli"):
        sys.exit("nmcli missing — NetworkManager owns the WiFi stack on Fedora")
    # -c no (not --no-color: this nmcli has no such flag; verified against 1.58.1)
    r = subprocess.run(["nmcli", "-c", "no", *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        sys.exit(f"nmcli {' '.join(args)} -> {(r.stdout + r.stderr).strip()}")
    return (r.stdout + r.stderr).strip()


def hotspot_argv(con, iface, ssid, psk):
    """`nmcli dev wifi hotspot` is the only documented AP verb: it always keys
    the network (WPA PSK, or WEP on old drivers). Pass --psk to choose it, or
    take the generated one from the --show-secrets output and put that into the
    car's WLAN settings — there is no NM-supported "open AP" mode here."""
    argv = ["device", "wifi", "hotspot", "ifname", iface, "con-name", con, "ssid", ssid]
    return argv + (["password", psk] if psk else [])


def active_wifi(iface):
    """Connection currently on `iface`, so `down` can restore it."""
    out = nmcli("-f", "NAME,TYPE,DEVICE", "connection", "show", "--active", check=False)
    for line in out.splitlines()[1:]:
        cols = line.split()
        if len(cols) >= 3 and cols[2] == iface and cols[1] in ("wifi", "802-11-wireless"):
            return cols[0]
    return None


def state_write(state):
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=1)


def state_read():
    try:
        with open(STATE_FILE, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def firewall_note():
    """If our own NetworkManager firewall isolates clients, the car's DISCOVER
    packet never arrives and the whole experiment just looks like a timeout."""
    if not shutil.which("iptables"):
        return "iptables missing: cannot check client isolation"
    r = subprocess.run(["iptables", "-S"], capture_output=True, text=True)
    if r.returncode != 0:
        return ("iptables -S unreadable (root only?): cannot check whether our own "
                "firewall will drop traffic from the pool we are assigning")
    hits = [l.strip() for l in r.stdout.splitlines() if re.search(r"client|isolation", l)]
    if not hits:
        return "no client-isolation rules seen -> the car's packets should reach us"
    return ("client-isolation rules present:\n  " + "\n".join(hits[:6]) +
            "\n  if no DISCOVER ever arrives this is why; this tool will not edit "
            "your firewall, so add the ACCEPT rule for the pool yourself if needed")


# ---------------------------------------------------------------- lease watchers

class DhcpServer:
    """Our own DHCP server, for when NM's hotspot server leaves the pool alone."""

    def __init__(self, gateway, prefix, lease, hostname, log):
        self.gateway, self.prefix, self.lease, self.hostname, self.log = \
            gateway, prefix, lease, hostname, log
        self.socks, self.seen_clients = [], set()

    def bind(self):
        for port in DHCP_PORTS:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind((self.gateway, port))
            except OSError as e:
                self.log(f"bind {self.gateway}:{port} failed: {e}")
                continue
            self.socks.append((s, port))
        return [f"{self.gateway}:{p}" for _, p in self.socks]

    def handle(self, data, addr):
        req = parse_dhcp(data)
        if not req:
            self.log(f"{len(data)} B non-DHCP packet from {addr[0]} ignored")
            return
        client_ip = socket.inet_ntoa(req["client_ip"])
        name = {DISCOVER: "DISCOVER", OFFER: "OFFER", REQUEST: "REQUEST",
                ACK: "ACK", NACK: "NACK"}.get(req["type"], f"0x{req['type']:02X}")
        self.log(f"{name} xid={req['xid'].hex()} client={client_ip} "
                 f"options={sorted(req['options'])}")
        if req["type"] == DISCOVER:
            self._send(offer_for(req, self.prefix, self.lease, self.hostname),
                       (client_ip, addr[1]))
        elif req["type"] == REQUEST:
            self._send(ack_for(req, self.lease), (client_ip, addr[1]))
            if client_ip not in self.seen_clients:
                self.seen_clients.add(client_ip)
                self.log(f"LEASE GIVEN TO {client_ip}")

    def _send(self, pkt, dst):
        if not self.socks:
            return
        try:
            self.socks[0][0].sendto(pkt, dst)
        except OSError as e:
            self.log(f"sendto {dst} failed: {e}")

    def poll(self, timeout=1.0):
        ready, _, _ = select.select([s for s, _ in self.socks], [], [], timeout)
        for s in ready:
            try:
                data, addr = s.recvfrom(2048)
            except OSError:
                continue
            self.handle(data, addr)
        return sorted(self.seen_clients)


def dhcp_tap_filter():
    """BPF for the packet-level DHCP tap. :67 carries both legs: the client
    sends 68->67 and the server answers 67->68."""
    return "udp port 67"


def dhcp_tap(iface):
    """Packet-level evidence: who is sending DHCP traffic on our AP."""
    if not shutil.which("tcpdump"):
        return None
    return subprocess.Popen(["tcpdump", "-l", "-n", "-i", iface, dhcp_tap_filter()],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, bufsize=1)


def probe_services(ip, ports=None):
    """Read-only classification straight from sensus_sdk.tcp_probe."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from sensus_sdk import SERVICE_PORTS, tcp_probe
    if ports is None:
        ports = tuple(SERVICE_PORTS)
    return {p: tcp_probe(ip, p, 3.0)[0] for p in ports}


def report_client(ip):
    print(f"\nclient on our network: {ip}")
    verdicts = probe_services(ip)
    for port, verdict in verdicts.items():
        print(f"  :{port:<5} {verdict}")
    if all(v == "timeout" for v in verdicts.values()):
        print("  -> still silent: the unit itself is firewalled or runs no services")
    elif any(v == "refused" for v in verdicts.values()):
        print("  -> host answers TCP: a port that later opens is a real find")


def cmd_up(args):
    if os.geteuid() != 0:
        sys.exit("up needs privileges: sudo tools/hotspot_host.py up")
    iface = args.iface or DEFAULT_IFACE
    gateway, prefix = net_addr(args.address)
    prior = active_wifi(iface)
    print(f"wifi currently on {iface}: {prior or '(none)'}")
    existed = subprocess.run(["nmcli", "-c", "no", "connection", "show", args.con],
                             capture_output=True).returncode == 0
    state_write({"previous": prior, "con": args.con, "iface": iface,
                 "ssid": args.ssid, "created": not existed,
                 "when": int(time.time())})
    print(firewall_note())
    dnsmasq_no_dns(True)

    print(nmcli("--show-secrets", *hotspot_argv(args.con, iface, args.ssid, args.psk)))

    addr = nmcli("-g", "ipv4.addresses", "connection", "show", args.con, check=False)
    if not addr.strip():
        # NM 1.58.1 hotspot: ipv4.method=shared, profile shows `--`; kernel is
        # the sensor for the effective subnet.
        r = subprocess.run(["ip", "-4", "addr", "show", iface],
                           capture_output=True, text=True)
        addr = next((ln.split()[1] for ln in r.stdout.splitlines()
                     if ln.strip().startswith("inet ")), "")
    print(f"AP address after up: {addr or '(no inet on radio - hotspot not up)'}")
    print(f"SSID {args.ssid} + the PSK printed above: the car joins only once its "
          "own WLAN settings name both — that is a car-side change, your call")

    server = None
    if args.serve_dhcp:
        # NM spawns dnsmasq during activation; give it a moment, then stop it
        # so our server owns :67/:68 without racing for the bind.
        time.sleep(1.0)
        server = _start_own_dhcp(args, gateway, prefix)
    tap = dhcp_tap(iface) if args.tcpdump else None
    if tap:
        print(f"tcpdump tap on '{dhcp_tap_filter()}', pid", tap.pid)

    found = wait_for_car(server, tap, iface, args.wait)
    for ip in found:
        report_client(ip)
    if not found:
        print("\nno client joined: hotspot is up, nothing on the car points at it yet")
    return 0 if found else 1


def dnsmasq_no_dns(disable):
    """NM 1.58.1 hotspots use ipv4.method=shared, and NM then runs dnsmasq
    as the DHCP/DNS server for the connection: it binds UDP+TCP :53 and TCP
    :80 ON OUR OWN AP address, so tools/ihu_mitm.py can never bind there.
    A `port=0` drop-in in NM's documented conf-dir disables dnsmasq's DNS
    server (and its built-in web server with it) while DHCP keeps serving
    the joining clients. Write it BEFORE activation so the dnsmasq NM spawns
    reads it; remove it again on down."""
    path = "/etc/NetworkManager/dnsmasq-shared.d/aoihu-port0.conf"
    if disable:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as fh:
            fh.write("# aoihu lab: free :53/:80 on the AP for tools/ihu_mitm.py\n"
                     "port=0\n")
        print("dnsmasq drop-in port=0 written (its DNS/web server off)")
    else:
        try:
            os.remove(path)
            print("dnsmasq drop-in removed (ports back to NM's dnsmasq)")
        except FileNotFoundError:
            pass


def dnsmasq_stop_dhcp():
    """Stop NM's dnsmasq so our own server can own the standard DHCP ports.
    NM spawns dnsmasq as 'nm-dnsmasq' at hotspot activation and respawns it
    only on re-activation. Without this, two servers answer DISCOVERs from
    two pools. Returns True if a process was stopped."""
    r = subprocess.run(["pkill", "-f", "nm-dnsmasq"], capture_output=True)
    return r.returncode == 0


def _start_own_dhcp(args, gateway, prefix):
    """Own the DHCP ports: stop NM's dnsmasq, start our server, print both.
    Returns the running DhcpServer."""
    if dnsmasq_stop_dhcp():
        print("NM's dnsmasq stopped - our server owns the DHCP ports")
    server = DhcpServer(gateway, prefix, args.lease, args.hostname,
                        lambda m: print(f"[dhcp] {m}", flush=True))
    print("own DHCP server on:", ", ".join(server.bind()))
    return server


def wait_for_car(server, tap, iface, wait_s):
    """Any DHCP address seen on our own network that is not ours = a client."""
    me = nmcli("-g", "ipv4.addresses", "connection", "show", "--active", check=False)
    own = set(re.findall(r"\d+\.\d+\.\d+\.\d+", me))
    print(f"waiting up to {wait_s} s (Ctrl-C leaves the hotspot running) "
          "— this tool cannot make the car join")
    t0, clients = time.time(), []
    while time.time() - t0 < wait_s:
        if server:
            for ip in server.poll(1.0):
                if ip not in own and ip not in clients:
                    clients.append(ip)
        if tap:
            ready, _, _ = select.select([tap.stdout], [], [], 0.4)
            if not ready:
                continue
            line = tap.stdout.readline()
            if line:
                print(f"[tap] {line.rstrip()}", flush=True)
                for ip in re.findall(r"\d+\.\d+\.\d+\.\d+", line):
                    if ip not in own and ip not in clients:
                        clients.append(ip)
                        print(f"[tap] candidate client {ip}", flush=True)
        if clients:
            return clients
    return clients


def cmd_watch(args):
    if os.geteuid() != 0:
        sys.exit("watch needs privileges (tcpdump): sudo tools/hotspot_host.py watch")
    iface = args.iface or DEFAULT_IFACE
    gateway, prefix = net_addr(args.address)
    server = None
    if args.serve_dhcp:
        server = _start_own_dhcp(args, gateway, prefix)
    tap = dhcp_tap(iface)
    print(f"tcpdump tap on '{dhcp_tap_filter()}'" if tap
          else "no tcpdump: lease watcher off")
    for ip in wait_for_car(server, tap, iface, args.wait):
        report_client(ip)
    return 0


def cmd_down(args):
    if os.geteuid() != 0:
        sys.exit("down needs privileges: sudo tools/hotspot_host.py down")
    dnsmasq_no_dns(False)
    state = state_read()
    con = args.con or (state or {}).get("con", DEFAULT_CON)
    # Only delete a profile WE created this session: the same con-name may be
    # a profile the user saved by hand (ihu-hotspot and a sibling), and deleting
    # that is data loss outside our blast radius.
    if (state or {}).get("created"):
        nmcli("connection", "delete", con, check=False)
        print(f"removed hotspot {con} (profile we created)")
    else:
        nmcli("connection", "disconnect", con, check=False)
        print(f"disconnected {con}; profile kept - delete it yourself if it was ours")
    if state and state.get("previous"):
        nmcli("connection", "up", "id", state["previous"], check=False)
        print(f"restored {state['previous']}")
    elif state:
        print("there was no wifi connection before this one — the radio stays idle")
    return 0


def cmd_plan(args):
    iface = args.iface or DEFAULT_IFACE
    gateway, prefix = net_addr(args.address)
    print("# laptop-side commands only; the car is never touched\n")
    print(" ".join(["sudo", "nmcli", "--show-secrets"] +
                   hotspot_argv(args.con, iface, args.ssid, args.psk)))
    print(f"sudo nmcli -g ipv4.addresses connection show {args.con}")
    print(f"# pool: {gateway}/{prefix} lease {args.lease} s "
          f"(nmcli's hotspot server owns it unless --serve-dhcp)")
    print("# watch: sudo tcpdump -l -n -i", iface, dhcp_tap_filter())
    print(firewall_note())
    print("# then, and only if you decide to: point the car's WLAN at this SSID + key")
    return 0


def split_command(argv):
    """Options belong after the subcommand; a `--flag X plan` form is rewritten
    to `plan --flag X` and reported, so both habits work without surprise."""
    commands = ("plan", "up", "watch", "down")
    for i, tok in enumerate(argv):
        if tok in commands:
            head = argv[:i]
            if not head:
                return list(argv), []
            return [argv[i]] + head + list(argv[i + 1:]), head
    return list(argv), []


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    argv, moved = split_command(argv)
    if moved:
        print(f"(note: options moved after the subcommand: {' '.join(moved)})")
    # SUPPRESS defaults let the same options be accepted on either side of the
    # subcommand: `--ssid X up` and `up --ssid X` both parse.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--iface", default=argparse.SUPPRESS,
                        help="wifi interface (default wlp195s0)")
    common.add_argument("--con", default=argparse.SUPPRESS,
                        help="connection profile name")
    common.add_argument("--ssid", default=argparse.SUPPRESS,
                        help="SSID to broadcast")
    common.add_argument("--psk", default=argparse.SUPPRESS,
                        help="WPA pre-shared key (else NM generates one)")
    common.add_argument("--address", default=argparse.SUPPRESS,
                        help="AP address/prefix, e.g. 192.168.55.1/28")
    common.add_argument("--lease", type=int, default=argparse.SUPPRESS,
                        help="DHCP lease seconds")
    common.add_argument("--hostname", default=argparse.SUPPRESS,
                        help="hostname handed out in the DHCP offer")
    common.add_argument("--wait", type=int, default=argparse.SUPPRESS,
                        help="seconds to watch for a lease")
    common.add_argument("--serve-dhcp", action="store_true", default=argparse.SUPPRESS,
                        help="run this file's DHCP server instead of NM's "
                             "(stops NM's dnsmasq, binds the standard 67/68)")
    common.add_argument("--tcpdump", action="store_true", default=argparse.SUPPRESS,
                        help="packet tap on the DHCP port (udp 67)")
    p = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    p.set_defaults(iface=None, con=DEFAULT_CON, ssid=DEFAULT_SSID, psk=None,
                   address=DEFAULT_ADDRESS, lease=DEFAULT_LEASE,
                   hostname="ihu-hotspot", wait=DEFAULT_WAIT,
                   serve_dhcp=False, tcpdump=False)
    sub = p.add_subparsers(dest="cmd")
    for name, fn, help_text in (
            ("plan", cmd_plan, "print the commands, make no changes"),
            ("up", cmd_up, "broadcast the AP, then watch for the car's lease"),
            ("watch", cmd_watch, "watch/tap DHCP only, AP already up"),
            ("down", cmd_down, "remove the AP, restore the previous connection")):
        q = sub.add_parser(name, parents=[common], help=help_text)
        q.set_defaults(fn=fn)
    args = p.parse_args(argv)
    if not getattr(args, "fn", None):
        p.print_help()
        return 2
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
