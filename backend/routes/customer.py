"""مسارات العميل: الملف الشخصي، العناوين، السلة، الطلبات."""
import json
import re

from flask import Blueprint

from .. import database
from ..core import (db, q_all, q_one, q_val, err, body, auth_required, current_user, public_user, clean_phone, valid_phone,
                  valid_email, compute_totals, order_view, order_id_from_code, add_event, release_stock, notify, iso,
                  haversine, CANCELLABLE, order_code)
from .public import area_coords

bp = Blueprint("customer", __name__, url_prefix="/api")


# ------------------------------------------------------------------ profile
@bp.get("/me/profile")
@auth_required("customer")
def get_profile():
    u = current_user()
    addrs = q_all("SELECT id,label,kind,city,area,street,lat,lng FROM addresses WHERE user_id=? ORDER BY id", (u["id"],))
    stats = {"orders": q_val("SELECT COUNT(*) FROM orders WHERE customer_id=?", (u["id"],))}
    return {"user": public_user(u), "addresses": addrs, "stats": stats}


@bp.put("/me/profile")
@auth_required("customer")
def put_profile():
    u, d = current_user(), body()
    name = (d.get("name") or "").strip()
    email = (d.get("email") or "").strip().lower()
    phone = clean_phone(d.get("phone"))
    if len(name) < 3:
        return err("الاسم مطلوب")
    if not valid_email(email):
        return err("البريد الإلكتروني غير صحيح")
    if not valid_phone(phone):
        return err("رقم الهاتف غير صحيح")
    if q_one("SELECT id FROM users WHERE email=? AND id<>?", (email, u["id"])):
        return err("البريد الإلكتروني مستخدم بحساب آخر", 409)
    birth = d.get("birth_date") or None
    if birth and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", birth):
        return err("تاريخ الميلاد غير صحيح")
    db().execute("UPDATE users SET name=?,email=?,phone=?,birth_date=?,blood_type=? WHERE id=?",
                 (name, email, phone, birth, d.get("blood_type") or u.get("blood_type"), u["id"]))
    db().commit()
    return {"ok": True, "user": public_user(q_one("SELECT * FROM users WHERE id=?", (u["id"],)))}


@bp.post("/me/addresses")
@auth_required("customer")
def add_address():
    u, d = current_user(), body()
    city, area, street = d.get("city"), (d.get("area") or "").strip(), (d.get("street") or "").strip()
    label = (d.get("label") or "").strip() or "عنوان"
    if city not in database.AREAS:
        return err("اختر المحافظة")
    if not area or not street:
        return err("أدخل الحي والعنوان بالتفصيل")
    lat, lng = d.get("lat"), d.get("lng")
    if lat is None or lng is None:
        lat, lng = area_coords(city, area)
    kind = d.get("kind") if d.get("kind") in ("home", "work", "other") else "other"
    cur = db().execute("INSERT INTO addresses(user_id,label,kind,city,area,street,lat,lng) VALUES(?,?,?,?,?,?,?,?)",
                       (u["id"], label, kind, city, area, street, lat, lng))
    db().commit()
    return {"ok": True, "id": cur.lastrowid}, 201


@bp.delete("/me/addresses/<int:aid>")
@auth_required("customer")
def del_address(aid):
    cur = db().execute("DELETE FROM addresses WHERE id=? AND user_id=?", (aid, current_user()["id"]))
    db().commit()
    return {"ok": True} if cur.rowcount else err("العنوان غير موجود", 404)


# ------------------------------------------------------------------ cart
def cart_payload(uid, delivery_type="delivery"):
    rows = q_all(
        """SELECT c.medicine_id,c.qty,c.pharmacy_id,m.name_ar,m.name_en,m.form,m.icon,m.needs_prescription,
                  i.price,i.qty stock
           FROM cart_items c JOIN medicines m ON m.id=c.medicine_id
           LEFT JOIN inventory i ON i.medicine_id=c.medicine_id AND i.pharmacy_id=c.pharmacy_id
           WHERE c.user_id=? ORDER BY m.name_ar""", (uid,))
    pharmacy = None
    if rows:
        pharmacy = q_one("SELECT id,name,city,area,address,phone,status FROM pharmacies WHERE id=?", (rows[0]["pharmacy_id"],))
    subtotal = 0
    for r in rows:
        r["price"] = r["price"] if r["price"] is not None else 0
        r["line_total"] = round(r["price"] * r["qty"], 2)
        r["available"] = (r["stock"] or 0) >= r["qty"] and bool(pharmacy and pharmacy["status"] == "active")
        subtotal += r["line_total"]
    coupon = q_val("SELECT coupon FROM cart_meta WHERE user_id=?", (uid,), None)
    totals = compute_totals(subtotal, delivery_type, coupon)
    return {"pharmacy": pharmacy, "items": rows, "count": sum(r["qty"] for r in rows), "totals": totals,
            "needs_prescription": any(r["needs_prescription"] for r in rows),
            "all_available": all(r["available"] for r in rows)}


@bp.get("/cart")
@auth_required("customer")
def get_cart():
    from flask import request
    return cart_payload(current_user()["id"], request.args.get("delivery_type", "delivery"))


@bp.post("/cart/items")
@auth_required("customer")
def cart_add():
    u, d = current_user(), body()
    try:
        pid, mid, qty = int(d.get("pharmacy_id")), int(d.get("medicine_id")), max(1, int(d.get("qty") or 1))
    except (TypeError, ValueError):
        return err("بيانات غير صحيحة")
    inv = q_one("""SELECT i.qty,p.status FROM inventory i JOIN pharmacies p ON p.id=i.pharmacy_id
                   WHERE i.pharmacy_id=? AND i.medicine_id=?""", (pid, mid))
    if not inv or inv["status"] != "active" or inv["qty"] <= 0:
        return err("هذا الدواء غير متوفر حالياً في هذه الصيدلية", 409)
    other = q_one("SELECT pharmacy_id FROM cart_items WHERE user_id=? AND pharmacy_id<>? LIMIT 1", (u["id"], pid))
    if other:
        if not d.get("replace"):
            name = q_val("SELECT name FROM pharmacies WHERE id=?", (other["pharmacy_id"],), "صيدلية أخرى")
            return err(f"سلتك تحتوي على أدوية من «{name}». الطلب الواحد يكون من صيدلية واحدة. هل تريد تفريغ السلة والبدء من هذه الصيدلية؟",
                       409, code="different_pharmacy")
        db().execute("DELETE FROM cart_items WHERE user_id=?", (u["id"],))
    cur_qty = q_val("SELECT qty FROM cart_items WHERE user_id=? AND medicine_id=?", (u["id"], mid), 0)
    new_qty = min(cur_qty + qty, inv["qty"])
    db().execute("INSERT INTO cart_items(user_id,pharmacy_id,medicine_id,qty) VALUES(?,?,?,?) "
                 "ON CONFLICT(user_id,medicine_id) DO UPDATE SET qty=excluded.qty, pharmacy_id=excluded.pharmacy_id",
                 (u["id"], pid, mid, new_qty))
    db().commit()
    msg = "تمت الإضافة إلى السلة" if new_qty == cur_qty + qty else f"تمت الإضافة (الحد الأقصى المتاح {inv['qty']})"
    return {"ok": True, "message": msg, "count": cart_payload(u["id"])["count"]}


@bp.patch("/cart/items/<int:mid>")
@auth_required("customer")
def cart_update(mid):
    u, d = current_user(), body()
    try:
        qty = int(d.get("qty"))
    except (TypeError, ValueError):
        return err("الكمية غير صحيحة")
    row = q_one("SELECT pharmacy_id FROM cart_items WHERE user_id=? AND medicine_id=?", (u["id"], mid))
    if not row:
        return err("الصنف غير موجود في السلة", 404)
    if qty <= 0:
        db().execute("DELETE FROM cart_items WHERE user_id=? AND medicine_id=?", (u["id"], mid))
    else:
        stock = q_val("SELECT qty FROM inventory WHERE pharmacy_id=? AND medicine_id=?", (row["pharmacy_id"], mid), 0)
        if qty > stock:
            return err(f"المتاح من هذا الدواء {stock} فقط", 409, max=stock)
        db().execute("UPDATE cart_items SET qty=? WHERE user_id=? AND medicine_id=?", (qty, u["id"], mid))
    db().commit()
    return cart_payload(u["id"])


@bp.delete("/cart/items/<int:mid>")
@auth_required("customer")
def cart_remove(mid):
    db().execute("DELETE FROM cart_items WHERE user_id=? AND medicine_id=?", (current_user()["id"], mid))
    db().commit()
    return cart_payload(current_user()["id"])


@bp.post("/cart/coupon")
@auth_required("customer")
def cart_coupon():
    u, code = current_user(), (body().get("code") or "").strip().upper()
    if not code:
        db().execute("DELETE FROM cart_meta WHERE user_id=?", (u["id"],))
        db().commit()
        return cart_payload(u["id"])
    if not q_one("SELECT code FROM coupons WHERE code=? AND active=1", (code,)):
        return err("كود الخصم غير صحيح أو منتهي")
    db().execute("INSERT INTO cart_meta(user_id,coupon) VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET coupon=excluded.coupon",
                 (u["id"], code))
    db().commit()
    return cart_payload(u["id"])


# ------------------------------------------------------------------ orders
@bp.post("/orders")
@auth_required("customer")
def create_order():
    u, d = current_user(), body()
    cart = cart_payload(u["id"], d.get("delivery_type", "delivery"))
    if not cart["items"]:
        return err("السلة فارغة")
    if not cart["all_available"]:
        return err("بعض الأدوية في سلتك لم تعد متوفرة بالكمية المطلوبة. راجع السلة.", 409)
    dtype = d.get("delivery_type", "delivery")
    if dtype not in ("delivery", "pickup"):
        return err("طريقة الاستلام غير صحيحة")
    method = d.get("payment_method", "cash")
    if method not in ("card", "cash", "instapay", "fawry"):
        return err("طريقة الدفع غير صحيحة")
    rx = d.get("prescription_file") or None
    if cart["needs_prescription"] and not rx:
        return err("سلتك تحتوي على دواء يتطلب وصفة طبية. من فضلك ارفع صورة الوصفة.", 400, code="needs_prescription")
    if rx and not rx.startswith(f"u{u['id']}_"):
        return err("ملف الوصفة غير صالح")
    ph = cart["pharmacy"]
    city, area, street = d.get("city"), (d.get("area") or "").strip(), (d.get("address") or "").strip()
    lat, lng = d.get("lat"), d.get("lng")
    if dtype == "delivery":
        if city not in database.AREAS or not area or len(street) < 4:
            return err("أدخل عنوان التوصيل كاملاً (المحافظة، الحي، الشارع ورقم العقار)")
    else:
        city, area, street = ph["city"], ph["area"], f"استلام من {ph['name']}"
    if lat is None or lng is None:
        lat, lng = area_coords(city, area)
    phone = clean_phone(d.get("recipient_phone") or u["phone"])
    if not valid_phone(phone):
        return err("رقم هاتف المستلم غير صحيح")
    t = cart["totals"]
    if dtype != "delivery":
        t = compute_totals(t["subtotal"], "pickup", t["coupon"])
    pay_status = "unpaid" if method == "cash" else "paid"   # محاكاة: لا توجد بوابة دفع حقيقية
    cur = db().execute(
        """INSERT INTO orders(customer_id,pharmacy_id,status,delivery_type,city,area,address,lat,lng,recipient_name,recipient_phone,
           payment_method,payment_status,subtotal,delivery_fee,discount,vat,total,coupon,prescription_file,notes,urgent,created_at,updated_at)
           VALUES(?,?,'pending',?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (u["id"], ph["id"], dtype, city, area, street, lat, lng, (d.get("recipient_name") or u["name"]).strip(), phone,
         method, pay_status, t["subtotal"], t["delivery_fee"], t["discount"], t["vat"], t["total"], t["coupon"], rx,
         (d.get("notes") or "")[:300], 1 if d.get("urgent") else 0, iso(), iso()))
    oid = cur.lastrowid
    for it in cart["items"]:
        db().execute("INSERT INTO order_items(order_id,medicine_id,name,qty,unit_price) VALUES(?,?,?,?,?)",
                     (oid, it["medicine_id"], it["name_ar"], it["qty"], it["price"]))
    add_event(oid, "pending", "تم إنشاء الطلب")
    db().execute("DELETE FROM cart_items WHERE user_id=?", (u["id"],))
    db().execute("DELETE FROM cart_meta WHERE user_id=?", (u["id"],))
    ph_user = q_val("SELECT user_id FROM pharmacies WHERE id=?", (ph["id"],))
    notify(ph_user, "طلب جديد", f"طلب {order_code(oid)} بانتظار تأكيد التوفر", "/pharmacy/new-orders")
    notify(u["id"], "تم استلام طلبك", f"طلب {order_code(oid)} بانتظار تأكيد الصيدلية", f"/orders/track?id={order_code(oid)}")
    db().commit()
    return {"ok": True, "code": order_code(oid)}, 201


def _own_order(code):
    oid = order_id_from_code(code)
    o = q_one("SELECT * FROM orders WHERE id=? AND customer_id=?", (oid, current_user()["id"])) if oid else None
    return o


@bp.get("/orders")
@auth_required("customer")
def list_orders():
    from flask import request
    status = request.args.get("status", "all")
    sql = "SELECT * FROM orders WHERE customer_id=?"
    args = [current_user()["id"]]
    if status == "active":
        sql += " AND status IN ('pending','confirmed','preparing','ready','out_for_delivery')"
    elif status == "delivered":
        sql += " AND status='delivered'"
    elif status == "cancelled":
        sql += " AND status IN ('cancelled','unavailable')"
    rows = q_all(sql + " ORDER BY id DESC LIMIT 100", args)
    return {"items": [order_view(o) for o in rows]}


@bp.get("/orders/<code>")
@auth_required("customer")
def get_order(code):
    o = _own_order(code)
    return order_view(o) if o else err("الطلب غير موجود", 404)


@bp.post("/orders/<code>/cancel")
@auth_required("customer")
def cancel_order(code):
    o = _own_order(code)
    if not o:
        return err("الطلب غير موجود", 404)
    if o["status"] not in CANCELLABLE:
        return err("لا يمكن إلغاء الطلب بعد خروجه للتوصيل أو اكتماله")
    release_stock(o["id"])
    db().execute("UPDATE orders SET cancel_reason=?, payment_status=CASE WHEN payment_status='paid' THEN 'refunded' ELSE payment_status END WHERE id=?",
                 ((body().get("reason") or "ألغاه العميل")[:200], o["id"]))
    add_event(o["id"], "cancelled", "ألغاه العميل")
    notify(q_val("SELECT user_id FROM pharmacies WHERE id=?", (o["pharmacy_id"],)), "تم إلغاء طلب",
           f"ألغى العميل الطلب {order_code(o['id'])}", "/pharmacy/completed")
    db().commit()
    return {"ok": True}


@bp.post("/orders/<code>/reorder")
@auth_required("customer")
def reorder(code):
    """إعادة الطلب: أضف نفس الأدوية للسلة من أقرب صيدلية تملكها كلها."""
    u, o = current_user(), _own_order(code)
    if not o:
        return err("الطلب غير موجود", 404)
    items = q_all("SELECT medicine_id,name,qty FROM order_items WHERE order_id=?", (o["id"],))
    best = None
    for p in q_all("SELECT * FROM pharmacies WHERE status='active'"):
        ok = all(q_val("SELECT qty FROM inventory WHERE pharmacy_id=? AND medicine_id=?", (p["id"], i["medicine_id"]), 0) >= i["qty"]
                 for i in items)
        if ok:
            dist = haversine(o["lat"], o["lng"], p["lat"], p["lng"])
            if best is None or (dist or 0) < best[0]:
                best = ((dist or 0), p)
    if not best:
        return err("بعض أدوية هذا الطلب غير متوفرة حالياً في أي صيدلية. جرّب البحث عن كل دواء على حدة.", 409)
    db().execute("DELETE FROM cart_items WHERE user_id=?", (u["id"],))
    for i in items:
        db().execute("INSERT INTO cart_items(user_id,pharmacy_id,medicine_id,qty) VALUES(?,?,?,?)",
                     (u["id"], best[1]["id"], i["medicine_id"], i["qty"]))
    db().commit()
    return {"ok": True, "pharmacy": best[1]["name"]}
