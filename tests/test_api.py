import os, sys, tempfile, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import backend as appmod

tmp = tempfile.mkdtemp()
app = appmod.create_app(db_path=os.path.join(tmp, "t.db"), dev_otp=True)
c = app.test_client()
fails = []
def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name, extra if not cond else "")
    if not cond: fails.append(name)
def call(method, url, token=None, **kw):
    h = {"Authorization": f"Bearer {token}"} if token else {}
    r = getattr(c, method)(url, headers=h, **kw)
    try: j = r.get_json()
    except Exception: j = None
    return r.status_code, j
def login(ident, pw, role):
    s, j = call("post", "/api/auth/login", json={"identifier": ident, "password": pw, "role": role})
    return s, j

# ---- auth
s, j = login("ahmed@example.com", "Test@1234", "customer"); check("customer login", s == 200 and j["token"]); T = j["token"]
s, j = login("ahmed@example.com", "bad", "customer"); check("bad password 401", s == 401)
s, j = login("ahmed@example.com", "Test@1234", "admin"); check("role mismatch 403", s == 403)
s, j = login("01012345678", "Test@1234", "customer"); check("login by phone", s == 200)
s, j = login("admin@healup.com", "Admin@123", "admin"); check("admin login", s == 200); A = j["token"]
s, j = login("pharmacy1@healup.com", "Pharma@123", "pharmacy"); check("pharmacy login", s == 200); P1 = j["token"]
s, j = login("pharmacy10@healup.com", "Pharma@123", "pharmacy"); check("pending pharmacy blocked", s == 403, j)
s, j = login("LIC-88037", "Pharma@123", "pharmacy"); check("pharmacy login by license", s == 200, j)
s, j = call("get", "/api/auth/me"); check("me needs auth", s == 401)
s, j = call("get", "/api/admin/dashboard", T); check("customer can't access admin", s == 403)
s, j = call("get", "/api/pharmacy/dashboard", T); check("customer can't access pharmacy api", s == 403)

# ---- register
s, j = call("post", "/api/auth/register", json={"role": "customer", "name": "منى سمير", "email": "mona@test.com", "phone": "01155556666", "password": "Secret123", "confirm_password": "Secret123"})
check("register customer", s == 201 and j["token"], j)
s, j = call("post", "/api/auth/register", json={"role": "customer", "name": "منى سمير", "email": "mona@test.com", "phone": "01155556667", "password": "Secret123"}); check("dup email 409", s == 409)
s, j = call("post", "/api/auth/register", json={"role": "customer", "name": "x", "email": "bad", "phone": "1", "password": "1"}); check("invalid register 400", s == 400)
s, j = call("post", "/api/auth/register", json={"role": "pharmacy", "name": "د. هبة", "pharmacy_name": "صيدلية هبة", "license": "LIC-777777", "email": "heba@test.com", "phone": "01099998888", "password": "Secret123", "city": "القاهرة", "area": "المعادي"})
check("register pharmacy pending", s == 201 and j["pending"], j)
s, j = login("heba@test.com", "Secret123", "pharmacy"); check("new pharmacy blocked until approved", s == 403)

# ---- OTP reset flow
s, j = call("post", "/api/auth/forgot", json={"identifier": "mona@test.com"}); check("forgot gives dev code", s == 200 and len(j.get("dev_code", "")) == 4); code = j["dev_code"]
s, j = call("post", "/api/auth/verify-otp", json={"identifier": "mona@test.com", "code": "0000" if code != "0000" else "1111"}); check("wrong otp rejected", s == 400)
s, j = call("post", "/api/auth/verify-otp", json={"identifier": "mona@test.com", "code": code}); check("otp ok", s == 200 and j["reset_token"]); rt = j["reset_token"]
s, j = call("post", "/api/auth/reset", json={"reset_token": rt, "password": "NewPass999", "confirm_password": "NewPass999"}); check("reset ok", s == 200)
s, j = login("mona@test.com", "NewPass999", "customer"); check("login with new password", s == 200)
s, j = call("post", "/api/auth/forgot", json={"identifier": "nobody@x.com"}); check("forgot unknown no enumeration", s == 200 and "dev_code" not in j)

# ---- search (demo customer in Maadi)
s, j = call("get", "/api/search?q=بانادول&city=القاهرة&area=المعادي"); check("search finds panadol", s == 200 and j["results"] and j["results"][0]["pharmacies"], j)
r0 = j["results"][0]; ds = [p["distance_km"] for p in r0["pharmacies"]]; check("sorted by distance", ds == sorted(ds), ds)
s, j = call("get", "/api/search?q=%D8%A8%D8%A7%D9%86%D8%A7%D8%AF%D9%88%D9%84"); check("search without location ok", s == 200 and not j["has_origin"])
s, j = call("get", "/api/search?q=ريميكاد&city=القاهرة&area=المعادي"); rm = j["results"][0]
check("rare drug found far away (Alex)", rm["available"] and rm["pharmacies"][0]["tier"] == "far" and "وسّعنا" in (rm["note"] or ""), rm)
s, j = call("get", "/api/search?q=فيتامين سي&city=القاهرة&area=المعادي"); check("arabic normalization search", s == 200 and j["results"])
s, j = call("get", "/api/search?q=x"); check("short query 400", s == 400)
s, j = call("get", "/api/search?q=ضغططط"); check("no results graceful", s == 200 and j["results"] == [])

# ---- cart + checkout
s, j = call("get", "/api/cart"); check("cart needs login", s == 401)
ph = r0["pharmacies"][0]; mid = r0["medicine"]["id"]
s, j = call("post", "/api/cart/items", T, json={"pharmacy_id": ph["pharmacy_id"], "medicine_id": mid, "qty": 2}); check("add to cart", s == 200, j)
s, j = call("get", "/api/cart", T); check("cart has item", j["count"] == 2 and j["totals"]["subtotal"] > 0, j)
other = [p for p in r0["pharmacies"] if p["pharmacy_id"] != ph["pharmacy_id"]][0]
s, j = call("post", "/api/cart/items", T, json={"pharmacy_id": other["pharmacy_id"], "medicine_id": mid, "qty": 1}); check("different pharmacy 409", s == 409 and j["code"] == "different_pharmacy")
s, j = call("patch", f"/api/cart/items/{mid}", T, json={"qty": 3}); check("update qty", s == 200 and j["count"] == 3)
s, j = call("patch", f"/api/cart/items/{mid}", T, json={"qty": 99999}); check("qty over stock rejected", s == 409)
s, j = call("post", "/api/cart/coupon", T, json={"code": "BADCODE"}); check("bad coupon", s == 400)
s, j = call("post", "/api/cart/coupon", T, json={"code": "heal10"}); check("good coupon", s == 200 and j["totals"]["discount"] > 0, j)
s, j = call("post", "/api/orders", T, json={"delivery_type": "delivery", "payment_method": "cash", "city": "القاهرة"}); check("checkout needs address", s == 400)
s, j = call("post", "/api/orders", T, json={"delivery_type": "delivery", "payment_method": "cash", "city": "القاهرة", "area": "المعادي", "address": "شارع 9، عمارة 12"})
check("create order", s == 201 and j["code"].startswith("HLP-"), j); code = j["code"]
s, j = call("get", "/api/cart", T); check("cart cleared", j["count"] == 0)
s, j = call("get", f"/api/orders/{code}", T); check("order readable", s == 200 and j["status"] == "pending" and j["items"], j)
s, j = call("get", "/api/orders?status=active", T); check("orders list", any(o["code"] == code for o in j["items"]))
tot = j["items"][0]["total"]

# ---- pharmacy handles order
ph_user = None
for i in range(1, 9):
    _, jj = login(f"pharmacy{i}@healup.com", "Pharma@123", "pharmacy")
    _, me = call("get", "/api/pharmacy/me", jj["token"])
    if me["pharmacy"]["id"] == ph["pharmacy_id"]: ph_user = jj["token"]; break
check("found owning pharmacy", ph_user is not None)
s, j = call("get", "/api/pharmacy/orders?group=new", ph_user); check("pharmacy sees new order", any(o["code"] == code for o in j["items"]), j.get("items") and [o["code"] for o in j["items"]])
s, j = call("get", f"/api/orders/{code}", P1); check("pharmacy can't use customer endpoint", s == 403)
# other pharmacy must not see it
other_tok = [login(f"pharmacy{i}@healup.com", "Pharma@123", "pharmacy")[1]["token"] for i in (1, 2, 3)]
for t in other_tok:
    _, me = call("get", "/api/pharmacy/me", t)
    if me["pharmacy"]["id"] != ph["pharmacy_id"]:
        s, j = call("get", f"/api/pharmacy/orders/{code}", t); check("other pharmacy can't see order", s == 404); break
before = call("get", "/api/pharmacy/inventory?q=بانادول", ph_user)[1]["items"][0]["qty"]
s, j = call("post", f"/api/pharmacy/orders/{code}/action", ph_user, json={"action": "delivered"}); check("invalid transition 409", s == 409)
s, j = call("post", f"/api/pharmacy/orders/{code}/action", ph_user, json={"action": "available"}); check("available -> confirmed", s == 200 and j["result"] == "confirmed", j)
after = call("get", "/api/pharmacy/inventory?q=بانادول", ph_user)[1]["items"][0]["qty"]
check("stock reserved", after == before - 3, (before, after))
for act, res in [("preparing", "preparing"), ("out_for_delivery", "out_for_delivery"), ("delivered", "delivered")]:
    s, j = call("post", f"/api/pharmacy/orders/{code}/action", ph_user, json={"action": act}); check(f"action {act}", s == 200 and j["result"] == res, j)
s, j = call("get", f"/api/orders/{code}", T); check("customer sees delivered + driver + timeline", j["status"] == "delivered" and j["driver_name"] and len(j["events"]) >= 5 and j["payment_status"] == "paid", j)
s, j = call("get", "/api/notifications", T); check("customer notifications", j["unread"] > 0)
s, j = call("post", f"/api/orders/{code}/cancel", T); check("can't cancel delivered", s == 400)
s, j = call("post", f"/api/orders/{code}/reorder", T); check("reorder fills cart", s == 200, j)

# ---- reroute on unavailable
call("post", "/api/cart/items", T, json={"pharmacy_id": ph["pharmacy_id"], "medicine_id": mid, "qty": 1})
s, j = call("post", "/api/orders", T, json={"delivery_type": "delivery", "payment_method": "card", "city": "القاهرة", "area": "المعادي", "address": "شارع 9 عمارة 12"}); c2 = j["code"]
s, j = call("post", f"/api/pharmacy/orders/{c2}/action", ph_user, json={"action": "unavailable"}); check("unavailable reroutes", s == 200 and j["result"] == "rerouted", j)
s, j = call("get", f"/api/orders/{c2}", T); check("order moved to another pharmacy, still pending", j["pharmacy"]["id"] != ph["pharmacy_id"] and j["status"] == "pending", j["pharmacy"])
s, j = call("get", f"/api/pharmacy/orders/{c2}", ph_user); check("old pharmacy lost access", s == 404)
s, j = call("post", f"/api/orders/{c2}/cancel", T, json={"reason": "test"}); check("customer cancels pending", s == 200)
s, j = call("get", f"/api/orders/{c2}", T); check("cancelled + refunded", j["status"] == "cancelled" and j["payment_status"] == "refunded")

# prescription requirement
s, j = call("get", "/api/search?q=اوجمنتين&city=القاهرة&area=المعادي"); aug = j["results"][0]; ap = aug["pharmacies"][0]
call("post", "/api/cart/items", T, json={"pharmacy_id": ap["pharmacy_id"], "medicine_id": aug["medicine"]["id"], "qty": 1})
s, j = call("post", "/api/orders", T, json={"delivery_type": "pickup", "payment_method": "cash"}); check("rx drug needs prescription", s == 400 and j.get("code") == "needs_prescription", j)
import io
s, j = call("post", "/api/uploads", T, data={"file": (io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * 100), "rx.png")}, content_type="multipart/form-data"); check("upload prescription", s == 201, j); f = j["file"]
s, j = call("post", "/api/uploads", T, data={"file": (io.BytesIO(b"MZ evil"), "x.exe")}, content_type="multipart/form-data"); check("reject exe upload", s == 400)
s, j = call("post", "/api/orders", T, json={"delivery_type": "pickup", "payment_method": "cash", "prescription_file": f}); check("order with rx + pickup", s == 201, j); c3 = j["code"]
s, j = call("get", f"/api/uploads/{f}", T); check("owner can read rx", s == 200)
s, j = call("get", f"/api/uploads/{f}", A); check("admin can read rx", s == 200)
_, me1 = call("get", "/api/pharmacy/me", P1)
c3_ph = call("get", f"/api/orders/{c3}", T)[1]["pharmacy"]["id"]
unrelated = P1 if me1["pharmacy"]["id"] != c3_ph else [login(f"pharmacy{i}@healup.com", "Pharma@123", "pharmacy")[1]["token"] for i in (2,)][0]
s, j = call("get", f"/api/uploads/{f}", unrelated); check("unrelated pharmacy can't read rx", s == 403)
s, j = call("get", f"/api/uploads/{f}?token={T}"); check("token via query for downloads", s == 200)

# ---- profile / addresses
s, j = call("get", "/api/me/profile", T); check("profile", s == 200 and len(j["addresses"]) == 2)
s, j = call("put", "/api/me/profile", T, json={"name": "أحمد محمد", "email": "ahmed@example.com", "phone": "01012345678", "birth_date": "1990-05-15"}); check("update profile", s == 200)
s, j = call("post", "/api/me/addresses", T, json={"label": "عند الأهل", "kind": "other", "city": "الجيزة", "area": "الدقي", "street": "شارع التحرير 5"}); check("add address", s == 201); aid = j["id"]
s, j = call("delete", f"/api/me/addresses/{aid}", T); check("delete address", s == 200)
s, j = call("post", "/api/auth/change-password", T, json={"current": "wrong", "new": "Another123"}); check("change pw wrong current", s == 400)

# ---- pharmacy pages data
s, j = call("get", "/api/pharmacy/dashboard", ph_user); check("pharmacy dashboard", s == 200 and "stats" in j)
s, j = call("get", "/api/pharmacy/orders?group=current", ph_user); check("current orders", s == 200)
s, j = call("get", "/api/pharmacy/orders?group=completed&period=month", ph_user); check("completed orders", s == 200 and j["items"] is not None)
s, j = call("get", "/api/pharmacy/orders?group=new&q=بانادول", ph_user); check("pharmacy search", s == 200)
s, j = call("get", "/api/pharmacy/analytics?range=30", ph_user); check("pharmacy analytics", s == 200 and len(j["daily"]) == 30, j)
s, j = call("post", "/api/pharmacy/inventory", ph_user, json={"name_ar": "دواء تجريبي جديد", "price": 50, "qty": 10}); check("add new medicine to inventory", s == 201, j); nm = j["medicine_id"]
s, j = call("put", f"/api/pharmacy/inventory/{nm}", ph_user, json={"price": 55, "qty": 7}); check("edit inventory", s == 200)
s, j = call("get", "/api/search?q=تجريبي جديد&city=القاهرة&area=المعادي"); check("new stock is searchable", j["results"] and j["results"][0]["available"])
s, j = call("delete", f"/api/pharmacy/inventory/{nm}", ph_user); check("delete inventory", s == 200)
s, j = call("put", "/api/pharmacy/me", ph_user, json={"name": "صيدلية العزبي - فرع المعادي", "pharmacist": "د. أحمد", "email": "pharmacy1@healup.com", "phone": "01100000001", "city": "القاهرة", "area": "المعادي", "address": "ش 9"}); check("update pharmacy profile", s == 200, j)

# ---- admin
s, j = call("get", "/api/admin/dashboard", A); check("admin dashboard", s == 200 and j["pending_pharmacies"] and len(j["trend"]) == 7, j.get("stats"))
pend = j["pending_pharmacies"][0]["id"]
s, j = call("post", f"/api/admin/pharmacies/{pend}/status", A, json={"status": "active"}); check("approve pharmacy", s == 200)
s, j = call("get", "/api/admin/pharmacies?status=active&q=العزبي", A); check("admin pharmacies filter", s == 200 and j["total"] >= 1)
s, j = call("get", f"/api/admin/pharmacies/{pend}", A); check("pharmacy detail", s == 200)
s, j = call("put", f"/api/admin/pharmacies/{pend}", A, json={"name": "صيدلية معدلة", "license": "LIC-NEW-1", "city": "الجيزة", "area": "الهرم", "phone": "01122223333"}); check("admin edit pharmacy", s == 200, j)
s, j = call("post", "/api/admin/pharmacies", A, json={"name": "صيدلية جديدة", "license": "LIC-NEW-2", "city": "القاهرة", "area": "شبرا", "phone": "01155550000", "email": "new@ph.com", "password": "Pass12345"}); check("admin create pharmacy", s == 201, j)
s, j = login("new@ph.com", "Pass12345", "pharmacy"); check("created pharmacy can login", s == 200)
s, j = call("get", "/api/admin/patients?q=ahmed@example.com", A); check("patients search", s == 200 and j["total"] == 1); uid = j["items"][0]["id"]
s, j = call("put", f"/api/admin/patients/{uid}", A, json={"name": "أحمد محمد", "email": "ahmed@example.com", "phone": "01012345678", "city": "القاهرة", "active": True}); check("patient edit", s == 200, j)
s, j = call("get", f"/api/admin/patients/{uid}", A); check("patient detail", s == 200)
s, j = call("get", "/api/admin/orders?status=delivered&period=30", A); check("admin orders", s == 200 and j["total"] > 0); oc = j["items"][0]["code"]
s, j = call("get", f"/api/admin/orders/{oc}", A); check("admin order detail", s == 200 and j["customer"])
s, j = call("get", "/api/admin/finance?period=month", A); check("finance", s == 200 and len(j["monthly"]) == 6 and j["transactions"], j.get("stats"))
s, j = call("get", "/api/admin/finance?city=الجيزة&period=year", A); check("finance filter city", s == 200)
r = c.get("/api/admin/finance/export", headers={"Authorization": f"Bearer {A}"}); check("csv export", r.status_code == 200 and b"TR-" in r.data)
s, j = call("put", "/api/admin/settings", A, json={"platform_fee_percent": 6}); check("settings update", s == 200)
s, j = call("get", "/api/admin/settings", A); check("settings read", j["platform_fee_percent"] == 6.0)
# deactivated patient can't login
call("put", f"/api/admin/patients/{uid}", A, json={"name": "أحمد محمد", "email": "ahmed@example.com", "phone": "01012345678", "active": False})
s, j = login("ahmed@example.com", "Test@1234", "customer"); check("deactivated user blocked", s == 403)
s, j = call("get", "/api/me/profile", T); check("deactivated user's token revoked", s == 401)

print("\nFAILED:", fails if fails else "none")
sys.exit(1 if fails else 0)
