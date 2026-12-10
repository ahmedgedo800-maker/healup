"""مسارات الصيدلية."""
from collections import defaultdict
from datetime import timedelta

from flask import Blueprint, g, request

from .. import database
from ..core import (db, q_all, q_one, q_val, err, body, auth_required, current_user, clean_phone, valid_phone, valid_email,
                  order_view, order_id_from_code, add_event, reserve_stock, release_stock, reroute_order, notify, iso, now,
                  cairo_date, parse_iso, pct_change, haversine, order_code, STATUS_AR, ACTIVE_STATUSES, norm_ar, CAIRO)
from .public import area_coords

bp = Blueprint("pharmacy", __name__, url_prefix="/api/pharmacy")
GROUPS = {
    "new": ("pending",),
    "current": ACTIVE_STATUSES,
    "completed": ("delivered",),
}


def _cutoff(n):
    start = now().astimezone(CAIRO).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=n)
    return start.astimezone(__import__("datetime").timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _in(statuses):
    return "(" + ",".join(f"'{s}'" for s in statuses) + ")"


def _row(o):
    v = order_view(o, with_pharmacy=False, with_customer=True)
    ph = g.pharmacy
    v["distance_km"] = haversine(o["lat"], o["lng"], ph["lat"], ph["lng"])
    return v


# ------------------------------------------------------------------ profile
@bp.get("/me")
@auth_required("pharmacy")
def me():
    u = current_user()
    p = dict(g.pharmacy)
    p["email"] = u["email"]
    p["owner_name"] = u["name"]
    return {"pharmacy": p, "cities": {c: [a[0] for a in v] for c, v in database.AREAS.items()}}


@bp.put("/me")
@auth_required("pharmacy")
def update_me():
    u, d, p = current_user(), body(), g.pharmacy
    name = (d.get("name") or "").strip()
    email = (d.get("email") or "").strip().lower()
    phone = clean_phone(d.get("phone"))
    city, area = d.get("city"), (d.get("area") or "").strip()
    if len(name) < 3:
        return err("اسم الصيدلية مطلوب")
    if not valid_email(email):
        return err("البريد الإلكتروني غير صحيح")
    if not valid_phone(phone):
        return err("رقم الهاتف غير صحيح")
    if city not in database.AREAS or not area:
        return err("اختر المحافظة والحي")
    if q_one("SELECT id FROM users WHERE email=? AND id<>?", (email, u["id"])):
        return err("البريد الإلكتروني مستخدم بحساب آخر", 409)
    lat, lng = d.get("lat"), d.get("lng")
    if lat is None or lng is None:
        if (city, area) != (p["city"], p["area"]):
            lat, lng = area_coords(city, area)
        else:
            lat, lng = p["lat"], p["lng"]
    emerg = clean_phone(d.get("emergency_phone")) or None
    db().execute("""UPDATE pharmacies SET name=?,pharmacist=?,phone=?,emergency_phone=?,city=?,area=?,address=?,lat=?,lng=? WHERE id=?""",
                 (name, (d.get("pharmacist") or "").strip(), phone, emerg, city, area, (d.get("address") or "").strip(), lat, lng, p["id"]))
    db().execute("UPDATE users SET email=?, name=? WHERE id=?", (email, (d.get("pharmacist") or u["name"]).strip(), u["id"]))
    db().commit()
    return {"ok": True}


# ------------------------------------------------------------------ dashboard
@bp.get("/dashboard")
@auth_required("pharmacy")
def dashboard():
    pid = g.pharmacy["id"]
    today = now().astimezone(CAIRO).date()
    delivered = q_all("SELECT total,updated_at FROM orders WHERE pharmacy_id=? AND status='delivered'", (pid,))
    done_today = sum(1 for o in delivered if cairo_date(o["updated_at"]) == today)
    done_yest = sum(1 for o in delivered if cairo_date(o["updated_at"]) == today - timedelta(days=1))
    w1 = sum(o["total"] for o in delivered if 0 <= (today - cairo_date(o["updated_at"])).days < 7)
    w0 = sum(o["total"] for o in delivered if 7 <= (today - cairo_date(o["updated_at"])).days < 14)
    new_rows = q_all("SELECT * FROM orders WHERE pharmacy_id=? AND status='pending' ORDER BY id DESC LIMIT 5", (pid,))
    act_rows = q_all(f"SELECT * FROM orders WHERE pharmacy_id=? AND status IN {_in(ACTIVE_STATUSES)} ORDER BY updated_at DESC LIMIT 5", (pid,))
    return {
        "pharmacy": {"name": g.pharmacy["name"]},
        "stats": {
            "new": q_val("SELECT COUNT(*) FROM orders WHERE pharmacy_id=? AND status='pending'", (pid,)),
            "in_progress": q_val(f"SELECT COUNT(*) FROM orders WHERE pharmacy_id=? AND status IN {_in(ACTIVE_STATUSES)}", (pid,)),
            "completed_today": done_today, "completed_change": pct_change(done_today, done_yest),
            "revenue_week": round(w1, 2), "revenue_change": pct_change(w1, w0),
            "low_stock": q_val("SELECT COUNT(*) FROM inventory WHERE pharmacy_id=? AND qty<=5", (pid,)),
        },
        "new_orders": [_row(o) for o in new_rows],
        "activity": [_row(o) for o in act_rows],
    }


# ------------------------------------------------------------------ orders
@bp.get("/orders")
@auth_required("pharmacy")
def orders():
    pid = g.pharmacy["id"]
    group = request.args.get("group", "new")
    if group not in GROUPS:
        return err("مجموعة غير معروفة")
    sql = f"SELECT o.* FROM orders o JOIN users c ON c.id=o.customer_id WHERE o.pharmacy_id=? AND o.status IN {_in(GROUPS[group])}"
    args = [pid]
    st = request.args.get("status")
    if st in ("confirmed", "preparing", "ready", "out_for_delivery"):
        if st == "preparing":
            sql += " AND o.status IN ('confirmed','preparing')"
        elif st == "out_for_delivery":
            sql += " AND o.status IN ('out_for_delivery','ready')"
    q = (request.args.get("q") or "").strip()
    if q:
        n = f"%{norm_ar(q)}%"
        sql += (" AND (norm(c.name) LIKE ? OR upper('HLP-'||(o.id+10000)) LIKE ? OR EXISTS("
                "SELECT 1 FROM order_items oi WHERE oi.order_id=o.id AND norm(oi.name) LIKE ?))")
        args += [n, f"%{q.upper().replace('#', '')}%", n]
    if request.args.get("urgent") == "1":
        sql += " AND o.urgent=1"
    if request.args.get("rx") == "1":
        sql += " AND o.prescription_file IS NOT NULL"
    period = request.args.get("period")
    if period in ("today", "week", "month"):
        days = {"today": 0, "week": 6, "month": 29}[period]
        start = (now().astimezone(CAIRO).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days))
        sql += " AND o.updated_at>=?"
        args.append(start.astimezone(__import__("datetime").timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    page = request.args.get("page", 1)
    per = min(int(request.args.get("per_page", 8) or 8), 50)
    from ..core import paginate
    order_sql = "ORDER BY o.urgent DESC, o.id DESC" if group == "new" else "ORDER BY o.updated_at DESC"
    items, meta = paginate(sql, args, page, per, order_sql)
    counts = {
        "new": q_val("SELECT COUNT(*) FROM orders WHERE pharmacy_id=? AND status='pending'", (pid,)),
        "all": q_val(f"SELECT COUNT(*) FROM orders WHERE pharmacy_id=? AND status IN {_in(ACTIVE_STATUSES)}", (pid,)),
        "preparing": q_val("SELECT COUNT(*) FROM orders WHERE pharmacy_id=? AND status IN ('confirmed','preparing')", (pid,)),
        "out": q_val("SELECT COUNT(*) FROM orders WHERE pharmacy_id=? AND status IN ('out_for_delivery','ready')", (pid,)),
    }
    return {"items": [_row(o) for o in items], **meta, "counts": counts}


def _my_order(code):
    oid = order_id_from_code(code)
    return q_one("SELECT * FROM orders WHERE id=? AND pharmacy_id=?", (oid, g.pharmacy["id"])) if oid else None


@bp.get("/orders/<code>")
@auth_required("pharmacy")
def order_detail(code):
    o = _my_order(code)
    return _row(o) if o else err("الطلب غير موجود", 404)


@bp.post("/orders/<code>/action")
@auth_required("pharmacy")
def order_action(code):
    o = _my_order(code)
    if not o:
        return err("الطلب غير موجود", 404)
    d = body()
    action, st = d.get("action"), o["status"]
    oid = o["id"]
    cust = o["customer_id"]
    link = f"/orders/track?id={order_code(oid)}"

    if action == "available" and st == "pending":
        ok, msg = reserve_stock(oid)
        if not ok:
            return err(msg, 409)
        add_event(oid, "confirmed", "أكدت الصيدلية توفر الأدوية")
        notify(cust, "تم تأكيد توفر دوائك", f"{g.pharmacy['name']} أكدت توفر طلبك {order_code(oid)}", link)
        result = "confirmed"
    elif action == "unavailable" and st == "pending":
        new_ph = reroute_order(oid)
        if new_ph:
            add_event(oid, "pending", f"غير متوفر في {g.pharmacy['name']} — تم تحويل الطلب إلى {new_ph['name']}")
            notify(cust, "تم تحويل طلبك لصيدلية أخرى",
                   f"الدواء غير متوفر في {g.pharmacy['name']}، حوّلنا طلبك {order_code(oid)} إلى {new_ph['name']}", link)
            notify(new_ph["user_id"], "طلب جديد", f"طلب {order_code(oid)} بانتظار تأكيد التوفر", "/pharmacy/new-orders")
            result = "rerouted"
        else:
            db().execute("UPDATE orders SET cancel_reason=?, payment_status=CASE WHEN payment_status='paid' THEN 'refunded' ELSE payment_status END WHERE id=?",
                         ("الدواء غير متوفر في أي صيدلية قريبة", oid))
            add_event(oid, "unavailable", "الدواء غير متوفر في أي صيدلية حالياً")
            notify(cust, "عذراً، الدواء غير متوفر", f"لم نجد صيدلية متاحة لطلبك {order_code(oid)} حالياً", link)
            result = "unavailable"
    elif action == "preparing" and st == "confirmed":
        add_event(oid, "preparing", "جاري تجهيز الأدوية")
        notify(cust, "جاري تجهيز طلبك", order_code(oid), link)
        result = "preparing"
    elif action in ("out_for_delivery", "ready") and st in ("confirmed", "preparing"):
        if o["delivery_type"] == "pickup":
            action = "ready"
        elif action == "ready":
            action = "out_for_delivery"
        if action == "out_for_delivery":
            drv = (d.get("driver_name") or "").strip() or database.DRIVERS[oid % len(database.DRIVERS)][0]
            phone = clean_phone(d.get("driver_phone")) or dict(database.DRIVERS).get(drv, "01011112222")
            db().execute("UPDATE orders SET driver_name=?, driver_phone=? WHERE id=?", (drv, phone, oid))
            add_event(oid, "out_for_delivery", f"المندوب: {drv}")
            notify(cust, "طلبك في الطريق إليك", f"المندوب {drv}", link)
        else:
            add_event(oid, "ready", "الطلب جاهز للاستلام من الصيدلية")
            notify(cust, "طلبك جاهز للاستلام", g.pharmacy["name"], link)
        result = action
    elif action == "delivered" and st in ("out_for_delivery", "ready"):
        db().execute("UPDATE orders SET payment_status='paid' WHERE id=?", (oid,))
        add_event(oid, "delivered", "تم التسليم")
        notify(cust, "تم تسليم طلبك", "نتمنى لك الشفاء العاجل", link)
        result = "delivered"
    else:
        return err(f"لا يمكن تنفيذ هذا الإجراء والطلب في حالة «{STATUS_AR.get(st, st)}»", 409)
    db().commit()
    return {"ok": True, "result": result, "order": _row(q_one("SELECT * FROM orders WHERE id=?", (oid,)))}


# ------------------------------------------------------------------ analytics
@bp.get("/analytics")
@auth_required("pharmacy")
def analytics():
    pid = g.pharmacy["id"]
    days = 30 if request.args.get("range") == "30" else 7
    today = now().astimezone(CAIRO).date()
    rows = q_all("""SELECT o.id,o.status,o.total,o.updated_at,o.created_at FROM orders o WHERE o.pharmacy_id=?""", (pid,))
    delivered = [r for r in rows if r["status"] == "delivered"]

    def in_range(r, a, b):  # a..b أيام للخلف
        n = (today - cairo_date(r["updated_at"])).days
        return a <= n < b
    cur = [r for r in delivered if in_range(r, 0, days)]
    prev = [r for r in delivered if in_range(r, days, days * 2)]
    rev, rev_prev = sum(r["total"] for r in cur), sum(r["total"] for r in prev)
    avg, avg_prev = (rev / len(cur) if cur else 0), (rev_prev / len(prev) if prev else 0)
    fin = [r for r in rows if r["status"] in ("delivered", "cancelled", "unavailable") and in_range(r, 0, days)]
    fin_prev = [r for r in rows if r["status"] in ("delivered", "cancelled", "unavailable") and in_range(r, days, days * 2)]
    rate = round(100 * len(cur) / len(fin), 1) if fin else 0
    rate_prev = round(100 * len(prev) / len(fin_prev), 1) if fin_prev else 0

    series = defaultdict(float)
    for r in cur:
        series[cairo_date(r["updated_at"])] += r["total"]
    daily = []
    names = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
    for i in range(days - 1, -1, -1):
        dt = today - timedelta(days=i)
        daily.append({"date": dt.isoformat(), "label": names[dt.weekday()] if days == 7 else f"{dt.day}/{dt.month}",
                      "revenue": round(series.get(dt, 0), 2)})

    def top(lo, hi):
        return q_all("""SELECT oi.name, SUM(oi.qty) qty, COUNT(DISTINCT oi.order_id) orders
                        FROM order_items oi JOIN orders o ON o.id=oi.order_id
                        WHERE o.pharmacy_id=? AND o.status='delivered' AND o.updated_at>=?
                        GROUP BY oi.name ORDER BY orders DESC, qty DESC LIMIT 5""", (pid, _cutoff(days - 1)))
    cat_rows = q_all("""SELECT m.category, o.id oid, oi.qty*oi.unit_price rev, o.updated_at
                        FROM order_items oi JOIN orders o ON o.id=oi.order_id LEFT JOIN medicines m ON m.id=oi.medicine_id
                        WHERE o.pharmacy_id=? AND o.status='delivered'""", (pid,))
    cats = defaultdict(lambda: {"orders": set(), "revenue": 0.0, "prev": 0.0})
    for r in cat_rows:
        n = (today - cairo_date(r["updated_at"])).days
        c = cats[r["category"] or "أخرى"]
        if 0 <= n < days:
            c["orders"].add(r["oid"])
            c["revenue"] += r["rev"]
        elif days <= n < days * 2:
            c["prev"] += r["rev"]
    categories = []
    for k, v in sorted(cats.items(), key=lambda kv: -kv[1]["revenue"]):
        if not v["orders"]:
            continue
        growth = pct_change(v["revenue"], v["prev"]) if v["prev"] else 0.0
        categories.append({"category": k, "orders": len(v["orders"]), "revenue": round(v["revenue"], 2), "growth": growth,
                           "label": "مرتفع" if growth > 5 else "منخفض" if growth < -2 else "مستقر"})
    return {"days": days,
            "stats": {"revenue": round(rev, 2), "revenue_change": pct_change(rev, rev_prev),
                      "completed": len(cur), "completed_change": pct_change(len(cur), len(prev)),
                      "avg_order": round(avg, 2), "avg_change": pct_change(avg, avg_prev),
                      "completion_rate": rate, "rate_change": round(rate - rate_prev, 1)},
            "daily": daily, "top_medicines": top(0, days), "categories": categories}


# ------------------------------------------------------------------ inventory
@bp.get("/inventory")
@auth_required("pharmacy")
def inventory():
    pid = g.pharmacy["id"]
    q = norm_ar(request.args.get("q", "").strip())
    sql = """SELECT i.medicine_id,i.price,i.qty,m.name_ar,m.name_en,m.category,m.form,m.price base_price
             FROM inventory i JOIN medicines m ON m.id=i.medicine_id WHERE i.pharmacy_id=?"""
    args = [pid]
    if q:
        sql += " AND (norm(m.name_ar) LIKE ? OR norm(m.name_en) LIKE ?)"
        args += [f"%{q}%", f"%{q}%"]
    if request.args.get("low") == "1":
        sql += " AND i.qty<=5"
    from ..core import paginate
    items, meta = paginate(sql, args, request.args.get("page", 1), 10, "ORDER BY i.qty ASC, m.name_ar")
    return {"items": items, **meta,
            "summary": {"total": q_val("SELECT COUNT(*) FROM inventory WHERE pharmacy_id=?", (pid,)),
                        "low": q_val("SELECT COUNT(*) FROM inventory WHERE pharmacy_id=? AND qty BETWEEN 1 AND 5", (pid,)),
                        "out": q_val("SELECT COUNT(*) FROM inventory WHERE pharmacy_id=? AND qty=0", (pid,))}}


@bp.get("/catalog")
@auth_required("pharmacy")
def catalog():
    q = norm_ar(request.args.get("q", "").strip())
    if len(q) < 2:
        return {"items": []}
    return {"items": q_all("SELECT id,name_ar,name_en,category,price FROM medicines WHERE norm(name_ar) LIKE ? OR norm(name_en) LIKE ? LIMIT 10",
                           (f"%{q}%", f"%{q}%"))}


@bp.post("/inventory")
@auth_required("pharmacy")
def inventory_add():
    d, pid = body(), g.pharmacy["id"]
    try:
        qty, price = int(d.get("qty")), round(float(d.get("price")), 2)
    except (TypeError, ValueError):
        return err("أدخل السعر والكمية بشكل صحيح")
    if qty < 0 or price <= 0:
        return err("السعر يجب أن يكون أكبر من صفر والكمية صفر أو أكثر")
    mid = d.get("medicine_id")
    if not mid:  # دواء جديد غير موجود في الكتالوج
        name = (d.get("name_ar") or "").strip()
        if len(name) < 2:
            return err("اختر دواءً من القائمة أو اكتب اسم دواء جديد")
        cur = db().execute("INSERT INTO medicines(name_ar,name_en,form,category,price) VALUES(?,?,?,?,?)",
                           (name, (d.get("name_en") or "").strip(), d.get("form") or "", d.get("category") or "أخرى", price))
        mid = cur.lastrowid
    elif not q_one("SELECT id FROM medicines WHERE id=?", (mid,)):
        return err("الدواء غير موجود", 404)
    db().execute("INSERT INTO inventory(pharmacy_id,medicine_id,price,qty) VALUES(?,?,?,?) "
                 "ON CONFLICT(pharmacy_id,medicine_id) DO UPDATE SET price=excluded.price, qty=excluded.qty",
                 (pid, mid, price, qty))
    db().commit()
    return {"ok": True, "medicine_id": mid}, 201


@bp.put("/inventory/<int:mid>")
@auth_required("pharmacy")
def inventory_update(mid):
    d = body()
    try:
        qty, price = int(d.get("qty")), round(float(d.get("price")), 2)
    except (TypeError, ValueError):
        return err("أدخل السعر والكمية بشكل صحيح")
    if qty < 0 or price <= 0:
        return err("قيم غير صحيحة")
    cur = db().execute("UPDATE inventory SET price=?, qty=? WHERE pharmacy_id=? AND medicine_id=?", (price, qty, g.pharmacy["id"], mid))
    db().commit()
    return {"ok": True} if cur.rowcount else err("الصنف غير موجود في مخزونك", 404)


@bp.delete("/inventory/<int:mid>")
@auth_required("pharmacy")
def inventory_delete(mid):
    cur = db().execute("DELETE FROM inventory WHERE pharmacy_id=? AND medicine_id=?", (g.pharmacy["id"], mid))
    db().commit()
    return {"ok": True} if cur.rowcount else err("الصنف غير موجود في مخزونك", 404)
