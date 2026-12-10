import sys
from e2e_lib import *
import backend as appmod
role = sys.argv[1]
srv = start_server()
PAGES = {
 "public": ["/", "/home", "/search?q=بانادول&city=القاهرة", "/login", "/register", "/forgot-password", "/reset-password", "/pharmacy/login", "/pharmacy/register", "/admin/login", "/page/about", "/page/contact", "/nope"],
 "customer": ["/cart", "/checkout", "/orders", "/profile", "/order-success", "/order", "/orders/track", "/invoice"],
 "pharmacy": ["/pharmacy", "/pharmacy/new-orders", "/pharmacy/current-orders", "/pharmacy/completed", "/pharmacy/analytics", "/pharmacy/inventory", "/pharmacy/settings"],
 "admin": ["/admin", "/admin/pharmacies", "/admin/patients", "/admin/orders", "/admin/finance", "/admin/settings"],
}
OBS = """()=>{window.__m=0;window.__r=0;new MutationObserver(()=>window.__m++).observe(document.documentElement,{subtree:true,childList:true,attributes:true,characterData:true});}"""
def desc(h): return h[:110].replace("\n", " ")
with sync_playwright() as p:
    B = Browser(p); pg = B.page
    pg.on("request", lambda r: setattr(B, "reqs", getattr(B, "reqs", 0) + 1) if "/api/" in r.url else None)
    if role != "public":
        cred = {"customer": ("ahmed@example.com", "Test@1234"), "pharmacy": ("pharmacy1@healup.com", "Pharma@123"), "admin": ("admin@healup.com", "Admin@123")}[role]
        r = api("POST", "/api/auth/login", body={"identifier": cred[0], "password": cred[1], "role": role}); B.login_session(r["token"], r["user"])
        if role == "customer":   # يحتاج طلباً وسلة لاختبار الصفحات
            o = api("GET", "/api/orders", r["token"])["items"][0]["code"]
            import urllib.parse as up
            m = api("GET", "/api/search?"+up.urlencode({"q":"بانادول","city":"القاهرة","area":"المعادي"}))["results"][0]; ph = m["pharmacies"][0]["pharmacy_id"]
            api("POST", "/api/cart/items", r["token"], {"pharmacy_id": ph, "medicine_id": m["medicine"]["id"], "qty": 1})
            PAGES["customer"] = ["/cart", "/checkout", "/orders", "/profile", f"/order-success?id={o}", f"/order?id={o}", f"/orders/track?id={o}", f"/invoice?id={o}"]
    problems = []; total = 0
    for path in PAGES[role]:
        B.goto(path); pg.wait_for_timeout(500)
        if path == "/forgot-password" or path == "/reset-password": pass
        n = 0
        for _try in range(4):
            try:
                pg.wait_for_load_state("load"); pg.wait_for_timeout(900)
                n = pg.evaluate("""()=>[...document.querySelectorAll('button,a[href]')].filter(e=>{const r=e.getBoundingClientRect();const cs=getComputedStyle(e);return cs.display!='none'&&cs.visibility!='hidden'&&!e.closest('.hidden')&&!e.closest('.hl-modal')}).length""")
                break
            except Exception: B.goto(path)
        base_url = pg.url
        for i in range(n):
            if pg.url != base_url or pg.locator(".hl-modal").count():
                B.goto(path if path != "/search?q=بانادول&city=القاهرة" else path); pg.wait_for_timeout(400); base_url = pg.url
            try:
              pg.wait_for_timeout(200)
              info = pg.evaluate("""(i)=>{const els=[...document.querySelectorAll('button,a[href]')].filter(e=>{const cs=getComputedStyle(e);return cs.display!='none'&&cs.visibility!='hidden'&&!e.closest('.hidden')&&!e.closest('.hl-modal')});const e=els[i];if(!e)return null;
                return {tag:e.tagName,href:e.getAttribute('href'),text:e.innerText.trim().slice(0,40),type:e.getAttribute('type'),dis:e.disabled,html:e.outerHTML.slice(0,140),wired:!!e.dataset.wired,sub:e.type==='submit'}}""", i)
            except Exception:
              B.goto(path); pg.wait_for_timeout(500); base_url = pg.url; continue
            if not info: continue
            total += 1
            label = f"{path} :: {info['tag']} '{info['text']}' href={info['href']}"
            txt = info["text"]
            if "تسجيل الخروج" in txt or info["dis"]: continue
            if txt == "إرسال كود التحقق": continue  # تحقق HTML5 الأصلي (required) يمنع الإرسال الفارغ
            if info["tag"] == "A" and info["href"] and info["href"].startswith(("mailto:", "tel:")): continue
            if info["tag"] == "A" and info["href"] and not info["href"].startswith(("#", "mailto:", "tel:", "javascript")):
                href = info["href"]
                if href.startswith("http"): continue
                status = pg.evaluate("async (h)=>{const r=await fetch(h);return r.status}", href)
                if status >= 400: problems.append(f"BROKEN LINK {label} -> {status}")
                continue
            B.reqs = 0; pg.evaluate(OBS)
            try: pg.evaluate("(i)=>{const els=[...document.querySelectorAll('button,a[href]')].filter(e=>{const cs=getComputedStyle(e);return cs.display!='none'&&cs.visibility!='hidden'&&!e.closest('.hidden')&&!e.closest('.hl-modal')});els[i].click()}", i)
            except Exception as ex: problems.append(f"CLICK ERROR {label}: {ex}"); continue
            pg.wait_for_timeout(450)
            try:
                changed = pg.url != base_url or pg.evaluate("window.__m") > 0 or B.reqs > 0
            except Exception: changed = True   # الصفحة تنقلت
            if not changed: problems.append(f"NO EFFECT {label} | {desc(info['html'])}")
            if pg.locator(".hl-modal").count(): 
                try: pg.keyboard.press("Escape")
                except Exception: pass
    print(f"[{role}] clicked {total} elements across {len(PAGES[role])} pages; JS errors: {len(B.errors)}")
    for e in B.errors[:8]: print("  JSERR", e[:180])
    for pr in problems: print("  ", pr)
    B.close()
srv.shutdown()
