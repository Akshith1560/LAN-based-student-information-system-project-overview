"""Best-effort local multicast DNS and atomic LAN discovery snapshots."""
import re
import secrets
import socket
import threading
import time
from pathlib import Path

SERVICE_TYPE = "_campusos._tcp.local."

def persistent_name(data_dir):
    path = Path(data_dir) / ".discovery-name"
    try:
        value = path.read_text(encoding="ascii").strip()
        if re.fullmatch(r"campusos-[0-9a-f]{10}", value):
            return value
    except (OSError, UnicodeError):
        pass
    value = "campusos-" + secrets.token_hex(5)
    path.write_text(value + "\n", encoding="ascii")
    return value

class MDNSPublisher:
    def __init__(self):
        self.zeroconf = self.info = None

    def publish(self, ip, port, name):
        from zeroconf import IPVersion, ServiceInfo, Zeroconf
        self.close()
        zc = Zeroconf(interfaces=[ip], ip_version=IPVersion.V4Only)
        try:
            info = ServiceInfo(SERVICE_TYPE, name + "." + SERVICE_TYPE,
                addresses=[socket.inet_aton(ip)], port=port,
                properties={"path":"/login", "version":"1.2.0"},
                server=name + ".local.")
            zc.register_service(info, allow_name_change=False)
        except Exception:
            zc.close()
            raise
        self.zeroconf, self.info = zc, info

    def close(self):
        zc, info = self.zeroconf, self.info
        self.zeroconf = self.info = None
        if zc is not None:
            try:
                if info is not None:
                    zc.unregister_service(info)
            finally:
                zc.close()

class NetworkDiscovery:
    def __init__(self, candidates, port, name, enabled=True, local_only=False,
                 explicit_bind=False, publisher=None, interval=10):
        self.candidates, self.port, self.name = candidates, port, name
        self.enabled = enabled and not local_only
        self.local_only, self.explicit_bind = local_only, explicit_bind
        self.publisher = publisher or MDNSPublisher()
        self.interval = interval
        self.stop = threading.Event()
        self.thread = None
        self.lock = threading.Lock()
        self.published = None
        self.revision = 0
        self.state = {"revision":0,"interfaces":[],"hostname_url":None,
                      "discovery":"starting","mode":"local" if local_only else "bound" if explicit_bind else "lan",
                      "last_checked":None}

    def snapshot(self):
        with self.lock:
            return {**self.state, "interfaces":[dict(item) for item in self.state["interfaces"]]}

    def refresh(self):
        try:
            candidates = [] if self.local_only else list(self.candidates())
        except Exception:
            candidates = []
        interfaces = [{"url":f"http://{ip}:{self.port}","label":label} for ip,label in candidates]
        primary = candidates[0][0] if candidates else None
        hostname_url = None
        status = "disabled" if not self.enabled else "no-interface"
        desired = primary if self.enabled else None
        if self.published != desired:
            try:
                self.publisher.close()
            except Exception:
                pass
            self.published = None
        if desired:
            try:
                if self.published != desired:
                    self.publisher.publish(desired,self.port,self.name)
                    self.published = desired
                status = "advertised"
                hostname_url = f"http://{self.name}.local:{self.port}"
            except Exception:
                status = "unavailable"
                self.published = None
                try:
                    self.publisher.close()
                except Exception:
                    pass
        with self.lock:
            old = self.state
            if (old["interfaces"],old["hostname_url"],old["discovery"]) != (interfaces,hostname_url,status):
                self.revision += 1
            self.state = {"revision":self.revision,"interfaces":interfaces,
                          "hostname_url":hostname_url,"discovery":status,
                          "mode":old["mode"],"last_checked":int(time.time())}

    def start(self):
        if self.local_only:
            return
        def watch():
            while not self.stop.wait(self.interval):
                self.refresh()
        self.thread = threading.Thread(target=watch,daemon=True,name="campus-network")
        self.thread.start()

    def close(self):
        self.stop.set()
        if self.thread:
            self.thread.join(timeout=20)
        try:
            self.publisher.close()
        except Exception:
            pass
