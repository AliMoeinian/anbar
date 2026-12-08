"""Build committed /docs for Pages: main branch, /docs folder.

The exact inventory.py engine is shared by the local and browser versions.
No deployment secrets, external CDNs, or API server are required.
"""
from pathlib import Path
import hashlib
import gzip
import json
import shutil

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "docs"

def copy_file(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    if source.resolve() != target.resolve():
        shutil.copyfile(source, target)

def build():
    runtime = ROOT / "vendor" / "pyodide"
    if not (runtime / "VERSION.json").exists():
        runtime = PAGES / "pyodide"
    if not (runtime / "VERSION.json").exists():
        raise SystemExit("Run python tools/fetch_pyodide.py once before building Pages.")
    manifest = json.loads((runtime / "VERSION.json").read_text(encoding="utf-8"))
    for name, expected in manifest["sha256"].items():
        source = runtime / name
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError(f"Runtime checksum mismatch: {name}")
        copy_file(source, PAGES / "pyodide" / name)
    copy_file(runtime / "VERSION.json", PAGES / "pyodide" / "VERSION.json")
    # Pages does not gzip application/wasm automatically. The worker decompresses
    # this stream, reducing the cold download from ~9.6 MB to ~3.5 MB.
    wasm = (PAGES / "pyodide" / "pyodide.asm.wasm").read_bytes()
    (PAGES / "pyodide" / "pyodide.asm.wasm.gz").write_bytes(gzip.compress(wasm, compresslevel=9, mtime=0))
    for name in ["index.html", "style.css", "app.js", "university-logo.png", "browser-client.js", "browser-worker.js"]:
        copy_file(ROOT / "static" / name, PAGES / name)
    for source in (ROOT / "static" / "fonts").iterdir():
        if source.is_file(): copy_file(source, PAGES / "fonts" / source.name)
    copy_file(ROOT / "inventory.py", PAGES / "inventory.py")
    html = (PAGES / "index.html").read_text(encoding="utf-8")
    marker = '  <script src="app.js?v=6" defer></script>'
    if marker not in html: raise ValueError("Expected application script not found")
    html = html.replace(marker, '  <script src="browser-client.js?v=2" defer></script>\n' + marker)
    (PAGES / "index.html").write_text(html, encoding="utf-8")
    (PAGES / ".nojekyll").write_text("", encoding="utf-8")
    # Also support Pages configured as main / (root), with no redirect.
    root_html = html.replace('<head>', '<head>\n  <base href="docs/">', 1)
    (ROOT / "index.html").write_text(root_html, encoding="utf-8")
    (ROOT / ".nojekyll").write_text("", encoding="utf-8")
    print(f"Pages ready in {PAGES}: {manifest['version']}; {sum(p.stat().st_size for p in PAGES.rglob('*') if p.is_file()):,} bytes")

if __name__ == "__main__":
    build()
