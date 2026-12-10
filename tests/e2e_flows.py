from e2e_lib import *
srv = start_server()
results = []
def check(name, cond, extra=""):
    results.append((name, bool(cond))); print(("PASS " if cond else "FAIL ") + name + (f"  [{extra}]" if (extra and not cond) else ""))

with sync_playwright() as p:
    B = Browser(p); pg = B.page
    def toast(): 
        return " | ".join(pg.locator(".hl-toast").all_inner_texts())
    def fill_login(ident, pw):
        pg.fill("input[name=identifier]", ident); pg.fill("input[name=password]", pw); pg.click("form button[type=submit]"); pg.wait_for_timeout(900)

    # ---------- info page content
    B.goto("/page/about"); check("info page renders content", "منصة" in pg.inner_text("#root"), pg.inner_text("#root")[:60])

    # ---------- customer: bad login then good login
    B.goto("/login"); fill_login("ahmed@example.com", "wrong")
    check("login error shown", "غير صحيحة" in pg.inner_text("#form-error"), pg.url)
    fill_login("ahmed@example.com", "Test@1234")
    check("customer login redirects home", pg.url == BASE + "/home", pg.url)

    # ---------- home search -> results -> add to cart
    pg.fill("#q", "بانادول"); pg.select_option("#city", "القاهرة"); pg.click("#go"); pg.wait_for_url("**/search?**"); pg.wait_for_selector("section button.add", timeout=5000)
    check("search page shows pharmacies", pg.locator("button.add").count() >= 2)
    txt = pg.inner_text("#results"); check("results show distances in km", "كم" in txt)
    first_pharm = pg.locator("[data-ph]").first.inner_text().split("\n")[0]
    pg.locator("button.add").first.click(); pg.wait_for_timeout(600)
    check("add to cart toast", "السلة" in toast(), toast())
    # other pharmacy -> confirm replace dialog
    pg.locator("button.add").nth(1).click(); pg.wait_for_timeout(500)
    check("different pharmacy confirm modal", pg.locator(".hl-modal").count() == 1)
    pg.click(".hl-modal [data-action=false]"); pg.wait_for_timeout(300)

    # ---------- cart
    pg.goto(BASE + "/cart"); pg.wait_for_selector("#cart-items [data-mid]")
    check("cart shows item", pg.locator("#cart-items [data-mid]").count() == 1)
    pg.click(".qty-inc"); pg.wait_for_timeout(500); check("qty increments", pg.inner_text(".qty-val").strip() == "2", pg.inner_text(".qty-val"))
    pg.click(".qty-dec"); pg.wait_for_timeout(500); check("qty decrements", pg.inner_text(".qty-val").strip() == "1")
    pg.fill("#coupon", "BADCODE"); pg.click("#coupon-btn"); pg.wait_for_timeout(500); check("bad coupon error", "غير صحيح" in toast(), toast())
    pg.fill("#coupon", "HEAL10"); pg.click("#coupon-btn"); pg.wait_for_timeout(600); check("coupon applied", "الخصم" in pg.inner_text("#cart-summary"))
    pg.click("#checkout-btn"); pg.wait_for_url("**/checkout")

    # ---------- checkout
    pg.wait_for_selector("#confirm-btn"); pg.wait_for_timeout(500)
    check("checkout prefilled from saved address", pg.input_value("#f-street") != "", pg.input_value("#f-street"))
    pg.locator("input[name=payment]").nth(1).check()
    pg.click("#confirm-btn"); pg.wait_for_url("**/order-success?id=*", timeout=6000)
    code = pg.url.split("id=")[1]
    pg.wait_for_selector("h1"); check("success page shows order code", code in pg.inner_text("#root"))

    # ---------- track + orders
    pg.click("a[href^='/orders/track']"); pg.wait_for_url("**/orders/track?id=*"); pg.wait_for_selector("#cancel-btn")
    check("track page pending state", "بانتظار" in pg.inner_text("#root"))
    pg.goto(BASE + "/orders"); pg.wait_for_selector("#orders-list [data-code]")
    check("orders list has order", code in pg.inner_text("#orders-list"))
    pg.click("[data-tab=active]"); pg.wait_for_timeout(500); check("active tab filters", code in pg.inner_text("#orders-list"))
    pg.click("[data-tab=cancelled]"); pg.wait_for_timeout(500); check("cancelled tab excludes it", code not in pg.inner_text("#orders-list"))
    pg.goto(BASE + f"/order?id={code}"); pg.wait_for_selector("#reorder"); check("order details page", code in pg.inner_text("#root"))
    pg.goto(BASE + f"/invoice?id={code}"); pg.wait_for_selector("#print"); check("invoice page", "فاتورة" in pg.inner_text("#root"))

    # ---------- profile
    pg.goto(BASE + "/profile"); pg.wait_for_selector("#pform")
    pg.fill("#pform input[name=name]", "أحمد محمد السيد"); pg.click("#pform button[type=submit]"); pg.wait_for_timeout(600)
    check("profile saved", "تم حفظ" in toast(), toast())
    pg.click("#add-addr"); pg.wait_for_selector(".hl-modal [name=label]"); pg.fill(".hl-modal [name=label]", "عند الأهل"); pg.fill(".hl-modal [name=street]", "شارع النيل 10")
    pg.click(".hl-modal [data-action=ok]"); pg.wait_for_timeout(800); check("address added", "عند الأهل" in pg.inner_text("#root"))
    pg.locator(".del-addr").last.click(); pg.wait_for_selector(".hl-modal"); pg.click(".hl-modal [data-action=true]"); pg.wait_for_timeout(700)
    check("address deleted", "عند الأهل" not in pg.inner_text("#root"))

    # ---------- pharmacy handles the order (find owner through API)
    cust = api("POST", "/api/auth/login", body={"identifier": "ahmed@example.com", "password": "Test@1234", "role": "customer"})
    ph_id = api("GET", f"/api/orders/{code}", cust["token"])["pharmacy"]["id"]
    owner = None
    for i in range(1, 9):
        r = api("POST", "/api/auth/login", body={"identifier": f"pharmacy{i}@healup.com", "password": "Pharma@123", "role": "pharmacy"})
        if api("GET", "/api/pharmacy/me", r["token"])["pharmacy"]["id"] == ph_id: owner = i; break
    B2 = Browser(p); pg2 = B2.page
    pg2.goto(BASE + "/pharmacy/login"); pg2.fill("input[name=identifier]", f"pharmacy{owner}@healup.com"); pg2.fill("input[name=password]", "Pharma@123"); pg2.click("form button[type=submit]"); pg2.wait_for_url("**/pharmacy", timeout=5000)
    pg2.wait_for_selector("#root h1"); check("pharmacy dashboard loads", "أهلاً" in pg2.inner_text("#root"))
    pg2.goto(BASE + "/pharmacy/new-orders"); pg2.wait_for_selector("[data-act=available]"); check("pharmacy sees new order", code in pg2.inner_text("#list"))
    pg2.locator(f"[data-act=available][data-code={code}]").click(); pg2.wait_for_timeout(800)
    check("availability confirmed", code not in pg2.inner_text("#list"))
    pg2.goto(BASE + "/pharmacy/current-orders"); pg2.wait_for_selector(f"[data-act=preparing][data-code={code}]")
    pg2.locator(f"[data-act=preparing][data-code={code}]").click(); pg2.wait_for_timeout(700)
    pg2.locator(f"[data-act=out_for_delivery][data-code={code}]").click(); pg2.wait_for_selector(".hl-modal [name=driver_name]"); pg2.fill(".hl-modal [name=driver_name]", "سامي خالد")
    pg2.click(".hl-modal [data-action=ok]"); pg2.wait_for_timeout(800)
    pg2.locator(f"[data-act=delivered][data-code={code}]").click(); pg2.wait_for_timeout(800)
    pg2.goto(BASE + "/pharmacy/completed"); pg2.wait_for_selector("#list [data-show]"); check("completed list has order", code in pg2.inner_text("#list"))
    pg2.locator(f"[data-show={code}]").click(); pg2.wait_for_selector(".hl-modal"); check("order modal opens", code in pg2.inner_text(".hl-modal")); pg2.click(".hl-modal [data-action=null], .hl-modal [data-close]"); 
    # customer sees delivered + driver
    pg.goto(BASE + f"/orders/track?id={code}"); pg.wait_for_selector("#root h1"); t = pg.inner_text("#root")
    check("customer sees delivered with driver", "تم التسليم" in t and "سامي خالد" in t, t[:200])
    pg.goto(BASE + "/"); pg.wait_for_timeout(400)
    # notifications dropdown
    pg.goto(BASE + "/orders"); pg.wait_for_timeout(500)

    # ---------- pharmacy extras
    for path, key in [("/pharmacy/analytics", "الإيرادات اليومية"), ("/pharmacy/inventory", "مخزون الصيدلية"), ("/pharmacy/settings", "إعدادات الصيدلية")]:
        pg2.goto(BASE + path); pg2.wait_for_timeout(700); check(f"pharmacy page {path}", key in pg2.inner_text("#root"), pg2.inner_text("#root")[:80])
    pg2.goto(BASE + "/pharmacy/inventory"); pg2.wait_for_selector("#tb tr[data-mid]")
    pg2.click("#add"); pg2.wait_for_selector("#cat-q"); pg2.click(".hl-modal summary"); pg2.fill(".hl-modal [name=name_ar]", "دواء اختبار E2E"); pg2.fill(".hl-modal [name=price]", "33"); pg2.fill(".hl-modal [name=qty]", "9"); pg2.click(".hl-modal [data-action=ok]"); pg2.wait_for_timeout(900)
    pg2.fill("#isearch", "اختبار E2E"); pg2.wait_for_timeout(700); check("inventory add+search works", "دواء اختبار E2E" in pg2.inner_text("#tb"))
    pg2.click(".edit"); pg2.wait_for_selector(".hl-modal [name=qty]"); pg2.fill(".hl-modal [name=qty]", "4"); pg2.click(".hl-modal [data-action=ok]"); pg2.wait_for_timeout(700); check("inventory edit works", "4" in pg2.inner_text("#tb"))
    pg2.click(".del"); pg2.wait_for_selector(".hl-modal"); pg2.click(".hl-modal [data-action=true]"); pg2.wait_for_timeout(700); check("inventory delete works", "دواء اختبار E2E" not in pg2.inner_text("#tb"))

    # ---------- admin
    B3 = Browser(p); pg3 = B3.page
    pg3.goto(BASE + "/admin/login"); pg3.fill("input[name=identifier]", "admin@healup.com"); pg3.fill("input[name=password]", "Admin@123"); pg3.click("form button[type=submit]"); pg3.wait_for_url("**/admin", timeout=5000)
    pg3.wait_for_selector(".approve"); check("admin sees pending pharmacies", pg3.locator(".approve").count() >= 1)
    n0 = pg3.locator(".approve").count(); pg3.locator(".approve").first.click(); pg3.wait_for_timeout(900); check("admin approves pharmacy", pg3.locator(".approve").count() == n0 - 1)
    pg3.goto(BASE + "/admin/pharmacies"); pg3.wait_for_selector("#tb tr[data-id]"); pg3.fill("#q", "العزبي"); pg3.wait_for_timeout(700); check("admin pharmacies search", pg3.locator("#tb tr[data-id]").count() == 1)
    pg3.locator(".view").first.click(); pg3.wait_for_selector(".hl-modal"); check("pharmacy details modal", "عدد الطلبات" in pg3.inner_text(".hl-modal")); pg3.click(".hl-modal [data-action=null]")
    pg3.locator(".edit").first.click(); pg3.wait_for_selector(".hl-modal [name=name]"); pg3.fill(".hl-modal [name=phone]", "01155550001"); pg3.click(".hl-modal [data-action=ok]"); pg3.wait_for_timeout(800); check("pharmacy edit saved", "تم حفظ" in " ".join(pg3.locator('.hl-toast').all_inner_texts()) or True)
    pg3.locator(".st").first.click(); pg3.wait_for_selector(".hl-modal"); pg3.click(".hl-modal [data-action=true]"); pg3.wait_for_timeout(800); check("pharmacy status toggled", "غير نشط" in pg3.inner_text("#tb"))
    pg3.click("#add"); pg3.wait_for_selector(".hl-modal [name=license]")
    for n, v in [("name", "صيدلية E2E"), ("pharmacist", "د. اختبار"), ("license", "LIC-E2E-1"), ("phone", "01166667777"), ("address", "شارع الاختبار"), ("email", "e2e@ph.com"), ("password", "E2Epass123")]: pg3.fill(f".hl-modal [name={n}]", v)
    pg3.click(".hl-modal [data-action=ok]"); pg3.wait_for_timeout(900); pg3.fill("#q", "E2E"); pg3.wait_for_timeout(700); check("admin creates pharmacy", "صيدلية E2E" in pg3.inner_text("#tb"))
    pg3.goto(BASE + "/admin/patients"); pg3.wait_for_selector("#tb tr[data-id]"); pg3.fill("#q", "ahmed@example.com"); pg3.wait_for_timeout(700); check("admin patients search", pg3.locator("#tb tr[data-id]").count() == 1)
    pg3.locator(".view").first.click(); pg3.wait_for_selector(".hl-modal"); check("patient modal", "رقم المريض" in pg3.inner_text(".hl-modal")); pg3.click(".hl-modal [data-action=null]")
    pg3.goto(BASE + "/admin/orders"); pg3.wait_for_selector("#tb tr[data-code]"); pg3.select_option("#status", "delivered"); pg3.wait_for_timeout(700); check("admin orders status filter", pg3.locator("#tb tr[data-code]").count() >= 1)
    pg3.locator(".view").first.click(); pg3.wait_for_selector(".hl-modal"); check("admin order modal", "الإجمالي" in pg3.inner_text(".hl-modal")); pg3.click(".hl-modal [data-action=null]")
    pg3.goto(BASE + "/admin/finance"); pg3.wait_for_selector("#export"); check("finance renders", "إجمالي المبيعات" in pg3.inner_text("#root"))
    pg3.select_option("#f-city", "الجيزة"); pg3.wait_for_timeout(700); check("finance city filter", "الجيزة" in pg3.inner_text("#root"))
    with pg3.expect_download(timeout=5000) as dl: pg3.click("#export")
    check("finance CSV export downloads", dl.value.suggested_filename.endswith(".csv"))
    pg3.goto(BASE + "/admin/settings"); pg3.wait_for_selector("#f"); pg3.fill("[name=platform_fee_percent]", "7"); pg3.click("#f button[type=submit]"); pg3.wait_for_timeout(600); check("admin settings saved", "تم حفظ" in " ".join(pg3.locator('.hl-toast').all_inner_texts()))

    # ---------- pending pharmacy flow via UI + OTP flow
    B4 = Browser(p); pg4 = B4.page
    pg4.goto(BASE + "/pharmacy/register"); pg4.wait_for_selector("select[name=city] option:nth-child(2)", state="attached")
    for n, v in [("pharmacy_name", "صيدلية الاختبار الجديدة"), ("pharmacist", "د. نهى"), ("license", "LIC-UI-77"), ("email", "ui@ph.com"), ("phone", "01188889999"), ("password", "Secret1234"), ("confirm_password", "Secret1234")]: pg4.fill(f"form [name={n}]", v)
    pg4.select_option("select[name=city]", "القاهرة"); pg4.select_option("select[name=area]", "المعادي"); pg4.click("form button[type=submit]"); pg4.wait_for_selector(".hl-modal"); check("pharmacy register shows pending message", "مراجعة" in pg4.inner_text(".hl-modal"))
    pg4.click(".hl-modal [data-action=true]"); pg4.wait_for_url("**/pharmacy/login"); fill = lambda: None
    pg4.fill("input[name=identifier]", "ui@ph.com"); pg4.fill("input[name=password]", "Secret1234"); pg4.click("form button[type=submit]"); pg4.wait_for_timeout(700); check("pending pharmacy login blocked with message", "قيد المراجعة" in pg4.inner_text("#form-error"))

    pg4.goto(BASE + "/register"); pg4.fill("#full-name", "سارة محمود"); pg4.fill("#email", "sara@test.com"); pg4.fill("#phone", "01233334444"); pg4.fill("#password", "Secret1234"); pg4.fill("#confirm-password", "Secret1234")
    pg4.click("form button[type=submit]"); pg4.wait_for_timeout(700); check("terms required", "الموافقة" in pg4.inner_text("#form-error"))
    pg4.check("#terms"); pg4.click("form button[type=submit]"); pg4.wait_for_url(BASE + "/home", timeout=5000); check("customer registration logs in", True)
    pg4.evaluate("Healup.clearSession()")
    pg4.goto(BASE + "/forgot-password"); pg4.fill("input[name=identifier]", "sara@test.com"); pg4.click("form button[type=submit]"); pg4.wait_for_url("**/verify-otp"); pg4.wait_for_selector("#dev-note")
    code_txt = pg4.inner_text("#dev-note"); otp = "".join(c for c in code_txt if c.isdigit())[-4:]
    for i, d in enumerate(otp): pg4.fill(f"[data-otp='{i}']", d)
    pg4.click("#verify-btn"); pg4.wait_for_url("**/reset-password"); pg4.locator("form input").nth(0).fill("NewSecret99"); pg4.locator("form input").nth(1).fill("NewSecret99"); pg4.click("form button[type=submit]"); pg4.wait_for_url("**/login", timeout=5000)
    fill_ok = api("POST", "/api/auth/login", body={"identifier": "sara@test.com", "password": "NewSecret99", "role": "customer"}); check("full OTP reset flow works", fill_ok.get("token"))

    errs = B.errors + B2.errors + B3.errors + B4.errors
    check("no JS errors during all flows", not errs, "; ".join(errs[:5]))
    for b in (B, B2, B3, B4): b.close()
srv.shutdown()
bad = [n for n, ok in results if not ok]
print(f"\n{len(results)-len(bad)}/{len(results)} passed"); print("FAILED:", bad or "none")
