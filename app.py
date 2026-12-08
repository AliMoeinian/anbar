"""Local-only demo server. Run with: python app.py"""

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import argparse

from inventory import InputError, solve

ROOT = Path(__file__).resolve().parent


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT / "static"), **kwargs)

    def send_json(self, status, content):
        body = json.dumps(content, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path != "/api/calculate":
            return self.send_json(404, {"error": "این نشانی وجود ندارد."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 64_000:
                raise InputError("حجم ورودی معتبر نیست.")
            content = json.loads(self.rfile.read(length).decode("utf-8"))
            result = solve(content)
        except (InputError, ValueError, UnicodeDecodeError) as error:
            message = str(error) if isinstance(error, InputError) else "داده‌های ارسال‌شده معتبر نیستند."
            return self.send_json(400, {"error": message})
        except Exception:
            import traceback
            traceback.print_exc()
            return self.send_json(500, {"error": "محاسبه انجام نشد؛ ورودی‌ها را بررسی کنید."})
        self.send_json(200, result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Local inventory calculator")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open-browser", action="store_true")
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Inventory demo: http://127.0.0.1:{args.port}", flush=True)
    if args.open_browser:
        import threading
        import webbrowser
        threading.Timer(0.8, lambda: webbrowser.open(f"http://127.0.0.1:{args.port}")).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
