"""What the build VM needs from the internet, and a downloader that resumes and verifies."""
import hashlib
import html
import http.client
import http.cookiejar
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

TORADEX = "https://docs.toradex.com/102481-toradex-ce7-sdk.zip?v=3"
RECIPE_COMMIT = "1bd80a522c8a8d15a72c24c1efc296a6b5d3aee7"
SDK_COMMIT = "ec6be7fa19724318706916e598eed149b718aa90"
MS = "https://download.microsoft.com/download/"

# name: (description, sha256 or None, urls). GitHub source archives are pinned by commit
# instead of a hash, because GitHub may repack them.
FILES = {
    "VS2008ProEdition90dayTrialENUX1435622.iso": (
        "Visual Studio 2008 Professional, 90-day trial",
        "380875dc5d266786dd737fe52a9c87bff9f6f4c159ade5b8bb01473b8291fcac",
        [MS + "8/1/d/81d3f35e-fa03-485b-953b-ff952e402520/VS2008ProEdition90dayTrialENUX1435622.iso"]),
    "VS2008SP1ENUX1512962.iso": (
        "Visual Studio 2008 Service Pack 1",
        "580f717269faa10cf668140ef0a1a264cec194e20a0083cb0d0004a897cc675e",
        [MS + "a/3/7/a371b6d1-fc5e-44f7-914c-cb452b4043a9/VS2008SP1ENUX1512962.iso"]),
    "wec7-dvd1.iso": (
        "Windows Embedded Compact 7, disc 1",
        "07c285c1b7bbbabdd09aa6aa66d0e4d6037bfe793826dc80c66e01ce8ab3df6f",
        ["https://archive.org/download/dvd1_20220930/dvd1.iso"]),
    "vs90sp1-kb2483802-x86.exe": (
        "VS2008 update for Compact 7",
        "48f84e977e9ba8947d1022be7cad80d7c6391ae593621f6d9122bb486229046d",
        ["https://docs.toradex.com/109412-vs90sp1-kb2483802-x86.exe"]),
    "vs2008-wec7-device.msi": (
        "VS2008 device update for Compact 7",
        "7c61a86212cfaff1c5c44cf9a7cbb91512e4277eb6d3b88d1b22a2c105d5565c",
        ["https://docs.toradex.com/109413-visualstudiodevicewindowsembeddedcompact7.msi"]),
    "toradex-ce7-sdk.zip": (
        "Toradex CE7 SDK 2.1",
        "8a624c2f7baf2dbde774d1a4570b2e549592eb406dab06ac22d86691b40211fd",
        [TORADEX]),
    "qt-everywhere-opensource-src-5.1.0.zip": (
        "Qt 5.1.0 source",
        "8d398e1d29b1b68222292dd4fc84e9a15726c1bade76619a3df28aae187553e0",
        ["https://download.qt.io/archive/qt/5.1/5.1.0/single/qt-everywhere-opensource-src-5.1.0.zip"]),
    "python-2.7.18.amd64.msi": (
        "Python 2.7 (for Qt's V8)",
        "b74a3afa1e0bf2a6fc566a7b70d15c9bfabba3756fb077797d16fffa27800c05",
        ["https://www.python.org/ftp/python/2.7.18/python-2.7.18.amd64.msi"]),
    "strawberry-perl.msi": (
        "Strawberry Perl (for Qt)",
        "b0adbd4f1b3fc0a91b96cdff647cabcb6d3dd4bf05d9ee6f4f4fb76913ac57cd",
        ["https://github.com/StrawberryPerl/Perl-Dist-Strawberry/releases/download/SP_54231_64bit/"
         "strawberry-perl-5.42.3.1-64bit.msi"]),
    "virtio-win.iso": (
        "virtio drivers and guest agent",
        "303f7ae40dad495d6ae474fdc571df58958a4dbc5c37a522d80f9a203867949d",
        ["https://fedorapeople.org/groups/virt/virtio-win/direct-downloads/archive-virtio/"
         "virtio-win-0.1.302-1/virtio-win-0.1.302.iso"]),
    "qt-toradex-wince7.zip": (
        "Qt for CE 7 build recipe by sls13n", None,
        ["https://github.com/sls13n/qt-toradex-wince7/archive/%s.zip" % RECIPE_COMMIT]),
    "sensus-sdk.zip": (
        "sensus-sdk by sls13n", None,
        ["https://github.com/sls13n/sensus-sdk/archive/%s.zip" % SDK_COMMIT]),
}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest()


def _stream(response, path, mode, label):
    total = response.length
    done, shown = 0, time.time()
    with open(path, mode) as f:
        for block in iter(lambda: response.read(1 << 20), b""):
            f.write(block)
            done += len(block)
            if time.time() - shown > 15:
                shown = time.time()
                print("  %s: %d%s MB" % (label, done >> 20, " of %d" % (total >> 20) if total else ""), flush=True)
    if total is not None and done < total:
        raise ConnectionError("connection dropped")


def _request(url, start=0):
    headers = {"User-Agent": "sensus-emulation"}
    if start:
        headers["Range"] = "bytes=%d-" % start
    return urllib.request.Request(url, headers=headers)


def _download(url, part, label):
    """Fetch url into part, resuming; big transfers from Microsoft and archive.org do drop."""
    stalls = 0
    while True:
        start = os.path.getsize(part) if os.path.exists(part) else 0
        try:
            with urllib.request.urlopen(_request(url, start), timeout=60) as r:
                _stream(r, part, "ab" if start and r.status == 206 else "wb", label)
            return
        except urllib.error.HTTPError as e:
            if e.code == 416:  # already complete
                return
            error = e
        except (OSError, http.client.HTTPException) as e:
            error = e
        size = os.path.getsize(part) if os.path.exists(part) else 0
        stalls = 0 if size > start else stalls + 1
        if stalls == 5:
            raise ConnectionError("%s: %s" % (url, error))
        print("  %s: %s, resuming" % (label, error), flush=True)
        time.sleep(2 + 3 * stalls)


def _toradex(part, accepted):
    """The SDK is behind a licence page, so only continue if the user agrees to it."""
    print("\nThe Toradex CE7 SDK has its own licence. Read it here:\n  " + TORADEX)
    if not accepted and input("Do you accept it? Type yes: ").strip().lower() != "yes":
        raise SystemExit("stopped: the Toradex licence was not accepted")
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    with opener.open(_request(TORADEX), timeout=60) as r:
        page = r.read().decode("utf-8", "replace")
    form = re.search(r'<form id="download-frm" action="([^"]+)".*?</form>', page, re.S)
    if not form:
        raise ConnectionError("the Toradex page changed. Download it by hand and save it in the downloads folder "
                              "as toradex-ce7-sdk.zip")
    fields = dict(re.findall(r'name="([^"]+)" value="([^"]*)"', form.group(0)))
    data = urllib.parse.urlencode({k: html.unescape(v) for k, v in fields.items()}).encode()
    request = _request(html.unescape(form.group(1)))
    request.add_header("Referer", TORADEX)
    with opener.open(request, data, timeout=60) as r:
        _stream(r, part, "wb", "Toradex CE7 SDK")


def _stamp(path):
    return "%d %d" % (os.path.getsize(path), os.stat(path).st_mtime_ns)


def _mark_verified(path):
    with open(path + ".ok", "w") as f:
        f.write(_stamp(path))


def _is_marked_verified(path):
    if not os.path.exists(path + ".ok"):
        return False
    with open(path + ".ok") as f:
        return f.read() == _stamp(path)


def _have(path, label, digest):
    """Is a good copy of this file there already?"""
    if not os.path.exists(path):
        return False
    if digest is None or _is_marked_verified(path):
        return True
    print("checking", label, flush=True)
    if sha256(path) != digest:
        return False
    _mark_verified(path)
    return True


def _fetch(path, label, digest, urls, accept_toradex):
    """Try every source; True once path is complete and correct."""
    part = path + ".part"
    if os.path.exists(path):
        os.replace(path, part)  # perhaps incomplete: try to finish it
    # A damaged leftover makes even a good source fail, so then try the sources again from zero.
    for url in urls * 2 if os.path.exists(part) else urls:
        print("downloading", label, flush=True)
        try:
            if url == TORADEX:
                _toradex(part, accept_toradex)
            else:
                _download(url, part, label)
        except OSError as e:
            print("  failed:", e)
            continue
        if digest is None or sha256(part) == digest:
            os.replace(part, path)
            if digest:
                _mark_verified(path)
            return True
        print("  wrong contents, discarded")
        os.remove(part)
    return False


def fetch_all(folder, accept_toradex=False):
    """Download everything that is not in folder yet. Verified files are not hashed again."""
    os.makedirs(folder, exist_ok=True)
    for name, (label, digest, urls) in FILES.items():
        path = os.path.join(folder, name)
        if not _have(path, label, digest) and not _fetch(path, label, digest, urls, accept_toradex):
            raise SystemExit("could not get %s. Put it in %s as %s and run this again.\n  %s"
                             % (label, folder, name, "\n  ".join(urls)))
