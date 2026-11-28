"""Download the source texts listed in sources.yaml into texts/, verifying checksums.

Nothing in texts/ is kept in git: this module rebuilds it from the original sites.
Files marked `user_supplied` can't be downloaded and must be copied in by hand.
"""

from __future__ import annotations

import hashlib
import io
import time
import urllib.parse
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
    n_coll = 0
    for c in yaml.safe_load(MANIFEST.read_text()).get("collections") or []:
        n_coll += len(c["files"])
        report += _fetch_collection(c, force, root)
    if not report:
        report.append(f"All {len(sources) + n_coll} source files present and unchanged.")
    return report


def _fetch_collection(c: dict, force: bool, root: Path) -> list[str]:
    """One directory of files from one site (e.g. a sermon per PDF), politely spaced."""
    report: list[str] = []
    d = root / c["dir"]
    changed = fetched = failed = 0
    first = True
    for name, sha in c["files"].items():
        dest = d / name
        if dest.exists() and not force:
            if _sha(dest.read_bytes()) != sha:
                changed += 1
                report.append(f"changed   {c['dir']}/{name} (differs from the recorded version)")
            continue
        if not first:
            time.sleep(float(c.get("delay", 1.0)))
        first = False
        try:
            data = _get(c["base_url"] + urllib.parse.quote(name))
        except Exception as e:
            failed += 1
            report.append(f"FAILED    {c['dir']}/{name}: {e}")
            continue
        d.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        fetched += 1
        if _sha(data) != sha:
            changed += 1
            report.append(f"fetched*  {c['dir']}/{name}  (* upstream file has changed since sources.yaml was written)")
    if fetched or changed or failed:
        report.append(f"collection {c['dir']}: {fetched} fetched, {changed} changed, {failed} failed, "
                      f"{len(c['files'])} in all")
    return report
