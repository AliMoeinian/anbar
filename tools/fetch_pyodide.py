"""Download the pinned official Python browser runtime for self-hosted Pages.

Run only when updating vendor files; the deployed site needs no CDN.
"""
from io import BytesIO
from pathlib import Path
import hashlib
import json
import tarfile
import urllib.request

VERSION = "314.0.8"
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "vendor" / "pyodide"
FILES = {"pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"}

def finalize():
    license_url = f"https://raw.githubusercontent.com/pyodide/pyodide/{VERSION}/LICENSE"
    (OUT / "LICENSE").write_bytes(urllib.request.urlopen(license_url, timeout=30).read())
    manifest = {name: hashlib.sha256((OUT/name).read_bytes()).hexdigest() for name in sorted(FILES | {"LICENSE"})}
    (OUT / "VERSION.json").write_text(json.dumps({"version":VERSION,"sha256":manifest},indent=2)+"\n",encoding="utf-8",newline="\n")

def main():
    metadata = json.load(urllib.request.urlopen(f"https://registry.npmjs.org/pyodide/{VERSION}", timeout=30))
    raw = urllib.request.urlopen(metadata["dist"]["tarball"], timeout=60).read()
    expected = metadata["dist"]["shasum"]
    if hashlib.sha1(raw).hexdigest() != expected:
        raise ValueError("Downloaded archive checksum mismatch")
    OUT.mkdir(parents=True, exist_ok=True)
    found = set()
    with tarfile.open(fileobj=BytesIO(raw), mode="r:gz") as archive:
        for member in archive.getmembers():
            name = member.name.removeprefix("package/")
            if member.isfile() and name in FILES:
                (OUT / name).write_bytes(archive.extractfile(member).read())
                found.add(name)
    missing = FILES - found
    if missing:
        raise RuntimeError(f"Missing runtime files: {missing}")
    finalize()
    print(f"Pyodide {VERSION}: {sum((OUT/name).stat().st_size for name in found):,} bytes; archive checksum verified")

if __name__ == "__main__":
    main()
