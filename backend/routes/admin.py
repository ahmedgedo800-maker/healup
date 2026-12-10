"""مسارات الإدارة."""
import csv
import io
from collections import defaultdict
from datetime import timedelta, timezone

from flask import Blueprint, Response, request
from werkzeug.security import generate_password_hash

from .. import database
from ..core import (db, q_all, q_one, q_val, err, body, auth_required, current_user, clean_phone, valid_phone, valid_email,
                  valid_password, order_view, order_id_from_code, add_event, release_stock, notify, iso, now, cairo_date,
                  parse_iso, pct_change, order_code, STATUS_AR, PAYMENT_AR, norm_ar, paginate, setting, CAIRO)
from .public import area_coords

bp = Blueprint("admin", __name__, url_prefix="/api/admin")
ADMIN = auth_required("admin")

STATUS_GROUPS = {
    "pending": ("pending",),
    "preparing": ("confirmed", "preparing"),
    "delivery": ("out_for_delivery", "ready"),
    "delivered": ("delivered",),
    "cancelled": ("cancelled", "unavailable"),
}


def _cutoff(days):
    start = now().astimezone(CAIRO).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days)
    return start.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ------------------------------------------------------------------ dashboard
@bp.get("/dashboard")
@ADMIN
def dashboard():
    today = now().astimezone(CAIRO).date()
    days = 30 if request.args.get("range") == "30" else 7
    orders = q_all("SELECT id,status,total,created_at,updated_at FROM orders")
    day_counts = defaultdict(int)
    for o in orders:
        day_counts[cairo_date(o["created_at"])] += 1
    names = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
    trend = []
    for i in range(days - 1, -1, -1):
        dt = today - timedelta(days=i)
        trend.append({"date": dt.isoformat(), "label": names[dt.weekday()] if days == 7 else f"{dt.day}/{dt.month}",
                      "orders": day_counts.get(dt, 0)})
    rev = lambda a, b: sum(o["total"] for o in orders if o["status"] == "delivered" and a <= (today - cairo_date(o["updated_at"])).days < b)
    reg = lambda role, a, b: sum(1 for u in q_all("SELECT created_at FROM users WHERE role=?", (role,)) if a <= (today - cairo_date(u["created_at"])).days < b)
    preg = sum(1 for p in q_all("SELECT created_at FROM pharmacies WHERE status='active'") if (today - cairo_date(p["created_at"])).days < 30)
    ppre = sum(1 for p in q_all("SELECT created_at FROM pharmacies WHERE status='active'") if 30 <= (today - cairo_date(p["created_at"])).days < 60)
    today_n = day_counts.get(today, 0)
    latest = q_all("SELECT * FROM orders WHERE status NOT IN ('cancelled','unavailable') ORDER BY id DESC LIMIT 5")
    pend = q_all("SELECT id,name,city,area,license,created_at FROM pharmacies WHERE status='pending' ORDER BY id DESC LIMIT 10")
    return {
        "stats": {
            "patients": q_val("SELECT COUNT(*) FROM users WHERE role='customer'"),
            "patients_change": pct_change(reg("customer", 0, 30), reg("customer", 30, 60)),
            "pharmacies": q_val("SELECT COUNT(*) FROM pharmacies WHERE status='active'"),
            "pharmacies_change": pct_change(preg, ppre),
            "orders_today": today_n, "orders_change": pct_change(today_n, day_counts.get(today - timedelta(days=1), 0)),
            "revenue": round(rev(0, 10 ** 6), 2), "revenue_change": pct_change(rev(0, 30), rev(30, 60)),
        },
        "trend": trend, "days": days,
        "latest_orders": [{"code": order_code(o["id"]), "status": o["status"], "status_label": STATUS_AR[o["status"]],
                           "created_at": o["created_at"], "total": o["total"]} for o in latest],
        "pending_pharmacies": pend,
    }


# ------------------------------------------------------------------ pharmacies
def _pharm_row(p):
    p["status_label"] = {"active": "نشط", "inactive": "غير نشط", "pending": "قيد المراجعة", "rejected": "مرفوضة"}[p["status"]]
    return p


@bp.get("/pharmacies")
@ADMIN
def pharmacies():
    sql = "SELECT p.*, u.email FROM pharmacies p JOIN users u ON u.id=p.user_id WHERE 1=1"
    args = []
    q = (request.args.get("q") or "").strip()
    if q:
        n = f"%{norm_ar(q)}%"
        sql += " AND (norm(p.name) LIKE ? OR norm(p.license) LIKE ? OR norm(p.area) LIKE ? OR norm(p.city) LIKE ?)"
        args += [n, n, n, n]
    if request.args.get("city"):
        sql += " AND p.city=?"
        args.append(request.args["city"])
    if request.args.get("status") in ("active", "inactive", "pending", "rejected"):
        sql += " AND p.status=?"
        args.append(request.args["status"])
    items, meta = paginate(sql, args, request.args.get("page", 1), 10, "ORDER BY p.id DESC")
    return {"items": [_pharm_row(p) for p in items], **meta,
            "stats": {"total": q_val("SELECT COUNT(*) FROM pharmacies"),
                      "active": q_val("SELECT COUNT(*) FROM pharmacies WHERE status='active'"),
                      "pending": q_val("SELECT COUNT(*) FROM pharmacies WHERE status='pending'")}}


@bp.get("/pharmacies/<int:pid>")
@ADMIN
def pharmacy_detail(pid):
    p = q_one("SELECT p.*, u.email FROM pharmacies p JOIN users u ON u.id=p.user_id WHERE p.id=?", (pid,))
    if not p:
        return err("الصيدلية غير موجودة", 404)
    p["orders"] = q_val("SELECT COUNT(*) FROM orders WHERE pharmacy_id=?", (pid,))
    p["revenue"] = round(q_val("SELECT SUM(total) FROM orders WHERE pharmacy_id=? AND status='delivered'", (pid,), 0), 2)
    p["inventory"] = q_val("SELECT COUNT(*) FROM inventory WHERE pharmacy_id=?", (pid,))
    return _pharm_row(p)


def _validate_pharmacy(d, creating):
    name = (d.get("name") or "").strip()
    if len(name) < 3:
        return "اسم الصيدلية مطلوب"
    if not (d.get("license") or "").strip():
        return "رقم الترخيص مطلوب"
    if d.get("city") not in database.AREAS or not (d.get("area") or "").strip():
        return "اختر المحافظة والحي"
    if not valid_phone(clean_phone(d.get("phone"))):
        return "رقم الهاتف غير صحيح"
    return None


@bp.post("/pharmacies")
@ADMIN
def pharmacy_create():
    d = body()
    e = _validate_pharmacy(d, True)
    if e:
        return err(e)
    email = (d.get("email") or "").strip().lower()
    if not valid_email(email):
        return err("البريد الإلكتروني غير صحيح")
    if not valid_password(d.get("password")):
        return err("كلمة المرور المؤقتة يجب ألا تقل عن 8 أحرف وتحتوي على حروف وأرقام")
    if q_one("SELECT id FROM users WHERE email=?", (email,)):
        return err("البريد الإلكتروني مسجل بالفعل", 409)
    if q_one("SELECT id FROM pharmacies WHERE license=?", (d["license"].strip(),)):
        return err("رقم الترخيص مسجل بالفعل", 409)
    phone = clean_phone(d["phone"])
    uid = db().execute("INSERT INTO users(role,name,email,phone,password_hash,city,created_at) VALUES('pharmacy',?,?,?,?,?,?)",
                       ((d.get("pharmacist") or d["name"]).strip(), email, phone, generate_password_hash(d["password"]), d["city"], iso())).lastrowid
    lat, lng = area_coords(d["city"], d["area"])
    db().execute("""INSERT INTO pharmacies(user_id,name,pharmacist,license,phone,city,area,address,lat,lng,status,created_at)
                    VALUES(?,?,?,?,?,?,?,?,?,?,'active',?)""",
                 (uid, d["name"].strip(), (d.get("pharmacist") or "").strip(), d["license"].strip(), phone, d["city"], d["area"],
                  (d.get("address") or d["area"]).strip(), lat, lng, iso()))
    db().commit()
    return {"ok": True}, 201


@bp.put("/pharmacies/<int:pid>")
@ADMIN
def pharmacy_update(pid):
    d = body()
    if not q_one("SELECT id FROM pharmacies WHERE id=?", (pid,)):
        return err("الصيدلية غير موجودة", 404)
    e = _validate_pharmacy(d, False)
    if e:
        return err(e)
    if q_one("SELECT id FROM pharmacies WHERE license=? AND id<>?", (d["license"].strip(), pid)):
        return err("رقم الترخيص مستخدم لصيدلية أخرى", 409)
    lat, lng = area_coords(d["city"], d["area"])
    old = q_one("SELECT city,area,lat,lng FROM pharmacies WHERE id=?", (pid,))
    if (old["city"], old["area"]) == (d["city"], d["area"]):
        lat, lng = old["lat"], old["lng"]
    db().execute("UPDATE pharmacies SET name=?,pharmacist=?,license=?,phone=?,city=?,area=?,address=?,lat=?,lng=? WHERE id=?",
                 (d["name"].strip(), (d.get("pharmacist") or "").strip(), d["license"].strip(), clean_phone(d["phone"]),
                  d["city"], d["area"], (d.get("address") or "").strip(), lat, lng, pid))
    db().commit()
    return {"ok": True}


@bp.post("/pharmacies/<int:pid>/status")
@ADMIN
def pharmacy_status(pid):
    st = body().get("status")
    p = q_one("SELECT * FROM pharmacies WHERE id=?", (pid,))
    if not p:
        return err("الصيدلية غير موجودة", 404)
    if st not in ("active", "inactive", "rejected"):
        return err("حالة غير صحيحة")
    db().execute("UPDATE pharmacies SET status=? WHERE id=?", (st, pid))
    msg = {"active": "تم تفعيل حساب صيدليتك. يمكنك تسجيل الدخول الآن.", "rejected": "نأسف، تم رفض طلب انضمام الصيدلية.",
           "inactive": "تم تعطيل حساب الصيدلية مؤقتاً."}[st]
    notify(p["user_id"], "تحديث حالة الحساب", msg, "/pharmacy")
    db().commit()
    return {"ok": True}


# ------------------------------------------------------------------ patients
@bp.get("/patients")
@ADMIN
def patients():
    sql = "SELECT u.id,u.name,u.email,u.phone,u.city,u.active,u.created_at,(SELECT COUNT(*) FROM orders o WHERE o.customer_id=u.id) orders FROM users u WHERE u.role='customer'"
    args = []
    q = (request.args.get("q") or "").strip()
    if q:
        n = f"%{norm_ar(q)}%"
        sql += " AND (norm(u.name) LIKE ? OR norm(u.email) LIKE ? OR u.phone LIKE ? OR ('PA-'||(u.id+1000)) LIKE ?)"
        args += [n, n, f"%{clean_phone(q)}%", f"%{q.upper().replace('#', '')}%"]
    if request.args.get("status") in ("active", "inactive"):
        sql += " AND u.active=?"
        args.append(1 if request.args["status"] == "active" else 0)
    items, meta = paginate(sql, args, request.args.get("page", 1), 8, "ORDER BY u.id DESC")
    for i in items:
        i["code"] = f"PA-{1000 + i['id']}"
    today = now().astimezone(CAIRO).date()
    newc = sum(1 for u in q_all("SELECT created_at FROM users WHERE role='customer'") if (today - cairo_date(u["created_at"])).days < 30)
    total = q_val("SELECT COUNT(*) FROM users WHERE role='customer'")
    active = q_val("SELECT COUNT(*) FROM users WHERE role='customer' AND active=1")
    orders30 = q_val("SELECT COUNT(*) FROM orders WHERE created_at>=?", (_cutoff(29),))
    return {"items": items, **meta,
            "stats": {"total": total, "active": active, "active_pct": round(100 * active / total, 1) if total else 0,
                      "new_30d": newc, "orders_per_day": round(orders30 / 30, 1)}}


@bp.get("/patients/<int:uid>")
@ADMIN
def patient_detail(uid):
    u = q_one("SELECT id,name,email,phone,city,active,created_at,birth_date,blood_type FROM users WHERE id=? AND role='customer'", (uid,))
    if not u:
        return err("المريض غير موجود", 404)
    u["code"] = f"PA-{1000 + u['id']}"
    u["orders"] = q_val("SELECT COUNT(*) FROM orders WHERE customer_id=?", (uid,))
    u["spent"] = round(q_val("SELECT SUM(total) FROM orders WHERE customer_id=? AND status='delivered'", (uid,), 0), 2)
    u["addresses"] = q_all("SELECT label,city,area,street FROM addresses WHERE user_id=?", (uid,))
    return u


@bp.put("/patients/<int:uid>")
@ADMIN
def patient_update(uid):
    d = body()
    u = q_one("SELECT * FROM users WHERE id=? AND role='customer'", (uid,))
    if not u:
        return err("المريض غير موجود", 404)
    name, email, phone = (d.get("name") or "").strip(), (d.get("email") or "").strip().lower(), clean_phone(d.get("phone"))
    if len(name) < 3:
        return err("الاسم مطلوب")
    if not valid_email(email):
        return err("البريد الإلكتروني غير صحيح")
    if not valid_phone(phone):
        return err("رقم الهاتف غير صحيح")
    if q_one("SELECT id FROM users WHERE email=? AND id<>?", (email, uid)):
        return err("البريد الإلكتروني مستخدم بحساب آخر", 409)
    db().execute("UPDATE users SET name=?,email=?,phone=?,city=?,active=? WHERE id=?",
                 (name, email, phone, d.get("city") or u["city"], 1 if d.get("active", True) else 0, uid))
    db().commit()
    return {"ok": True}


# ------------------------------------------------------------------ orders
@bp.get("/orders")
@ADMIN
def orders():
    sql = ("SELECT o.*, c.name customer_name, p.name pharmacy_name FROM orders o "
           "JOIN users c ON c.id=o.customer_id JOIN pharmacies p ON p.id=o.pharmacy_id WHERE 1=1")
    args = []
    q = (request.args.get("q") or "").strip()
    if q:
        n = f"%{norm_ar(q)}%"
        sql += " AND (norm(c.name) LIKE ? OR norm(p.name) LIKE ? OR upper('HLP-'||(o.id+10000)) LIKE ?)"
        args += [n, n, f"%{q.upper().replace('#', '')}%"]
    grp = request.args.get("status")
    if grp in STATUS_GROUPS:
        sql += " AND o.status IN (" + ",".join("?" * len(STATUS_GROUPS[grp])) + ")"
        args += list(STATUS_GROUPS[grp])
    period = request.args.get("period")
    if period in ("today", "7", "30"):
        sql += " AND o.created_at>=?"
        args.append(_cutoff({"today": 0, "7": 6, "30": 29}[period]))
    items, meta = paginate(sql, args, request.args.get("page", 1), 8, "ORDER BY o.id DESC")
    out = [{"code": order_code(o["id"]), "customer": o["customer_name"], "pharmacy": o["pharmacy_name"], "created_at": o["created_at"],
            "city": o["city"], "total": o["total"], "status": o["status"], "status_label": STATUS_AR[o["status"]]} for o in items]
    c = lambda *s: q_val("SELECT COUNT(*) FROM orders WHERE status IN (" + ",".join("?" * len(s)) + ")", s)
    return {"items": out, **meta,
            "stats": {"total": q_val("SELECT COUNT(*) FROM orders"),
                      "active": c("pending", "confirmed", "preparing", "ready", "out_for_delivery"),
                      "completed": c("delivered"), "cancelled": c("cancelled", "unavailable"),
                      "total_change": pct_change(q_val("SELECT COUNT(*) FROM orders WHERE created_at>=?", (_cutoff(29),)),
                                                 q_val("SELECT COUNT(*) FROM orders WHERE created_at>=? AND created_at<?", (_cutoff(59), _cutoff(29))))}}


@bp.get("/orders/<code>")
@ADMIN
def order_detail(code):
    oid = order_id_from_code(code)
    o = q_one("SELECT * FROM orders WHERE id=?", (oid,)) if oid else None
    return order_view(o, with_customer=True) if o else err("الطلب غير موجود", 404)


@bp.post("/orders/<code>/status")
@ADMIN
def order_status(code):
    oid = order_id_from_code(code)
    o = q_one("SELECT * FROM orders WHERE id=?", (oid,)) if oid else None
    if not o:
        return err("الطلب غير موجود", 404)
    st = body().get("status")
    if st not in ("cancelled", "delivered"):
        return err("يمكن للإدارة إلغاء الطلب أو تأكيد تسليمه فقط")
    if o["status"] in ("delivered", "cancelled", "unavailable"):
        return err("الطلب منتهٍ بالفعل ولا يمكن تغيير حالته")
    if st == "cancelled":
        release_stock(oid)
        db().execute("UPDATE orders SET cancel_reason='ألغته الإدارة', payment_status=CASE WHEN payment_status='paid' THEN 'refunded' ELSE payment_status END WHERE id=?", (oid,))
    else:
        db().execute("UPDATE orders SET payment_status='paid' WHERE id=?", (oid,))
    add_event(oid, st, "بواسطة الإدارة")
    notify(o["customer_id"], "تحديث على طلبك", f"{order_code(oid)}: {STATUS_AR[st]}", f"/orders/track?id={order_code(oid)}")
    db().commit()
    return {"ok": True}


# ------------------------------------------------------------------ finance
PERIODS = {"week": 7, "month": 30, "quarter": 90, "year": 365}


def _finance_rows(city=None, pharmacy=None):
    sql = ("SELECT o.*, p.name pharmacy_name, p.city pharmacy_city FROM orders o JOIN pharmacies p ON p.id=o.pharmacy_id WHERE 1=1")
    args = []
    if city:
        sql += " AND p.city=?"
        args.append(city)
    if pharmacy:
        sql += " AND o.pharmacy_id=?"
        args.append(pharmacy)
    return q_all(sql, args)


@bp.get("/finance")
@ADMIN
def finance():
    city, pharmacy = request.args.get("city") or None, request.args.get("pharmacy") or None
    period = request.args.get("period", "month")
    days = PERIODS.get(period, 30)
    fee_pct = setting("platform_fee_percent", 5)
    today = now().astimezone(CAIRO).date()
    rows = _finance_rows(city, pharmacy)
    done = [r for r in rows if r["status"] == "delivered"]
    ago = lambda r: (today - cairo_date(r["updated_at"])).days
    cur = [r for r in done if ago(r) < days]
    prev = [r for r in done if days <= ago(r) < days * 2]

    def agg(rs):
        sales = sum(r["total"] for r in rs)
        fees = sum(r["subtotal"] * fee_pct / 100 for r in rs)
        deliv = sum(r["delivery_fee"] for r in rs)
        return sales, fees, fees + deliv, len(rs)
    s, f, n, t = agg(cur)
    ps, pf, pn, pt = agg(prev)

    # مبيعات آخر 6 أشهر
    months = []
    y, m = today.year, today.month
    for _ in range(6):
        months.append((y, m))
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    months.reverse()
    sums = defaultdict(float)
    for r in done:
        d = cairo_date(r["updated_at"])
        sums[(d.year, d.month)] += r["total"]
    mn = ["يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]
    monthly = [{"label": mn[m - 1], "value": round(sums.get((y, m), 0), 2)} for y, m in months]

    by_city = defaultdict(float)
    for r in cur:
        by_city[r["pharmacy_city"]] += r["total"]
    by_ph = defaultdict(float)
    for r in cur:
        by_ph[r["pharmacy_name"]] += r["total"]
    top = sorted(by_ph.items(), key=lambda kv: -kv[1])[:3]

    tx_status = lambda s: {"delivered": "completed", "cancelled": "failed", "unavailable": "failed"}.get(s, "processing")
    tx_label = {"completed": "مكتملة", "processing": "قيد المعالجة", "failed": "فاشلة"}
    txs = sorted(rows, key=lambda r: -r["id"])
    page = max(1, int(request.args.get("page", 1) or 1))
    per = 6
    chunk = txs[(page - 1) * per: page * per]
    return {
        "period": period, "days": days, "fee_percent": fee_pct,
        "stats": {"sales": round(s, 2), "sales_change": pct_change(s, ps), "net": round(n, 2), "net_change": pct_change(n, pn),
                  "fees": round(f, 2), "fees_change": pct_change(f, pf), "transactions": t, "transactions_change": pct_change(t, pt)},
        "monthly": monthly,
        "by_city": [{"city": k, "value": round(v, 2)} for k, v in sorted(by_city.items(), key=lambda kv: -kv[1])],
        "top_pharmacies": [{"name": k, "value": round(v, 2)} for k, v in top],
        "transactions": [{"code": f"TR-{8000 + r['id']}", "order": order_code(r["id"]), "date": r["updated_at"], "pharmacy": r["pharmacy_name"],
                          "amount": r["total"], "status": tx_status(r["status"]), "status_label": tx_label[tx_status(r["status"])],
                          "method": PAYMENT_AR.get(r["payment_method"])} for r in chunk],
        "total": len(txs), "page": page, "pages": max(1, -(-len(txs) // per)),
        "filters": {"cities": list(database.AREAS.keys()),
                    "pharmacies": q_all("SELECT id,name FROM pharmacies WHERE status IN ('active','inactive') ORDER BY name")},
    }


@bp.get("/finance/export")
@ADMIN
def finance_export():
    rows = _finance_rows(request.args.get("city") or None, request.args.get("pharmacy") or None)
    fee_pct = setting("platform_fee_percent", 5)
    buf = io.StringIO()
    buf.write("\ufeff")
    w = csv.writer(buf)
    w.writerow(["رقم المعاملة", "رقم الطلب", "التاريخ", "الصيدلية", "المحافظة", "المبلغ (ج.م)", "رسوم المنصة (ج.م)", "طريقة الدفع", "حالة الطلب"])
    for r in sorted(rows, key=lambda r: -r["id"]):
        w.writerow([f"TR-{8000 + r['id']}", order_code(r["id"]), r["updated_at"], r["pharmacy_name"], r["pharmacy_city"], r["total"],
                    round(r["subtotal"] * fee_pct / 100, 2), PAYMENT_AR.get(r["payment_method"]), STATUS_AR[r["status"]]])
    return Response(buf.getvalue(), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=healup-finance-report.csv"})


# ------------------------------------------------------------------ settings
@bp.get("/settings")
@ADMIN
def get_settings():
    return {k: setting(k) for k in database.DEFAULT_SETTINGS}


@bp.put("/settings")
@ADMIN
def put_settings():
    d = body()
    for k in database.DEFAULT_SETTINGS:
        if k in d:
            try:
                v = float(d[k])
            except (TypeError, ValueError):
                return err("قيمة غير صحيحة")
            if v < 0 or (k.endswith("percent") and v > 100):
                return err("قيمة غير صحيحة")
            db().execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, str(v)))
    db().commit()
    return {"ok": True}
