#!/usr/bin/env python3
"""Extract FinaSU manager signing cert (DER) size+sha256 from the latest GitHub release APK.
Outputs GitHub Actions env lines: KSU_EXPECTED_SIZE / KSU_EXPECTED_HASH.
No fallback: on any failure the build must stop, never embed a stale cert."""
import json, os, struct, hashlib, sys, urllib.request

REPO = "LyraVoid/FinaSU"
API_LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
API_TAG = f"https://api.github.com/repos/{REPO}/releases/tags/{{tag}}"

def die(msg):
    print(f"::error::cert extract failed: {msg}; refusing to embed stale/hardcoded cert", file=sys.stderr)
    sys.exit(1)

def find_v2_pair(data):
    idx = data.find(b"APK Sig Block 42")
    if idx < 0:
        return None
    sz = struct.unpack("<Q", data[idx - 8: idx])[0]
    start = idx + 16 - sz
    off = start          # pairs begin at block start: [pair_len8][pair_id4][value]...
    end = idx - 8
    while off < end:
        try:
            plen = struct.unpack("<Q", data[off:off + 8])[0]
            pid = struct.unpack("<I", data[off + 8:off + 12])[0]
        except struct.error:
            return None
        if pid == 0x7109871a:
            return data[off + 12: off + 8 + plen]
        off += 8 + plen
    return None

def read_lp(buf, o):
    l = struct.unpack("<I", buf[o:o + 4])[0]
    return buf[o + 4:o + 4 + l], o + 4 + l

def extract_cert(signed_block_val):
    signers, _ = read_lp(signed_block_val, 0)
    signer, _ = read_lp(signers, 0)
    signed, o = read_lp(signer, 0)
    _sigs, o = read_lp(signer, o)
    _pub, o = read_lp(signer, o)
    _digests, o2 = read_lp(signed, 0)
    certs, _ = read_lp(signed, o2)
    cert, _ = read_lp(certs, 0)
    return cert

def main():
    tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    tag = os.environ.get("FINASU_TAG", "").strip()
    api = API_TAG.format(tag=tag) if tag else API_LATEST
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "dsh-finasu-cert"}
    if tok:
        headers["Authorization"] = f"Bearer {tok}"
    rel = json.load(urllib.request.urlopen(urllib.request.Request(api, headers=headers), timeout=30))
    apk_url = next((a["browser_download_url"] for a in rel.get("assets", [])
                    if a["name"].endswith(".apk") and "release" in a["name"].lower()), None)
    if not apk_url:
        apk_url = next((a["browser_download_url"] for a in rel.get("assets", [])
                        if a["name"].endswith(".apk")), None)
    if not apk_url:
        die(f"no apk asset in release {rel.get('tag_name')}")
    print(f"using manager APK: {apk_url}", file=sys.stderr)
    dl_headers = {"User-Agent": "dsh-finasu-cert"}
    if tok:
        dl_headers["Authorization"] = f"Bearer {tok}"
    data = urllib.request.urlopen(urllib.request.Request(apk_url, headers=dl_headers), timeout=120).read()
    pair = find_v2_pair(data)
    if pair is None:
        die("no v2 signing block found in APK")
    cert = extract_cert(pair)
    size_hex = hex(len(cert))
    h = hashlib.sha256(cert).hexdigest()
    print(f"cert: size={size_hex} sha256={h}", file=sys.stderr)
    print(f"KSU_EXPECTED_SIZE={size_hex}")
    print(f"KSU_EXPECTED_HASH={h}")

if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:
        die(f"{type(e).__name__}: {e}")
