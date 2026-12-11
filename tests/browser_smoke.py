import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

with tempfile.TemporaryDirectory() as folder:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
    base=f"http://127.0.0.1:{port}"
    logfile=Path(folder)/"server.log"
    with logfile.open("w") as log:
        p=subprocess.Popen([sys.executable,"-u","portable_start.py","--local","--no-browser","--port",str(port),"--data-dir",str(Path(folder)/"data")],stdout=log,stderr=subprocess.STDOUT)
        try:
            for _ in range(60):
                if p.poll() is not None: raise RuntimeError(logfile.read_text())
                try:
                    urllib.request.urlopen(base+"/health",timeout=1).close();break
                except OSError:time.sleep(1)
            else:raise RuntimeError("Server readiness timeout")
            text=logfile.read_text()
            admin=re.search(r"demo-admin: (\S+)",text).group(1)
            client=re.search(r"demo-client1: (\S+)",text).group(1)
            with sync_playwright() as pw:
                browser=pw.chromium.launch(headless=True)
                desktop=browser.new_context(viewport={"width":1440,"height":900})
                mobile=browser.new_context(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
                def login(ctx,user,pw):
                    page=ctx.new_page();page.goto(base+"/login");page.locator('[name=username]').fill(user);page.locator('[name=password]').fill(pw);page.get_by_role("button",name="Sign in").click();expect(page.get_by_role("heading",name="Academic overview")).to_be_visible();return page
                a=login(desktop,"demo-admin",admin);c=login(mobile,"demo-client1",client)
                expect(c.locator("#records")).not_to_contain_text("Demo Student Two")
                a.get_by_role("row").filter(has_text="DEMO001").get_by_role("link",name="Edit").click()
                a.locator('[name=marks]').fill("97");a.get_by_role("button",name="Save record").click()
                expect(c.locator("#records")).to_contain_text("97%",timeout=12000)
                for route,heading in [("/academics","Subject records"),("/analytics","Analytics"),("/announcements","Announcements"),("/assistant","Campus assistant"),("/accounts","Client accounts"),("/audit","Audit history"),("/control","Control centre")]:
                    a.goto(base+route);expect(a.get_by_role("heading",name=heading)).to_be_visible()
                a.goto(base+"/accounts")
                a.locator('[name=username]').fill("student-04")
                a.locator('[name=password]').fill("test-client-password-01")
                a.locator('[name=confirm_password]').fill("test-client-password-01")
                a.locator('[name=student_id]').select_option(label="DEMO003 · Demo Student Three")
                a.get_by_role("button",name="Create client account").click()
                expect(a.get_by_text("Client account created.",exact=False)).to_be_visible()
                third=browser.new_context()
                d=login(third,"student-04","test-client-password-01")
                expect(d.locator("#records")).to_contain_text("DEMO003")
                a.get_by_role("row").filter(has_text="student-04").get_by_role("link",name="Reset password").click()
                a.locator('[name=password]').fill("test-client-password-02")
                a.locator('[name=confirm_password]').fill("test-client-password-02")
                a.get_by_role("button",name="Reset password").click()
                expect(a.get_by_text("Password reset.",exact=False)).to_be_visible()
                expect(d.locator("#sync-status")).to_contain_text("Session expired",timeout=15000)
                d.goto(base+"/")
                expect(d.get_by_role("heading",name="Welcome to CampusOS.")).to_be_visible()
                d=login(third,"student-04","test-client-password-02")
                expect(d.locator("#records")).to_contain_text("DEMO003")
                a.goto(base+"/control")
                a.get_by_role("button",name="Theme:",exact=False).click()
                assert a.locator("html").get_attribute("data-theme") in ("light","dark","system")
                a.screenshot(path="browser-admin.png",full_page=True)
                c.goto(base+"/analytics");expect(c.get_by_role("heading",name="Analytics")).to_be_visible()
                c.screenshot(path="browser-mobile.png",full_page=True)
                assert c.request.get(base+"/accounts").status==403
                browser.close()
            print("Browser desktop/mobile navigation, live sync, theme and access scope passed.")
        finally:
            p.terminate();p.wait(timeout=15)
