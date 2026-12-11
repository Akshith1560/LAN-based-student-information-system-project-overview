"""Native Android bridge, using the same CampusOS Flask/SQLite implementation."""
import sys
import threading
import time
import urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from portable_start import prepare, lan_ip
from waitress import create_server

_server = None
_thread = None
_lock = threading.Lock()

def start(root, ip=""):
    global _server, _thread
    with _lock:
        if _thread and _thread.is_alive():
            raise RuntimeError("Server already running")
        if ip and not lan_ip(ip):
            raise ValueError("Private IPv4 required")
        data=Path(root)/"campus-data"
        app, passwords=prepare(data)
        if ip:
            app.config["CAMPUS_LAN_URLS"]=(f"http://{ip}:8000",)
            app.config["CAMPUS_LAN_LABELS"]=("Android selected interface",)
        _server=create_server(app,listen=f"127.0.0.1:8000 {ip}:8000" if ip else "127.0.0.1:8000")
        _thread=threading.Thread(target=_server.run,daemon=True)
        _thread.start()
        try:
            for _ in range(20):
                try:
                    with urllib.request.urlopen("http://127.0.0.1:8000/health",timeout=1) as response:
                        if response.status==200:break
                except OSError:time.sleep(.25)
            else:raise RuntimeError("Server health check failed")
        except Exception:
            _server.close();_thread.join(timeout=5);raise
        return "\n".join(["Host: http://127.0.0.1:8000",
            f"Client: http://{ip}:8000" if ip else "Local-only mode",
            "Passwords rotate when restarted. Keep these private.",
            *[f"{k}: {v}" for k,v in passwords.items()]])

def stop():
    global _server,_thread
    with _lock:
        if _server is not None:
            _server.close()
        if _thread is not None:
            _thread.join(timeout=5)
            if _thread.is_alive():
                raise RuntimeError("Server stop incomplete")
        _server=_thread=None
