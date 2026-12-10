"""قاعدة بيانات Healup (SQLite) + بيانات تجريبية."""
import os
import sqlite3
import random
import json
from datetime import datetime, timedelta, timezone

from werkzeug.security import generate_password_hash

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # مجلد المشروع
DB_PATH = os.environ.get("HEALUP_DB", os.path.join(ROOT_DIR, "instance", "healup.db"))

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  role TEXT NOT NULL CHECK(role IN ('customer','pharmacy','admin')),
  name TEXT NOT NULL,
  email TEXT UNIQUE,
  phone TEXT,
  password_hash TEXT NOT NULL,
  active INTEGER NOT NULL DEFAULT 1,
  birth_date TEXT,
  blood_type TEXT,
  city TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pharmacies (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  pharmacist TEXT,
  license TEXT UNIQUE,
  phone TEXT,
  emergency_phone TEXT,
  city TEXT,
  area TEXT,
  address TEXT,
  lat REAL,
  lng REAL,
  status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','active','inactive','rejected')),
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS addresses (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  label TEXT NOT NULL,
  kind TEXT NOT NULL DEFAULT 'home',
  city TEXT, area TEXT, street TEXT,
  lat REAL, lng REAL
);

CREATE TABLE IF NOT EXISTS medicines (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name_ar TEXT NOT NULL,
  name_en TEXT,
  form TEXT,
  category TEXT,
  price REAL NOT NULL,
  icon TEXT DEFAULT 'medication',
  needs_prescription INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS inventory (
  pharmacy_id INTEGER NOT NULL REFERENCES pharmacies(id) ON DELETE CASCADE,
  medicine_id INTEGER NOT NULL REFERENCES medicines(id) ON DELETE CASCADE,
  price REAL NOT NULL,
  qty INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (pharmacy_id, medicine_id)
);

CREATE TABLE IF NOT EXISTS cart_items (
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  pharmacy_id INTEGER NOT NULL REFERENCES pharmacies(id) ON DELETE CASCADE,
  medicine_id INTEGER NOT NULL REFERENCES medicines(id) ON DELETE CASCADE,
  qty INTEGER NOT NULL DEFAULT 1,
  PRIMARY KEY (user_id, medicine_id)
);

CREATE TABLE IF NOT EXISTS cart_meta (
  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  coupon TEXT
);

CREATE TABLE IF NOT EXISTS coupons (
  code TEXT PRIMARY KEY,
  kind TEXT NOT NULL CHECK(kind IN ('percent','fixed')),
  value REAL NOT NULL,
  active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS orders (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  customer_id INTEGER NOT NULL REFERENCES users(id),
  pharmacy_id INTEGER NOT NULL REFERENCES pharmacies(id),
  status TEXT NOT NULL DEFAULT 'pending',
  delivery_type TEXT NOT NULL DEFAULT 'delivery',
  city TEXT, area TEXT, address TEXT,
  lat REAL, lng REAL,
  recipient_name TEXT, recipient_phone TEXT,
  payment_method TEXT NOT NULL DEFAULT 'cash',
  payment_status TEXT NOT NULL DEFAULT 'unpaid',
  subtotal REAL NOT NULL DEFAULT 0,
  delivery_fee REAL NOT NULL DEFAULT 0,
  discount REAL NOT NULL DEFAULT 0,
  vat REAL NOT NULL DEFAULT 0,
  total REAL NOT NULL DEFAULT 0,
  coupon TEXT,
  prescription_file TEXT,
  notes TEXT,
  urgent INTEGER NOT NULL DEFAULT 0,
  driver_name TEXT, driver_phone TEXT,
  tried_pharmacies TEXT NOT NULL DEFAULT '[]',
  cancel_reason TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS order_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
  medicine_id INTEGER REFERENCES medicines(id),
  name TEXT NOT NULL,
  qty INTEGER NOT NULL,
  unit_price REAL NOT NULL,
  stock_reserved INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS order_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
  status TEXT NOT NULL,
  note TEXT,
  at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS otps (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  code TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  used INTEGER NOT NULL DEFAULT 0,
  attempts INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS notifications (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  title TEXT NOT NULL,
  body TEXT,
  link TEXT,
  is_read INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS newsletter (
  email TEXT PRIMARY KEY,
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_orders_pharmacy ON orders(pharmacy_id, status);
CREATE INDEX IF NOT EXISTS idx_orders_customer ON orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_inventory_med ON inventory(medicine_id);
"""

DEFAULT_SETTINGS = {
    "platform_fee_percent": "5",
    "delivery_fee": "15",
    "free_delivery_threshold": "200",
    "vat_percent": "14",
}


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db(seed=True):
    conn = connect()
    conn.executescript(SCHEMA)
    for k, v in DEFAULT_SETTINGS.items():
        conn.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))
    conn.commit()
    has_users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if seed and not has_users:
        seed_demo(conn)
    conn.close()


# ---------------------------------------------------------------- seed data
MEDICINES = [
    # (name_ar, name_en, form, category, price, icon, rx)
    ("بانادول إكسترا 500 مجم - 24 قرص", "Panadol Extra", "أقراص", "المسكنات", 45, "medication", 0),
    ("بنادول نايت - 20 قرص", "Panadol Night", "أقراص", "المسكنات", 38, "medication", 0),
    ("بروفين 400 مجم - 30 قرص", "Brufen 400", "أقراص", "المسكنات", 32, "medication", 0),
    ("كونجستال - 24 قرص", "Congestal", "أقراص", "المسكنات", 28, "medication", 0),
    ("أوميجا 3 - 30 كبسولة", "Omega 3", "كبسولات", "الفيتامينات", 120, "vaccines", 0),
    ("فولتارين جل - 50 جم", "Voltaren Gel", "جل", "المسكنات", 65, "sanitizer", 0),
    ("أوجمنتين 1 جم - 14 قرص", "Augmentin 1g", "أقراص", "المضادات الحيوية", 135, "medication", 1),
    ("أوجمنتين 625 مجم - 14 قرص", "Augmentin 625", "أقراص", "المضادات الحيوية", 98, "medication", 1),
    ("زيثروماكس 500 مجم - 3 أقراص", "Zithromax 500", "أقراص", "المضادات الحيوية", 110, "medication", 1),
    ("فلاجيل 500 مجم - 20 قرص", "Flagyl 500", "أقراص", "المضادات الحيوية", 24, "medication", 1),
    ("سيبروفلوكساسين 500 - 10 أقراص", "Ciprofloxacin 500", "أقراص", "المضادات الحيوية", 52, "medication", 1),
    ("أموكسيل 500 مجم - 16 كبسولة", "Amoxil 500", "كبسولات", "المضادات الحيوية", 41, "medication", 1),
    ("فيتامين سي 1000 مجم فوار - 20 قرص", "Vitamin C 1000", "أقراص فوارة", "الفيتامينات", 65, "vaccines", 0),
    ("فيتامين د3 50000 وحدة - 4 كبسولات", "Vitamin D3 50000", "كبسولات", "الفيتامينات", 48, "vaccines", 0),
    ("سنتروم - 30 قرص", "Centrum", "أقراص", "الفيتامينات", 210, "vaccines", 0),
    ("نيوروبيون - 30 قرص", "Neurobion", "أقراص", "الفيتامينات", 78, "vaccines", 0),
    ("زنك 50 مجم - 30 قرص", "Zinc 50", "أقراص", "الفيتامينات", 55, "vaccines", 0),
    ("كريم ميبو للحروق - 30 جم", "Mebo Ointment", "كريم", "العناية بالبشرة", 62, "sanitizer", 0),
    ("كريم ترطيب نيفيا - 100 مل", "Nivea Cream", "كريم", "العناية بالبشرة", 75, "sanitizer", 0),
    ("واقي شمس لاروش بوزيه SPF50", "La Roche-Posay SPF50", "كريم", "العناية بالبشرة", 480, "sanitizer", 0),
    ("بيتادين محلول مطهر - 120 مل", "Betadine", "محلول", "العناية بالبشرة", 36, "sanitizer", 0),
    ("لانتوس سولوستار - 5 أقلام", "Lantus SoloStar", "حقن", "الأمراض المزمنة", 780, "vaccines", 1),
    ("جلوكوفاج 850 مجم - 30 قرص", "Glucophage 850", "أقراص", "الأمراض المزمنة", 42, "medication", 1),
    ("كونكور 5 مجم - 30 قرص", "Concor 5", "أقراص", "الأمراض المزمنة", 88, "medication", 1),
    ("نورفاسك 5 مجم - 30 قرص", "Norvasc 5", "أقراص", "الأمراض المزمنة", 95, "medication", 1),
    ("أتورفاستاتين 20 مجم - 30 قرص", "Atorvastatin 20", "أقراص", "الأمراض المزمنة", 120, "medication", 1),
    ("كونكور بلس - 30 قرص", "Concor Plus", "أقراص", "الأمراض المزمنة", 110, "medication", 1),
    ("فنتولين بخاخ - 200 جرعة", "Ventolin Inhaler", "بخاخ", "الجهاز التنفسي", 58, "air", 0),
    ("فنتولين محلول للنيبولايزر - 20 مل", "Ventolin Solution", "محلول", "الجهاز التنفسي", 44, "air", 1),
    ("كوفكس شراب طارد للبلغم - 120 مل", "Cofex Syrup", "شراب", "الجهاز التنفسي", 18.5, "water_drop", 0),
    ("بروسبان شراب - 100 مل", "Prospan", "شراب", "الجهاز التنفسي", 95, "water_drop", 0),
    ("أنتينال - 20 كبسولة", "Antinal", "كبسولات", "الجهاز الهضمي", 30, "medication", 0),
    ("أوميبرازول 40 مجم - 14 كبسولة", "Omeprazole 40", "كبسولات", "الجهاز الهضمي", 54, "medication", 1),
    ("نيكسيوم 40 مجم - 14 قرص", "Nexium 40", "أقراص", "الجهاز الهضمي", 190, "medication", 1),
    ("ديجيتال ترمومتر رقمي", "Digital Thermometer", "جهاز", "أخرى", 85, "thermostat", 0),
    ("كمامات طبية 3 طبقات - 50 حبة", "Medical Masks", "مستلزمات", "أخرى", 25.5, "medical_mask", 0),
    ("شاش معقم - 10 قطع", "Sterile Gauze", "مستلزمات", "أخرى", 12, "healing", 0),
    ("معقم يدين 250 مل", "Hand Sanitizer", "محلول", "أخرى", 22, "sanitizer", 0),
    ("جهاز قياس ضغط ديجيتال", "BP Monitor", "جهاز", "أخرى", 650, "monitor_heart", 0),
    ("جهاز قياس سكر + 25 شريط", "Glucometer", "جهاز", "أخرى", 420, "glucose", 0),
    ("دواء نادر - ريميكاد 100 مجم", "Remicade 100", "حقن", "الأمراض المزمنة", 6200, "vaccines", 1),
    ("دواء نادر - هيوميرا 40 مجم", "Humira 40", "حقن", "الأمراض المزمنة", 9800, "vaccines", 1),
    ("بيبي ميلك نان 1 - 400 جم", "NAN 1", "ألبان أطفال", "أخرى", 235, "child_care", 0),
    ("أومنيسيف شراب - 60 مل", "Omnicef Syrup", "شراب", "المضادات الحيوية", 72, "water_drop", 1),
    ("بروفين شراب للأطفال - 100 مل", "Brufen Kids", "شراب", "المسكنات", 34, "water_drop", 0),
]

# (اسم، المحافظة، المنطقة، lat، lng)
AREAS = {
    "القاهرة": [
        ("المعادي", 29.9602, 31.2569), ("مدينة نصر", 30.0561, 31.3301),
        ("مصر الجديدة", 30.0910, 31.3225), ("التجمع الخامس", 30.0074, 31.4913),
        ("وسط البلد", 30.0444, 31.2357), ("شبرا", 30.0819, 31.2447),
    ],
    "الجيزة": [
        ("الدقي", 30.0384, 31.2118), ("المهندسين", 30.0561, 31.2006),
        ("الهرم", 29.9870, 31.1613), ("فيصل", 29.9993, 31.1500),
        ("6 أكتوبر", 29.9285, 30.9188),
    ],
    "الإسكندرية": [
        ("سموحة", 31.2156, 29.9427), ("لوران", 31.2379, 29.9630),
        ("المنتزه", 31.2800, 30.0150), ("سيدي جابر", 31.2205, 29.9440),
    ],
}

PHARMACIES = [
    # (name, pharmacist, city, area, offset_lat, offset_lng, status)
    ("صيدلية العزبي - فرع المعادي", "د. أحمد محمود", "القاهرة", "المعادي", 0.004, 0.003, "active"),
    ("صيدلية الشفاء المركزية", "د. منى سعيد", "القاهرة", "مدينة نصر", -0.003, 0.004, "active"),
    ("صيدليات مصر - مصر الجديدة", "د. كريم فؤاد", "القاهرة", "مصر الجديدة", 0.002, -0.004, "active"),
    ("صيدلية النهدي", "د. هالة عادل", "القاهرة", "التجمع الخامس", 0.005, 0.002, "active"),
    ("صيدلية رشدي - الدقي", "د. طارق رشدي", "الجيزة", "الدقي", 0.001, 0.002, "active"),
    ("صيدلية 19011 - المهندسين", "د. سارة يوسف", "الجيزة", "المهندسين", -0.004, 0.001, "active"),
    ("صيدلية الأمل - الهرم", "د. عمر حسن", "الجيزة", "الهرم", 0.003, -0.002, "active"),
    ("صيدلية سيف - سموحة", "د. دينا فاروق", "الإسكندرية", "سموحة", 0.002, 0.003, "active"),
    ("صيدلية علي وعلي - لوران", "د. ياسر علي", "الإسكندرية", "لوران", -0.002, -0.001, "inactive"),
    ("صيدلية الشفاء - المعادي", "د. ليلى مراد", "القاهرة", "المعادي", -0.006, -0.004, "pending"),
    ("صيدلية الدواء بلس - الهرم", "د. هشام جمال", "الجيزة", "الهرم", 0.006, 0.005, "pending"),
    ("مركز العناية الطبية - سموحة", "د. نادر سليم", "الإسكندرية", "سموحة", -0.005, 0.004, "pending"),
]

CUSTOMER_NAMES = [
    "أحمد محمد", "سارة علي حسن", "محمد إبراهيم كمال", "منى عبد العزيز", "ياسين مصطفى",
    "خالد علي", "ليلى يوسف", "كريم مجدي", "نور الهدى أحمد", "عمر فاروق", "هدى سمير",
    "مصطفى حسام", "رنا طارق", "يوسف عادل", "آية محمود", "حسن الشريف", "دينا صلاح",
    "إسلام رمضان", "مريم خالد", "عبدالله سعيد", "فاطمة الزهراء", "طارق زكريا",
]
DRIVERS = [("أحمد علي", "01011112222"), ("محمد فؤاد", "01022223333"), ("سامي خالد", "01033334444")]


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def seed_demo(conn):
    rnd = random.Random(2026)
    now = datetime.now(timezone.utc)
    ts = now_iso()

    def add_user(role, name, email, phone, pw, active=1, city=None, created=None):
        cur = conn.execute(
            "INSERT INTO users(role,name,email,phone,password_hash,active,city,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (role, name, email, phone, generate_password_hash(pw), active, city, created or ts),
        )
        return cur.lastrowid

    add_user("admin", "أحمد علي", "admin@healup.com", "01000000000", "Admin@123")

    # الأدوية
    for m in MEDICINES:
        conn.execute(
            "INSERT INTO medicines(name_ar,name_en,form,category,price,icon,needs_prescription) VALUES(?,?,?,?,?,?,?)", m
        )
    med_ids = [r[0] for r in conn.execute("SELECT id FROM medicines")]
    rare = {r["name_en"]: r["id"] for r in conn.execute("SELECT id,name_en FROM medicines")}

    # الصيدليات
    area_xy = {(c, a): (la, ln) for c, lst in AREAS.items() for a, la, ln in lst}
    pharm_ids = []
    for i, (name, doc, city, area, dlat, dlng, status) in enumerate(PHARMACIES, start=1):
        la, ln = area_xy[(city, area)]
        uid = add_user("pharmacy", doc, f"pharmacy{i}@healup.com", f"0110{i:07d}", "Pharma@123",
                       1, city, _iso(now - timedelta(days=rnd.randint(30, 400))))
        cur = conn.execute(
            """INSERT INTO pharmacies(user_id,name,pharmacist,license,phone,emergency_phone,city,area,address,lat,lng,status,created_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (uid, name, doc, f"LIC-{88000 + i * 37}", f"0110{i:07d}", f"02{2000000 + i * 111}", city, area,
             f"شارع رئيسي، {area}", la + dlat, ln + dlng, status, _iso(now - timedelta(days=rnd.randint(10, 400)))),
        )
        pharm_ids.append((cur.lastrowid, status, city))

    # المخزون: كل صيدلية تحصل على جزء من الأدوية، والأدوية النادرة في صيدليات محددة فقط
    rare_names = {"Remicade 100", "Humira 40"}
    for pid, status, city in pharm_ids:
        for mid in med_ids:
            name_en = next(k for k, v in rare.items() if v == mid)
            if name_en in rare_names:
                continue
            if rnd.random() < 0.72:
                base = conn.execute("SELECT price FROM medicines WHERE id=?", (mid,)).fetchone()[0]
                price = round(base * rnd.uniform(0.95, 1.1), 2)
                qty = rnd.choice([0, 0, 3, 8, 15, 25, 40])
                conn.execute("INSERT INTO inventory VALUES(?,?,?,?)", (pid, mid, price, qty))
    # الأدوية النادرة: صيدلية القاهرة (بعيدة عن الإسكندرية) والإسكندرية فقط
    far_alex = [p for p in pharm_ids if p[2] == "الإسكندرية" and p[1] == "active"][0][0]
    conn.execute("INSERT INTO inventory VALUES(?,?,?,?)", (far_alex, rare["Remicade 100"], 6350, 2))
    conn.execute("INSERT INTO inventory VALUES(?,?,?,?)", (pharm_ids[1][0], rare["Humira 40"], 9900, 1))
    # ضمان وجود بانادول وفيتامين سي في أول صيدليتين
    for pid in (pharm_ids[0][0], pharm_ids[1][0]):
        for en in ("Panadol Extra", "Vitamin C 1000", "Cofex Syrup"):
            mid = rare[en]
            base = conn.execute("SELECT price FROM medicines WHERE id=?", (mid,)).fetchone()[0]
            conn.execute("INSERT OR REPLACE INTO inventory VALUES(?,?,?,?)", (pid, mid, base, 30))

    # العملاء
    cust_ids = []
    demo = add_user("customer", "أحمد محمد", "ahmed@example.com", "01012345678", "Test@1234", 1, "القاهرة",
                    _iso(now - timedelta(days=200)))
    conn.execute("UPDATE users SET birth_date='1990-05-15', blood_type='A+' WHERE id=?", (demo,))
    conn.execute("INSERT INTO addresses(user_id,label,kind,city,area,street,lat,lng) VALUES(?,?,?,?,?,?,?,?)",
                 (demo, "المنزل", "home", "القاهرة", "المعادي", "شارع 9، عمارة 12، شقة 4", 29.9602, 31.2569))
    conn.execute("INSERT INTO addresses(user_id,label,kind,city,area,street,lat,lng) VALUES(?,?,?,?,?,?,?,?)",
                 (demo, "العمل", "work", "القاهرة", "مدينة نصر", "الحي السابع، شارع عباس العقاد", 30.0561, 31.3301))
    cust_ids.append(demo)
    cities = list(AREAS.keys())
    for i, nm in enumerate(CUSTOMER_NAMES[1:], start=1):
        city = rnd.choice(cities)
        uid = add_user("customer", nm, f"user{i}@example.com", f"01{rnd.choice([0, 1, 2, 5])}{rnd.randint(10000000, 99999999)}",
                       "Test@1234", 0 if i % 7 == 0 else 1, city, _iso(now - timedelta(days=rnd.randint(5, 600))))
        a = rnd.choice(AREAS[city])
        conn.execute("INSERT INTO addresses(user_id,label,kind,city,area,street,lat,lng) VALUES(?,?,?,?,?,?,?,?)",
                     (uid, "المنزل", "home", city, a[0], "شارع رئيسي، عمارة 5", a[1], a[2]))
        cust_ids.append(uid)

    # كوبونات
    conn.execute("INSERT INTO coupons VALUES('HEAL10','percent',10,1)")
    conn.execute("INSERT INTO coupons VALUES('WELCOME','fixed',20,1)")

    # طلبات تاريخية لملء اللوحات
    active_pharm = [p for p in pharm_ids if p[1] == "active"]
    vat = float(DEFAULT_SETTINGS["vat_percent"]) / 100
    pay_methods = ["cash", "card", "instapay", "fawry"]
    for n in range(90):
        cid = rnd.choice(cust_ids)
        pid, _, pcity = rnd.choice(active_pharm)
        inv = conn.execute("SELECT i.medicine_id, i.price, m.name_ar FROM inventory i JOIN medicines m ON m.id=i.medicine_id "
                           "WHERE i.pharmacy_id=? AND i.qty>0 ORDER BY RANDOM() LIMIT ?", (pid, rnd.randint(1, 3))).fetchall()
        if not inv:
            continue
        created = now - timedelta(days=rnd.randint(0, 29), hours=rnd.randint(0, 20), minutes=rnd.randint(0, 59))
        if n < 6:   # بعض الطلبات حديثة لتظهر في الطلبات الجديدة/الحالية
            created = now - timedelta(minutes=rnd.randint(2, 50))
            status = ["pending", "pending", "pending", "confirmed", "preparing", "out_for_delivery"][n]
        else:
            status = rnd.choices(["delivered", "cancelled", "preparing", "out_for_delivery", "pending"],
                                 [78, 8, 4, 4, 6])[0]
            if status != "delivered" and created < now - timedelta(days=2):
                status = "delivered"
        sub = 0
        items = []
        for r in inv:
            q = rnd.randint(1, 3)
            sub += r["price"] * q
            items.append((r["medicine_id"], r["name_ar"], q, r["price"]))
        fee = 0 if sub >= 200 else 15
        v = round(sub * vat, 2)
        total = round(sub + fee + v, 2)
        a = rnd.choice(AREAS[pcity])
        method = rnd.choice(pay_methods)
        pay_status = "paid" if (method != "cash" or status == "delivered") and status != "cancelled" else "unpaid"
        drv = rnd.choice(DRIVERS) if status in ("out_for_delivery", "delivered") else (None, None)
        cur = conn.execute(
            """INSERT INTO orders(customer_id,pharmacy_id,status,delivery_type,city,area,address,lat,lng,recipient_name,recipient_phone,
               payment_method,payment_status,subtotal,delivery_fee,discount,vat,total,driver_name,driver_phone,urgent,created_at,updated_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (cid, pid, status, "delivery", pcity, a[0], "شارع رئيسي، عمارة 5", a[1], a[2],
             conn.execute("SELECT name FROM users WHERE id=?", (cid,)).fetchone()[0], "01012345678",
             method, pay_status, round(sub, 2), fee, 0, v, total, drv[0], drv[1], 1 if rnd.random() < 0.15 else 0,
             _iso(created), _iso(created + timedelta(minutes=rnd.randint(20, 90)))),
        )
        oid = cur.lastrowid
        for it in items:
            conn.execute("INSERT INTO order_items(order_id,medicine_id,name,qty,unit_price,stock_reserved) VALUES(?,?,?,?,?,0)",
                         (oid, *it))
        flow = {"pending": ["pending"], "confirmed": ["pending", "confirmed"],
                "preparing": ["pending", "confirmed", "preparing"],
                "out_for_delivery": ["pending", "confirmed", "preparing", "out_for_delivery"],
                "delivered": ["pending", "confirmed", "preparing", "out_for_delivery", "delivered"],
                "cancelled": ["pending", "cancelled"]}[status]
        for k, st in enumerate(flow):
            conn.execute("INSERT INTO order_events(order_id,status,at) VALUES(?,?,?)",
                         (oid, st, _iso(created + timedelta(minutes=k * rnd.randint(4, 12)))))
    conn.commit()
