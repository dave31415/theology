"""Download the source texts listed in sources.yaml into texts/, verifying checksums.

Nothing in texts/ is kept in git: this module rebuilds it from the original sites.
Files marked `user_supplied` can't be downloaded and must be copied in by hand.
"""

from __future__ import annotations

import hashlib
import io
import urllib.request
import zipfile
from pathlib import Path

import yaml

from st.books import ROOT

MANIFEST = ROOT / "sources.yaml"
UA = {"User-Agent": "Mozilla/5.0 (st fetch; personal study library)"}


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _get(url: str) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def fetch(force: bool = False, root: Path = ROOT) -> list[str]:
    sources = yaml.safe_load(MANIFEST.read_text())["sources"]
    report: list[str] = []
    zips: dict[str, bytes] = {}
    missing_supplied = []
    for s in sources:
        dest = root / s["path"]
        if dest.exists() and not force:
            if _sha(dest.read_bytes()) != s["sha256"]:
                report.append(f"changed   {s['path']} (differs from the recorded version)")
            continue
        if s.get("user_supplied") or not s.get("url"):
            missing_supplied.append(s)
            continue
        try:
            if s.get("zip_member"):
                if s["url"] not in zips:
                    zips[s["url"]] = _get(s["url"])
                with zipfile.ZipFile(io.BytesIO(zips[s["url"]])) as z:
                    data = z.read(s["zip_member"])
            else:
                data = _get(s["url"])
        except Exception as e:                       # keep going; report at the end
            report.append(f"FAILED    {s['path']}: {e}")
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        ok = _sha(data) == s["sha256"]
        report.append(f"{'fetched ' if ok else 'fetched*'}  {s['path']}"
                      + ("" if ok else "  (* upstream file has changed since sources.yaml was written)"))
    for s in missing_supplied:
        report.append(f"MISSING   {s['path']}: user-supplied ({s['licence']}). Copy your own file here.")
    if not report:
        report.append(f"All {len(sources)} source files present and unchanged.")
    return report
