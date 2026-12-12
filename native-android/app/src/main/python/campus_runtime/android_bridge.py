"""Native Android bridge; bind only loopback and explicitly chosen private address."""
import sys
import threading
import time
import json
import urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from portable_start import prepare, lan_ip, local_bind_available
from waitress import create_server

_server = None
_thread = None
_ip = ""
_lock = threading.Lock()

def probe(ip):
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(f"http://{ip}:8000/health",timeout=2) as response:
        if response.status!=200 or json.load(response)!={"status":"ready"}:
            raise RuntimeError("CampusOS health response not ready")

def diagnostics():
    lines=[]
    for address in ["127.0.0.1"]+([_ip] if _ip else []):
        try:
            probe(address)
            lines.append(f"PASS: http://{address}:8000/health (phone-side check)")
        except Exception as exc:
            lines.append(f"FAIL: http://{address}:8000/health ({type(exc).__name__})")
    if _ip:
        lines.append(f"On laptop open http://{_ip}:8000/health then http://{_ip}:8000/")
        lines.append("Phone-side checks do not prove another device can reach this address. Check same Wi-Fi and router client isolation with the network owner.")
    else:
        lines.append("Local-only mode: laptop cannot connect. Stop and enable LAN access.")
    return "\n".join(lines)

def start(root, ip=""):
    global _server, _thread, _ip
    with _lock:
        if _thread and _thread.is_alive():
            raise RuntimeError("Server already running")
        if ip and (not lan_ip(ip) or not local_bind_available(ip)):
            raise ValueError("Select an assigned private IPv4 address on this phone")
        data=Path(root)/"campus-data"
        app, passwords=prepare(data)
        if ip:
            app.config["CAMPUS_LAN_URLS"]=(f"http://{ip}:8000",)
            app.config["CAMPUS_LAN_LABELS"]=("Android selected interface",)
        _server=create_server(app,listen=f"127.0.0.1:8000 {ip}:8000" if ip else "127.0.0.1:8000")
        _thread=threading.Thread(target=_server.run,daemon=True)
        _thread.start()
        _ip=ip
        try:
            for _ in range(20):
                try:
                    probe("127.0.0.1")
                    if ip:probe(ip)
                    break
                except (OSError,RuntimeError):time.sleep(.25)
            else:raise RuntimeError("Local or selected LAN listener failed health check")
        except Exception:
            _server.close();_thread.join(timeout=5);raise
        return "\n".join(["Host: http://127.0.0.1:8000",
            f"Client: http://{ip}:8000" if ip else "Local-only mode",
            diagnostics(),
            "Passwords rotate when restarted. Keep these private.",
            *[f"{k}: {v}" for k,v in passwords.items()]])

def stop():
    global _server,_thread,_ip
    with _lock:
        if _server is not None:
            _server.close()
        if _thread is not None:
            _thread.join(timeout=5)
            if _thread.is_alive():
                raise RuntimeError("Server stop incomplete")
        _server=_thread=None
        _ip=""
