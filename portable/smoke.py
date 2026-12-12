"""Exercise the frozen executable from a fresh temporary data directory."""
import http.cookiejar
import json
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

exe = str(Path(sys.argv[1]).resolve())
subprocess.run([exe, "--self-test"], check=True, timeout=90)
subprocess.run([exe, "--recovery-self-test"], check=True, timeout=90)
with tempfile.TemporaryDirectory() as tmp:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    log = Path(tmp) / "startup.log"
    with log.open("w+") as output:
        proc = subprocess.Popen([exe, "--local", "--no-browser", "--port", str(port),
            "--data-dir", str(Path(tmp) / "data")], stdout=output, stderr=subprocess.STDOUT)
        try:
            for _ in range(60):
                if proc.poll() is not None:
                    raise RuntimeError("Server exited before health check")
                try:
                    with urllib.request.urlopen(base + "/health", timeout=2) as response:
                        assert json.load(response) == {"status": "ready"}
                    break
                except OSError:
                    time.sleep(1)
            else:
                raise RuntimeError("Server readiness timeout")
            with urllib.request.urlopen(base + "/login", timeout=5) as response:
                assert "Welcome to CampusOS" in response.read().decode()
            with urllib.request.urlopen(base + "/static/app.css", timeout=5) as response:
                assert len(response.read()) > 100
            assert (Path(tmp) / "data" / "campus-demo.sqlite3").exists()
            second = subprocess.run([exe, "--local", "--no-browser", "--port", str(port+1 if port<65535 else port-1),
                "--data-dir", str(Path(tmp) / "data")], capture_output=True, text=True, timeout=20)
            assert second.returncode != 0 and "Another CampusOS server" in second.stderr
            print("Frozen server, HTML/CSS, persistent database and duplicate-instance protection passed.")
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            output.seek(0)
            print(output.read())
