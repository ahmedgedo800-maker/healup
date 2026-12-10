# Healup — Medicine Search & Delivery Platform

> 🇪🇬 النسخة العربية: [README.ar.md](README.ar.md)

**Healup** is a web platform that connects **customers** with **pharmacies**. A customer searches for a medicine and sees the nearest pharmacies that have it in stock. If it isn't available nearby, the search automatically widens to farther pharmacies. The customer then orders it and gets it delivered to their door (or picks it up at the pharmacy).

---

## 1) Project Idea

### The problem
Finding a scarce or rare medicine usually means calling many pharmacies one by one, then arranging delivery yourself.

### The solution
| Step | What happens |
|---|---|
| 1. Search | The customer types a medicine name and sets their location (GPS or governorate/district). |
| 2. Results | Pharmacies that stock the medicine are listed with price and quantity, **sorted nearest to farthest** and grouped as near (≤ 5 km) / medium (≤ 15 km) / far. |
| 3. Order | The customer adds it to the cart, pays (delivery or pickup), and uploads a prescription if the medicine requires one. |
| 4. Pharmacy confirmation | The pharmacy receives the order and presses **"Available"** (stock is reserved) or **"Unavailable"**. |
| 5. Automatic re-routing | On "Unavailable", the system **re-routes the order to the nearest other pharmacy** that has every item, and notifies the customer. |
| 6. Fulfilment | The pharmacy prepares the order → out for delivery (with driver details) → delivered. The customer tracks every stage. |

### Three account types
- **Customer** — search, cart, coupons, checkout, order tracking, cancellation, re-order, invoices, saved addresses.
- **Pharmacy** — receive orders, confirm availability, prepare and deliver, manage inventory and prices, sales analytics, location and profile settings.
- **Admin** — approve or reject new pharmacies, manage pharmacies / patients / orders, financial reports with CSV export, configure fees and taxes.

---

## 2) Languages & Tools

### Languages
| Language | Used for |
|---|---|
| **Python 3** | Backend: server, REST API, business logic |
| **JavaScript (ES6)** | Page interactivity and API integration (vanilla JS, no framework) |
| **HTML5** | Page structure (Arabic, RTL) |
| **CSS** (via Tailwind) | Styling |
| **SQL (SQLite)** | Database |

### Backend
| Tool | Role |
|---|---|
| **Flask** | Web framework and API (Blueprints split the routes by user type) |
| **Werkzeug** | Password hashing and server utilities |
| **itsdangerous** | Signed auth tokens and password-reset tokens |
| **SQLite** (`sqlite3`, built into Python) | Database — a single file, nothing to install |
| **tzdata / zoneinfo** | Cairo time zone for daily grouping in reports |

### Frontend
| Tool | Role |
|---|---|
| **Tailwind CSS** (CDN) | Styling |
| **Google Fonts — Public Sans** | Typeface |
| **Material Symbols** | Icons |
| **Fetch API** | Calling the backend |
| **Geolocation API** | Locating customers and pharmacies |

### Development & testing
| Tool | Role |
|---|---|
| **Google Stitch** | Original source of the page designs (static HTML) |
| **BeautifulSoup + lxml** | `tools/build.py` turns the Stitch designs into pages wired to the API |
| **Playwright + Chromium** | Real-browser end-to-end tests (full flows + dead-button scan) |

---

## 3) Architecture

```
Browser (HTML + JS)  ──Fetch/JSON──▶  Flask API  ──SQL──▶  SQLite
        ▲                                │
        └──── static HTML pages ◀────────┘
```
- Every page is static HTML; its JavaScript fetches data from `/api/...` and renders it.
- **Authentication:** a signed token sent as `Authorization: Bearer ...`. Every protected route is role-checked (customer / pharmacy / admin).
- The root `/` shows the account chooser; the search home page lives at `/home`.

### Folder structure
```
healup/
├─ run.py                  entry point
├─ requirements.txt        dependencies (Flask + tzdata)
├─ backend/                server
│  ├─ __init__.py          app factory and page routing
│  ├─ config.py            page URL map
│  ├─ database.py          schema + demo seed data
│  ├─ core.py              auth, pricing, order logic and re-routing
│  └─ routes/
│     ├─ public.py         login/register/password reset, search, uploads, notifications
│     ├─ customer.py       profile, addresses, cart, orders
│     ├─ pharmacy.py       dashboard, orders, inventory, analytics
│     └─ admin.py          dashboard, pharmacies, patients, orders, finance, settings
├─ frontend/
│  ├─ pages/               ready-made HTML pages (34)
│  └─ static/js/           app.js (shared library) + pages/ (per-page scripts)
├─ instance/               auto-created: healup.db database + uploaded prescriptions
├─ design_source/          original Stitch designs
├─ tools/                  build.py regenerates the pages from the designs
└─ tests/                  API tests and browser tests
```

### Database (SQLite — 15 tables)
| Group | Tables |
|---|---|
| Users | `users`, `pharmacies`, `addresses` |
| Catalog | `medicines`, `inventory` (price and quantity of each medicine per pharmacy) |
| Orders | `orders`, `order_items`, `order_events` (status history), `cart_items`, `cart_meta`, `coupons` |
| System | `otps`, `notifications`, `settings`, `newsletter` |

### Order lifecycle
```
Pending ──available──▶ Confirmed ──▶ Preparing ──▶ Out for delivery / Ready for pickup ──▶ Delivered
   │ unavailable
   └──▶ re-routed to the nearest other pharmacy … or "Unavailable" if no alternative exists
(The customer can cancel before the order goes out for delivery; reserved stock is returned.)
```

### Pages (34)
- **Public:** account chooser `/`, search home `/home`, results `/search`, info pages `/page/...`
- **Accounts:** `/login` `/register` `/forgot-password` `/verify-otp` `/reset-password`
- **Customer:** `/cart` `/checkout` `/order-success` `/orders` `/order` `/orders/track` `/invoice` `/profile`
- **Pharmacy:** `/pharmacy/login` `/pharmacy/register` `/pharmacy` `/pharmacy/new-orders` `/pharmacy/current-orders` `/pharmacy/completed` `/pharmacy/analytics` `/pharmacy/inventory` `/pharmacy/settings`
- **Admin:** `/admin/login` `/admin` `/admin/pharmacies` `/admin/patients` `/admin/orders` `/admin/finance` `/admin/settings`

### API (~58 endpoints)
All JSON, under `/api`:
`/auth/*` (register, login, OTP, change password) · `/search` · `/cart/*` · `/orders/*` · `/me/*` · `/pharmacy/*` · `/admin/*` · `/notifications` · `/uploads`

---

## 4) Security Measures
- Passwords are hashed, never stored in plain text.
- Signed, time-limited tokens; role-based access; ownership checks (a customer sees only their own orders, a pharmacy only its own).
- Parameterized SQL queries (prevents SQL injection) and output escaping in the UI (prevents XSS).
- Login attempt throttling; "forgot password" responses don't reveal whether an account exists.
- File uploads: images / PDF only, 5 MB max, content signature check; a prescription is visible only to its owner, the fulfilling pharmacy and admins.

---

## 5) Getting Started

```
python -m pip install -r requirements.txt
python run.py
```
Then open **http://localhost:5000** (or run `run.bat` on Windows / `run.sh` on Linux and macOS).
The first run creates the database at `instance/healup.db` with demo data. An internet connection is required to load Tailwind and the fonts.

### Demo accounts
| Role | Login | Password |
|---|---|---|
| Customer | `ahmed@example.com` | `Test@1234` |
| Active pharmacy | `pharmacy1@healup.com` … `pharmacy8@healup.com` | `Pharma@123` |
| Pending pharmacy | `pharmacy10@healup.com` | `Pharma@123` (activate it from the admin dashboard) |
| Admin | `admin@healup.com` | `Admin@123` |

Coupons: `HEAL10` (10% off) and `WELCOME` (20 EGP off).

### Environment variables
| Variable | Purpose |
|---|---|
| `PORT` | Port to listen on (default 5000) |
| `HEALUP_SECRET` | Secret used to sign tokens (auto-generated if unset) |
| `HEALUP_DEV_OTP` | `1` shows the verification code on screen (demo mode) — set to `0` in production |
| `HEALUP_DB` | Custom path for the database file |

---

## 6) Testing
```
python -m pip install playwright && python -m playwright install chromium
python tests/test_api.py               # API checks (~120)
python tests/e2e_flows.py              # full flows in a real browser: customer → pharmacy → admin
python tests/e2e_buttons.py customer   # clicks every button/link to find dead ones (public/customer/pharmacy/admin)
```

---

## 7) Limitations — Before Going Live
- **Payments:** card, InstaPay and Fawry are recorded as payment methods but there is **no real payment gateway**. Integrate one (Paymob, Fawry, …) before handling real money.
- **OTP:** no SMS/email provider is connected; the code is shown on screen in demo mode. Connect a messaging provider and disable `HEALUP_DEV_OTP`.
- **Location:** uses browser GPS or the centre of the chosen district (district coordinates are approximate); there is no interactive map.
- **Data:** medicines, pharmacies and accounts are demo data. Replace them with real data and change all demo passwords.
- **Legal:** the privacy policy, terms and contact details are placeholders. Selling medicines online requires licences (Egyptian Drug Authority / Ministry of Health) and compliance with personal data protection law.
- **Production:** run `gunicorn "run:app"` behind nginx with HTTPS, take regular backups of `instance/`, and move to PostgreSQL as load grows.
- **Localization:** currency is EGP and VAT is 14% (adjustable in admin settings) — review with an accountant.
