"""Exercise actual HTTP via non-loopback host address on CI, not an Android emulator."""
import sys
import tempfile
import urllib.request
import urllib.parse
import http.cookiejar
import re
from pathlib import Path

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/"native-android/app/src/main/python"))
from campus_runtime import android_bridge as bridge
from portable_start import network_candidates,local_bind_available
ip=next((ip for ip,_ in network_candidates() if local_bind_available(ip)),None)
assert ip, "Runner needs a private IPv4 interface"
def browser():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def sign_in(opener,url,user,password):
    page=opener.open(url+"/login",timeout=5).read().decode()
    csrf=re.search(r'name="csrf_token" value="([^"]+)"',page).group(1)
    data=urllib.parse.urlencode({"username":user,"password":password,"csrf_token":csrf}).encode()
    return opener.open(url+"/login",data,timeout=5).read().decode()
with tempfile.TemporaryDirectory() as folder:
    try:
        info=bridge.start(folder,ip)
        assert "PASS: http://"+ip+":8000/health" in info
        client_pw=re.search(r"demo-client1: (\S+)",info).group(1)
        admin_pw=re.search(r"demo-admin: (\S+)",info).group(1)
        url=f"http://{ip}:8000"
        data=sign_in(browser(),url,"demo-client1",client_pw)
        assert "Demo Student One" in data and "Demo Student Two" not in data
        denied=sign_in(browser(),url,"demo-admin",admin_pw)
        assert "Invalid credentials or access is not permitted" in denied
        assert "Academic overview" in sign_in(browser(),"http://127.0.0.1:8000","demo-admin",admin_pw)
    finally:
        bridge.stop()
print("Bridge LAN health, client record scope, remote administrator denial and local administrator access passed.")
