# -*- coding: utf-8 -*-
"""零依赖本地预览：python serve.py [端口]"""
import sys
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DIST = Path(__file__).resolve().parent / "dist"


class Handler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, fmt, *args):
        pass


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    if not DIST.exists():
        print("还没有 dist/，先跑 python build.py")
        return
    httpd = ThreadingHTTPServer(("127.0.0.1", port), partial(Handler, directory=str(DIST)))
    print(f"本地预览：http://127.0.0.1:{port}   （Ctrl+C 停止）")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
