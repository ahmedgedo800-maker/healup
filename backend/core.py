"""دوال مشتركة: الاتصال بقاعدة البيانات، التوثيق، حساب الأسعار، منطق الطلبات."""
import json
import math
import re
import unicodedata
from datetime import datetime, timezone, timedelta
from functools import wraps
from zoneinfo import ZoneInfo

from flask import g, jsonify, request, current_app
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

from . import database

CAIRO = ZoneInfo("Africa/Cairo")

STATUS_AR = {
    "pending": "بانتظار تأكيد الصيدلية",
    "confirmed": "تم تأكيد التوفر",
    "preparing": "جاري التجهيز",
    "ready": "جاهز للاستلام",
    "out_for_delivery": "خرج للتوصيل",
    "delivered": "تم التسليم",
    "cancelled": "ملغي",
    "unavailable": "غير متوفر",
}
PAYMENT_AR = {"card": "بطاقة ائتمان / خصم مباشر", "cash": "دفع نقدي عند الاستلام",
              "instapay": "إنستا باي (InstaPay)", "fawry": "فوري (Fawry)"}
ACTIVE_STATUSES = ("confirmed", "preparing", "ready", "out_for_delivery")
CANCELLABLE = ("pending", "confirmed", "preparing")


# ------------------------------------------------------------------ DB
def db():
    if "db" not in g:
        conn = database.connect()
        conn.create_function("norm", 1, norm_ar)
        g.db = conn
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def q_all(sql, args=()):
    return [dict(r) for r in db().execute(sql, args).fetchall()]


def q_one(sql, args=()):
    r = db().execute(sql, args).fetchone()
    return dict(r) if r else None


def q_val(sql, args=(), default=0):
    r = db().execute(sql, args).fetchone()
    return r[0] if r and r[0] is not None else default


def paginate(sql, args, page, per=10, order=""):
    page = max(1, int(page or 1))
    total = q_val(f"SELECT COUNT(*) FROM ({sql})", args)
    items = q_all(f"{sql} {order} LIMIT ? OFFSET ?", (*args, per, (page - 1) * per))
    return items, {"total": total, "page": page, "per_page": per, "pages": max(1, math.ceil(total / per))}


# ------------------------------------------------------------------ misc
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")


def norm_ar(s):
    """تطبيع النص العربي للبحث: حذف التشكيل وتوحيد الألف والياء والتاء المربوطة."""
    if s is None:
        return ""
    s = str(s).translate(AR_DIGITS).lower()
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    s = re.sub("[\u064b-\u065f\u0640]", "", s)
    s = re.sub("[أإآ]", "ا", s).replace("ة", "ه").replace("ى", "ي")
    return s


def clean_phone(p):
    p = (p or "").translate(AR_DIGITS)
    p = re.sub(r"[\s\-()]", "", p)
    if p.startswith("+20"):
        p = "0" + p[3:]
    elif p.startswith("0020"):
        p = "0" + p[4:]
    return p


def valid_phone(p):
    return bool(re.fullmatch(r"01[0125]\d{8}", p)) or bool(re.fullmatch(r"0\d{8,9}", p))


def valid_email(e):
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", e or ""))


def valid_password(p):
    return isinstance(p, str) and len(p) >= 8 and re.search(r"\d", p) and re.search(r"[A-Za-z\u0600-\u06FF]", p)


def now():
    return datetime.now(timezone.utc)


def iso(dt=None):
    return (dt or now()).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def cairo_date(s):
    return parse_iso(s).astimezone(CAIRO).date()


def err(msg, status=400, **extra):
    return jsonify({"error": msg, **extra}), status


def body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def haversine(lat1, lng1, lat2, lng2):
    if None in (lat1, lng1, lat2, lng2):
        return None
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)), 2)


def pct_change(cur, prev):
    if not prev:
        return 100.0 if cur else 0.0
    return round((cur - prev) / prev * 100, 1)


def setting(key, default=0.0):
    v = q_val("SELECT value FROM settings WHERE key=?", (key,), None)
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


# ------------------------------------------------------------------ auth
def _ser():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="healup-auth")


def make_token(user):
    return _ser().dumps({"uid": user["id"], "role": user["role"]})


def current_user():
    if hasattr(g, "_user"):
        return g._user
    user = None
    auth = request.headers.get("Authorization", "")
    token = auth[7:] if auth.startswith("Bearer ") else None
    if not token and request.path.startswith("/api/uploads/"):
        token = request.args.get("token")  # لفتح مرفق (روشتة) في تبويب جديد
    if token:
        try:
            data = _ser().loads(token, max_age=60 * 60 * 24 * 30)
            user = q_one("SELECT * FROM users WHERE id=? AND active=1", (data["uid"],))
            if user and user["role"] != data["role"]:
                user = None
        except (BadSignature, SignatureExpired, KeyError):
            user = None
    g._user = user
    return user


def auth_required(*roles):
    def deco(fn):
        @wraps(fn)
        def wrapper(*a, **kw):
            u = current_user()
            if not u:
                return err("يجب تسجيل الدخول أولاً", 401)
            if roles and u["role"] not in roles:
                return err("ليس لديك صلاحية للوصول لهذه الصفحة", 403)
            if u["role"] == "pharmacy":
                ph = q_one("SELECT * FROM pharmacies WHERE user_id=?", (u["id"],))
                if not ph or ph["status"] != "active":
                    return err("حساب الصيدلية غير مفعّل", 403)
                g.pharmacy = ph
            return fn(*a, **kw)
        return wrapper
    return deco


def public_user(u):
    return {"id": u["id"], "role": u["role"], "name": u["name"], "email": u["email"], "phone": u["phone"],
            "birth_date": u.get("birth_date"), "blood_type": u.get("blood_type"), "city": u.get("city"),
            "code": f"HEAL-{98000 + u['id']}"}


def notify(user_id, title, body_text="", link=""):
    db().execute("INSERT INTO notifications(user_id,title,body,link,created_at) VALUES(?,?,?,?,?)",
                 (user_id, title, body_text, link, iso()))


# ------------------------------------------------------------------ pricing
def compute_totals(subtotal, delivery_type="delivery", coupon=None):
    threshold = setting("free_delivery_threshold", 200)
    fee_cfg = setting("delivery_fee", 15)
    vat_pct = setting("vat_percent", 14)
    subtotal = round(float(subtotal), 2)
    discount = 0.0
    coupon_row = None
    if coupon and subtotal > 0:
        coupon_row = q_one("SELECT * FROM coupons WHERE code=? AND active=1", (coupon.upper(),))
        if coupon_row:
            discount = subtotal * coupon_row["value"] / 100 if coupon_row["kind"] == "percent" else coupon_row["value"]
            discount = round(min(discount, subtotal), 2)
    delivery_fee = 0.0 if (delivery_type == "pickup" or subtotal == 0 or subtotal >= threshold) else fee_cfg
    vat = round((subtotal - discount) * vat_pct / 100, 2)
    total = round(subtotal - discount + delivery_fee + vat, 2)
    return {"subtotal": subtotal, "discount": discount, "delivery_fee": delivery_fee, "vat": vat,
            "vat_percent": vat_pct, "total": total, "coupon": coupon_row["code"] if coupon_row else None}


# ------------------------------------------------------------------ orders
def order_code(oid):
    return f"HLP-{10000 + oid}"


def order_id_from_code(code):
    m = re.fullmatch(r"(?:HLP-|#)?(\d+)", (code or "").strip().upper().replace("#", ""))
    if not m:
        return None
    n = int(m.group(1))
    return n - 10000 if n >= 10000 else n


def add_event(oid, status, note=None):
    db().execute("INSERT INTO order_events(order_id,status,note,at) VALUES(?,?,?,?)", (oid, status, note, iso()))
    db().execute("UPDATE orders SET status=?, updated_at=? WHERE id=?", (status, iso(), oid))


def order_view(o, with_pharmacy=True, with_customer=False):
    items = q_all("SELECT medicine_id,name,qty,unit_price FROM order_items WHERE order_id=?", (o["id"],))
    events = q_all("SELECT status,note,at FROM order_events WHERE order_id=? ORDER BY id", (o["id"],))
    out = {
        "id": o["id"], "code": order_code(o["id"]), "status": o["status"], "status_label": STATUS_AR.get(o["status"], o["status"]),
        "delivery_type": o["delivery_type"], "city": o["city"], "area": o["area"], "address": o["address"],
        "lat": o["lat"], "lng": o["lng"],
        "recipient_name": o["recipient_name"], "recipient_phone": o["recipient_phone"],
        "payment_method": o["payment_method"], "payment_label": PAYMENT_AR.get(o["payment_method"], o["payment_method"]),
        "payment_status": o["payment_status"],
        "subtotal": o["subtotal"], "delivery_fee": o["delivery_fee"], "discount": o["discount"], "vat": o["vat"],
        "total": o["total"], "coupon": o["coupon"], "notes": o["notes"], "urgent": bool(o["urgent"]),
        "has_prescription": bool(o["prescription_file"]),
        "prescription_url": f"/api/uploads/{o['prescription_file']}" if o["prescription_file"] else None,
        "driver_name": o["driver_name"], "driver_phone": o["driver_phone"], "cancel_reason": o["cancel_reason"],
        "created_at": o["created_at"], "updated_at": o["updated_at"],
        "items": items, "items_text": "، ".join(f"{i['name']} ×{i['qty']}" for i in items),
        "events": events, "can_cancel": o["status"] in CANCELLABLE,
    }
    if with_pharmacy:
        out["pharmacy"] = q_one("SELECT id,name,phone,city,area,address,lat,lng FROM pharmacies WHERE id=?", (o["pharmacy_id"],))
    if with_customer:
        out["customer"] = q_one("SELECT id,name,phone,email FROM users WHERE id=?", (o["customer_id"],))
    return out


def release_stock(oid):
    """إرجاع الكميات المحجوزة للمخزون عند إلغاء طلب تم حجزه."""
    o = q_one("SELECT pharmacy_id FROM orders WHERE id=?", (oid,))
    for it in q_all("SELECT medicine_id,qty FROM order_items WHERE order_id=? AND stock_reserved=1", (oid,)):
        db().execute("UPDATE inventory SET qty=qty+? WHERE pharmacy_id=? AND medicine_id=?",
                     (it["qty"], o["pharmacy_id"], it["medicine_id"]))
    db().execute("UPDATE order_items SET stock_reserved=0 WHERE order_id=?", (oid,))


def reserve_stock(oid):
    """حجز الكميات من مخزون الصيدلية. يرجع (True, None) أو (False, رسالة)."""
    o = q_one("SELECT pharmacy_id FROM orders WHERE id=?", (oid,))
    items = q_all("SELECT id,medicine_id,name,qty FROM order_items WHERE order_id=?", (oid,))
    for it in items:
        have = q_val("SELECT qty FROM inventory WHERE pharmacy_id=? AND medicine_id=?", (o["pharmacy_id"], it["medicine_id"]), 0)
        if have < it["qty"]:
            return False, f"الكمية المتاحة من «{it['name']}» في مخزونك ({have}) أقل من المطلوب ({it['qty']}). حدّث المخزون أو اختر «غير متوفر»."
    for it in items:
        db().execute("UPDATE inventory SET qty=qty-? WHERE pharmacy_id=? AND medicine_id=?",
                     (it["qty"], o["pharmacy_id"], it["medicine_id"]))
        db().execute("UPDATE order_items SET stock_reserved=1 WHERE id=?", (it["id"],))
    return True, None


def reroute_order(oid):
    """عند قول الصيدلية «غير متوفر»: ابحث عن أقرب صيدلية أخرى تملك كل الأدوية. يرجع الصيدلية الجديدة أو None."""
    o = q_one("SELECT * FROM orders WHERE id=?", (oid,))
    tried = json.loads(o["tried_pharmacies"] or "[]")
    if o["pharmacy_id"] not in tried:
        tried.append(o["pharmacy_id"])
    items = q_all("SELECT medicine_id,name,qty FROM order_items WHERE order_id=?", (oid,))
    cands = []
    for p in q_all("SELECT * FROM pharmacies WHERE status='active'"):
        if p["id"] in tried:
            continue
        ok, prices = True, {}
        for it in items:
            row = q_one("SELECT price,qty FROM inventory WHERE pharmacy_id=? AND medicine_id=?", (p["id"], it["medicine_id"]))
            if not row or row["qty"] < it["qty"]:
                ok = False
                break
            prices[it["medicine_id"]] = row["price"]
        if ok:
            d = haversine(o["lat"], o["lng"], p["lat"], p["lng"])
            cands.append((d if d is not None else 9999, p, prices))
    db().execute("UPDATE orders SET tried_pharmacies=? WHERE id=?", (json.dumps(tried), oid))
    if not cands:
        return None
    cands.sort(key=lambda c: c[0])
    _, p, prices = cands[0]
    sub = 0
    for it in items:
        price = prices[it["medicine_id"]]
        db().execute("UPDATE order_items SET unit_price=? WHERE order_id=? AND medicine_id=?", (price, oid, it["medicine_id"]))
        sub += price * it["qty"]
    t = compute_totals(sub, o["delivery_type"], o["coupon"])
    db().execute("UPDATE orders SET pharmacy_id=?, subtotal=?, discount=?, delivery_fee=?, vat=?, total=?, updated_at=? WHERE id=?",
                 (p["id"], t["subtotal"], t["discount"], t["delivery_fee"], t["vat"], t["total"], iso(), oid))
    return p
