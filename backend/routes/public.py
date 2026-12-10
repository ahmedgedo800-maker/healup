"""مسارات عامة: التوثيق، البحث عن الأدوية، المواقع، رفع الملفات."""
import os
import random
import secrets
import time
from datetime import timedelta

from flask import Blueprint, current_app, request, send_from_directory
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from werkzeug.security import generate_password_hash, check_password_hash

from .. import database
from ..core import (db, q_all, q_one, q_val, err, body, auth_required, current_user, make_token, public_user,
                  clean_phone, valid_phone, valid_email, valid_password, norm_ar, haversine, iso, now, parse_iso,
                  notify, order_id_from_code)

bp = Blueprint("public", __name__, url_prefix="/api")

ROLE_HOME = {"customer": "/home", "pharmacy": "/pharmacy", "admin": "/admin"}
ROLE_AR = {"customer": "عميل", "pharmacy": "صيدلية", "admin": "مدير"}
_FAILS = {}  # identifier -> (count, first_ts)


def _locked(key):
    c = _FAILS.get(key)
    if c and c[0] >= 6 and time.time() - c[1] < 300:
        return True
    if c and time.time() - c[1] >= 300:
        _FAILS.pop(key, None)
    return False


def _fail(key):
    c = _FAILS.get(key)
    _FAILS[key] = (c[0] + 1, c[1]) if c else (1, time.time())


# ------------------------------------------------------------------ locations
@bp.get("/locations")
def locations():
    out = {}
    for city, areas in database.AREAS.items():
        out[city] = [{"name": a, "lat": la, "lng": ln} for a, la, ln in areas]
    return {"cities": [{"name": c, "lat": sum(x["lat"] for x in v) / len(v), "lng": sum(x["lng"] for x in v) / len(v),
                        "areas": v} for c, v in out.items()]}


def area_coords(city, area):
    for a, la, ln in database.AREAS.get(city, []):
        if a == area:
            return la, ln
    areas = database.AREAS.get(city)
    if areas:
        return sum(a[1] for a in areas) / len(areas), sum(a[2] for a in areas) / len(areas)
    return None, None


# ------------------------------------------------------------------ auth
@bp.post("/auth/register")
def register():
    d = body()
    role = d.get("role", "customer")
    if role not in ("customer", "pharmacy"):
        return err("نوع الحساب غير صحيح")
    name = (d.get("name") or "").strip()
    email = (d.get("email") or "").strip().lower()
    phone = clean_phone(d.get("phone"))
    pw = d.get("password") or ""
    if len(name) < 3:
        return err("الاسم مطلوب (3 أحرف على الأقل)")
    if not valid_email(email):
        return err("البريد الإلكتروني غير صحيح")
    if not valid_phone(phone):
        return err("رقم الهاتف غير صحيح (مثال: 01012345678)")
    if not valid_password(pw):
        return err("كلمة المرور يجب ألا تقل عن 8 أحرف وتحتوي على حروف وأرقام")
    if d.get("confirm_password") is not None and d.get("confirm_password") != pw:
        return err("كلمتا المرور غير متطابقتين")
    if q_one("SELECT id FROM users WHERE email=?", (email,)):
        return err("هذا البريد الإلكتروني مسجل بالفعل", 409)
    if q_one("SELECT id FROM users WHERE phone=? AND role=?", (phone, role)):
        return err("رقم الهاتف مسجل بالفعل", 409)

    if role == "pharmacy":
        pname = (d.get("pharmacy_name") or "").strip()
        license_no = (d.get("license") or "").strip()
        city, area = d.get("city"), d.get("area")
        if len(pname) < 3:
            return err("اسم الصيدلية مطلوب")
        if len(license_no) < 4:
            return err("رقم الترخيص التجاري مطلوب")
        if not city or city not in database.AREAS:
            return err("اختر المحافظة")
        if not area:
            return err("اختر الحي / المنطقة")
        if q_one("SELECT id FROM pharmacies WHERE license=?", (license_no,)):
            return err("رقم الترخيص مسجل بالفعل", 409)
        lat, lng = d.get("lat"), d.get("lng")
        if lat is None or lng is None:
            lat, lng = area_coords(city, area)

    cur = db().execute(
        "INSERT INTO users(role,name,email,phone,password_hash,city,created_at) VALUES(?,?,?,?,?,?,?)",
        (role, name, email, phone, generate_password_hash(pw), d.get("city"), iso()))
    uid = cur.lastrowid
    if role == "pharmacy":
        db().execute(
            """INSERT INTO pharmacies(user_id,name,pharmacist,license,phone,city,area,address,lat,lng,status,created_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,'pending',?)""",
            (uid, pname, name, license_no, phone, city, area, d.get("address") or area, lat, lng, iso()))
        for adm in q_all("SELECT id FROM users WHERE role='admin'"):
            notify(adm["id"], "طلب انضمام صيدلية جديدة", pname, "/admin")
        db().commit()
        return {"ok": True, "pending": True,
                "message": "تم استلام طلبك بنجاح. سيتم مراجعة بيانات الصيدلية وتفعيل الحساب من الإدارة."}, 201
    db().commit()
    user = q_one("SELECT * FROM users WHERE id=?", (uid,))
    return {"ok": True, "token": make_token(user), "user": public_user(user), "redirect": "/home"}, 201


@bp.post("/auth/login")
def login():
    d = body()
    ident = (d.get("identifier") or "").strip()
    pw = d.get("password") or ""
    role = d.get("role") or "customer"
    if not ident or not pw:
        return err("أدخل بيانات الدخول وكلمة المرور")
    key = f"{role}:{ident.lower()}"
    if _locked(key):
        return err("محاولات كثيرة خاطئة. حاول مرة أخرى بعد 5 دقائق", 429)
    phone = clean_phone(ident)
    user = q_one("SELECT * FROM users WHERE lower(email)=? OR (phone=? AND role=?)", (ident.lower(), phone, role))
    if not user and role == "pharmacy":
        user = q_one("SELECT u.* FROM users u JOIN pharmacies p ON p.user_id=u.id WHERE p.license=?", (ident,))
    if not user and role == "admin":
        user = q_one("SELECT * FROM users WHERE role='admin' AND lower(name)=?", (ident.lower(),))
    if not user or not check_password_hash(user["password_hash"], pw):
        _fail(key)
        return err("بيانات الدخول غير صحيحة", 401)
    if user["role"] != role:
        return err(f"هذا الحساب مسجل كـ «{ROLE_AR[user['role']]}». استخدم صفحة الدخول المخصصة له.", 403,
                   redirect={"customer": "/login", "pharmacy": "/pharmacy/login", "admin": "/admin/login"}[user["role"]])
    if not user["active"]:
        return err("تم تعطيل هذا الحساب. تواصل مع الدعم.", 403)
    if role == "pharmacy":
        ph = q_one("SELECT status FROM pharmacies WHERE user_id=?", (user["id"],))
        if ph["status"] == "pending":
            return err("حساب الصيدلية قيد المراجعة من الإدارة. سنخطرك فور التفعيل.", 403)
        if ph["status"] in ("rejected", "inactive"):
            return err("حساب الصيدلية غير مفعّل. تواصل مع الدعم.", 403)
    _FAILS.pop(key, None)
    return {"ok": True, "token": make_token(user), "user": public_user(user), "redirect": ROLE_HOME[role]}


@bp.get("/auth/me")
@auth_required()
def me():
    u = current_user()
    out = {"user": public_user(u)}
    if u["role"] == "pharmacy":
        out["pharmacy"] = q_one("SELECT id,name,status FROM pharmacies WHERE user_id=?", (u["id"],))
    return out


def _reset_ser():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="healup-reset")


@bp.post("/auth/forgot")
def forgot():
    ident = (body().get("identifier") or "").strip()
    if not ident:
        return err("أدخل البريد الإلكتروني أو رقم الهاتف")
    user = q_one("SELECT * FROM users WHERE lower(email)=? OR phone=?", (ident.lower(), clean_phone(ident)))
    resp = {"ok": True, "message": "إذا كان الحساب مسجلاً فقد أرسلنا كود التحقق."}
    if user:
        code = f"{random.randint(0, 9999):04d}"
        db().execute("UPDATE otps SET used=1 WHERE user_id=?", (user["id"],))
        db().execute("INSERT INTO otps(user_id,code,expires_at) VALUES(?,?,?)",
                     (user["id"], code, iso(now() + timedelta(minutes=10))))
        db().commit()
        # لا يوجد مزود SMS/بريد مربوط: الكود يُطبع في سجل السيرفر، ويُرجَع للواجهة في وضع التطوير فقط.
        print(f"[Healup OTP] {user['email']} -> {code}", flush=True)
        if current_app.config.get("DEV_OTP"):
            resp["dev_code"] = code
    return resp


@bp.post("/auth/verify-otp")
def verify_otp():
    d = body()
    ident, code = (d.get("identifier") or "").strip(), str(d.get("code") or "").strip()
    user = q_one("SELECT * FROM users WHERE lower(email)=? OR phone=?", (ident.lower(), clean_phone(ident)))
    if not user or not code:
        return err("الكود غير صحيح", 400)
    otp = q_one("SELECT * FROM otps WHERE user_id=? AND used=0 ORDER BY id DESC LIMIT 1", (user["id"],))
    if not otp or otp["attempts"] >= 5 or parse_iso(otp["expires_at"]) < now():
        return err("انتهت صلاحية الكود. اطلب كوداً جديداً.", 400)
    if otp["code"] != code:
        db().execute("UPDATE otps SET attempts=attempts+1 WHERE id=?", (otp["id"],))
        db().commit()
        return err("الكود غير صحيح", 400)
    db().execute("UPDATE otps SET used=1 WHERE id=?", (otp["id"],))
    db().commit()
    return {"ok": True, "reset_token": _reset_ser().dumps({"uid": user["id"]}), "role": user["role"]}


@bp.post("/auth/reset")
def reset():
    d = body()
    try:
        data = _reset_ser().loads(d.get("reset_token") or "", max_age=900)
    except (BadSignature, SignatureExpired):
        return err("انتهت صلاحية الجلسة. أعد طلب كود التحقق.", 400)
    pw = d.get("password") or ""
    if not valid_password(pw):
        return err("كلمة المرور يجب ألا تقل عن 8 أحرف وتحتوي على حروف وأرقام")
    if d.get("confirm_password") is not None and d["confirm_password"] != pw:
        return err("كلمتا المرور غير متطابقتين")
    db().execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(pw), data["uid"]))
    role = q_val("SELECT role FROM users WHERE id=?", (data["uid"],), "customer")
    db().commit()
    return {"ok": True, "login": {"customer": "/login", "pharmacy": "/pharmacy/login", "admin": "/admin/login"}[role]}


@bp.post("/auth/change-password")
@auth_required()
def change_password():
    u, d = current_user(), body()
    if not check_password_hash(u["password_hash"], d.get("current") or ""):
        return err("كلمة المرور الحالية غير صحيحة")
    if not valid_password(d.get("new")):
        return err("كلمة المرور الجديدة يجب ألا تقل عن 8 أحرف وتحتوي على حروف وأرقام")
    db().execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(d["new"]), u["id"]))
    db().commit()
    return {"ok": True}


# ------------------------------------------------------------------ search
NEAR_KM, MID_KM = 5, 15


def resolve_origin(args):
    lat, lng = args.get("lat"), args.get("lng")
    try:
        if lat not in (None, "") and lng not in (None, ""):
            return float(lat), float(lng)
    except ValueError:
        pass
    city, area = args.get("city"), args.get("area")
    if city and city in database.AREAS:
        return area_coords(city, area)
    return None, None


@bp.get("/search")
def search():
    q = norm_ar(request.args.get("q", "").strip())
    if len(q) < 2:
        return err("اكتب حرفين على الأقل من اسم الدواء")
    lat, lng = resolve_origin(request.args)
    meds = q_all("SELECT * FROM medicines WHERE norm(name_ar) LIKE ? OR norm(name_en) LIKE ? ORDER BY name_ar LIMIT 12",
                 (f"%{q}%", f"%{q}%"))
    results = []
    for m in meds:
        rows = q_all(
            """SELECT p.id pharmacy_id,p.name,p.city,p.area,p.address,p.phone,p.lat,p.lng,i.price,i.qty
               FROM inventory i JOIN pharmacies p ON p.id=i.pharmacy_id
               WHERE i.medicine_id=? AND i.qty>0 AND p.status='active'""", (m["id"],))
        for r in rows:
            r["distance_km"] = haversine(lat, lng, r["lat"], r["lng"])
            d = r["distance_km"]
            r["tier"] = "unknown" if d is None else "near" if d <= NEAR_KM else "mid" if d <= MID_KM else "far"
            r["low_stock"] = r["qty"] <= 5
            r.pop("lat"), r.pop("lng")
        rows.sort(key=lambda r: (r["distance_km"] is None, r["distance_km"] or 0, r["price"]))
        nearest = rows[0] if rows else None
        note = None
        if rows and lat is not None:
            if nearest["tier"] == "near":
                note = "متوفر في صيدليات قريبة منك"
            elif nearest["tier"] == "mid":
                note = f"لا توجد صيدلية ضمن {NEAR_KM} كم — أقرب صيدلية على بعد {nearest['distance_km']} كم"
            else:
                note = f"غير متوفر في محيطك — وسّعنا البحث، أقرب صيدلية على بعد {nearest['distance_km']} كم"
        results.append({"medicine": {k: m[k] for k in ("id", "name_ar", "name_en", "form", "category", "price", "icon", "needs_prescription")},
                        "available": bool(rows), "note": note, "pharmacies": rows[:15]})
    return {"query": request.args.get("q"), "origin": {"lat": lat, "lng": lng}, "results": results,
            "has_origin": lat is not None}


@bp.get("/medicines/suggest")
def suggest():
    q = norm_ar(request.args.get("q", "").strip())
    if len(q) < 2:
        return {"items": []}
    return {"items": q_all("SELECT id,name_ar,name_en FROM medicines WHERE norm(name_ar) LIKE ? OR norm(name_en) LIKE ? LIMIT 8",
                           (f"%{q}%", f"%{q}%"))}


@bp.post("/newsletter")
def newsletter():
    email = (body().get("email") or "").strip().lower()
    if not valid_email(email):
        return err("البريد الإلكتروني غير صحيح")
    db().execute("INSERT OR IGNORE INTO newsletter(email,created_at) VALUES(?,?)", (email, iso()))
    db().commit()
    return {"ok": True, "message": "تم الاشتراك في النشرة البريدية. شكراً لك!"}


@bp.get("/public/stats")
def public_stats():
    return {"pharmacies": q_val("SELECT COUNT(*) FROM pharmacies WHERE status='active'"),
            "customers": q_val("SELECT COUNT(*) FROM users WHERE role='customer'"),
            "orders": q_val("SELECT COUNT(*) FROM orders WHERE status='delivered'"),
            "cities": len(database.AREAS)}


# ------------------------------------------------------------------ uploads
ALLOWED_EXT = {"png", "jpg", "jpeg", "webp", "pdf"}


def upload_dir():
    d = os.path.join(os.path.dirname(database.DB_PATH), "uploads")
    os.makedirs(d, exist_ok=True)
    return d


@bp.post("/uploads")
@auth_required("customer")
def upload():
    f = request.files.get("file")
    if not f or not f.filename:
        return err("اختر ملفاً للرفع")
    ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
    if ext not in ALLOWED_EXT:
        return err("الملفات المسموحة: صور (png, jpg, webp) أو PDF")
    data = f.read()
    if len(data) > 5 * 1024 * 1024:
        return err("حجم الملف يجب ألا يتجاوز 5 ميجابايت")
    magic_ok = data[:4] in (b"\x89PNG", b"%PDF") or data[:3] == b"\xff\xd8\xff" or data[:4] == b"RIFF"
    if not magic_ok:
        return err("الملف غير صالح")
    name = f"u{current_user()['id']}_{secrets.token_hex(8)}.{ext}"
    with open(os.path.join(upload_dir(), name), "wb") as out:
        out.write(data)
    return {"ok": True, "file": name}, 201


@bp.get("/uploads/<name>")
@auth_required()
def get_upload(name):
    if "/" in name or ".." in name:
        return err("غير موجود", 404)
    u = current_user()
    allowed = False
    if u["role"] == "admin" or name.startswith(f"u{u['id']}_"):
        allowed = True
    elif u["role"] == "pharmacy":
        from flask import g
        allowed = bool(q_one("SELECT id FROM orders WHERE prescription_file=? AND pharmacy_id=?", (name, g.pharmacy["id"])))
    if not allowed:
        return err("غير مسموح", 403)
    return send_from_directory(upload_dir(), name)


# ------------------------------------------------------------------ notifications
@bp.get("/notifications")
@auth_required()
def notifications():
    u = current_user()
    items = q_all("SELECT id,title,body,link,is_read,created_at FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 20", (u["id"],))
    unread = q_val("SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0", (u["id"],))
    return {"items": items, "unread": unread}


@bp.post("/notifications/read")
@auth_required()
def notifications_read():
    db().execute("UPDATE notifications SET is_read=1 WHERE user_id=?", (current_user()["id"],))
    db().commit()
    return {"ok": True}
