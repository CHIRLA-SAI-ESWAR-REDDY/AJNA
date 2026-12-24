"""Opt-in browser smoke test using only the disposable MongoDB fixture."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
from queue import Queue
import subprocess
from threading import Thread

import pytest
from test_assignments import api, schedule


@pytest.mark.skipif(not os.getenv("AJNA_TEST_CHROME"), reason="Set AJNA_TEST_CHROME to run browser workflow")
def test_browser_publication(api, tmp_path):
    dist = Path(__file__).resolve().parents[2] / "frontend/dist"
    assert (dist/"index.html").exists(), "Build the frontend first"
    assert api("sam", "POST", "", dict(schedule("Browser workflow"), emails=["amy@example.org"])).is_success
    results = Queue()
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def serve(self):
            requests.append(self.path.split("?")[0])
            body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
            status, mime = 200, "application/json"
            if self.path == "/result":
                results.put(body.decode())
                data = b"{}"
            elif self.path.startswith("/api/"):
                headers = {"Content-Type":"application/json", "Authorization":self.headers.get("Authorization","")}
                response = api.http(self.command, self.path, content=body, headers=headers)
                data, status = response.content, response.status_code
            elif self.path == "/":
                mime = "text/html; charset=utf-8"
                data = (dist/"index.html").read_bytes()+b'<script src="/workflow.js"></script>'
            elif self.path == "/workflow.js":
                mime = "application/javascript"
                data = Path(__file__).with_name("workflow.js").read_bytes()
            elif self.path.startswith("/assets/") and self.path.endswith((".js",".css")):
                mime = "application/javascript" if self.path.endswith(".js") else "text/css"
                data = (dist/"assets"/Path(self.path).name).read_bytes().replace(b"http://localhost:8000", origin.encode())
            else:
                self.send_error(404)
                return
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_PUT = serve

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        origin = f"http://127.0.0.1:{server.server_port}"
        Thread(target=server.serve_forever, daemon=True).start()
        proc = subprocess.Popen([os.environ["AJNA_TEST_CHROME"], "--headless", "--disable-background-networking",
                                 "--no-first-run", "--disable-sync", f"--user-data-dir={tmp_path/'profile'}", origin],
                                stderr=subprocess.DEVNULL)
        try:
            for _ in range(120):
                if not results.empty() or proc.poll() is not None:
                    break
                import time
                time.sleep(0.5)
            assert not results.empty(), f"No result, Chrome status {proc.poll()}, routes {requests[-6:]}"
            assert results.get_nowait() == "passed"
        finally:
            proc.terminate()
            proc.wait(timeout=10)
            server.shutdown()
