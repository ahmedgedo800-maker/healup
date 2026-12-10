from build import page, T, must


def name_inputs(form, names):
    fields = [i for i in form.find_all(["input", "select", "textarea"]) if i.get("type") not in ("radio",)]
    for el, n in zip(fields, names):
        el["name"] = n
    return fields


def set_href(soup, text, href):
    for a in soup.find_all("a"):
        if text in a.get_text():
            a["href"] = href


def after_form_link(soup, form, html_text):
    from bs4 import BeautifulSoup
    frag = BeautifulSoup(html_text, "lxml").body.find()
    form.insert_after(frag)


@page("_23", "login.html", "Healup - تسجيل الدخول", js="auth")
def login(soup):
    f = soup.find("form")
    name_inputs(f, ["identifier", "password", "remember"])
    set_href(soup, "نسيت كلمة المرور", "/forgot-password")
    set_href(soup, "إنشاء حساب جديد", "/register")
    after_form_link(soup, f, '<p class="text-center text-sm text-slate-500 mt-4">هل تدير صيدلية؟ <a class="text-primary font-bold hover:underline" href="/pharmacy/login">دخول الصيدليات</a></p>')


@page("_1", "pharmacy-login.html", "Healup - تسجيل دخول الصيدلية", js="auth")
def pharmacy_login(soup):
    f = soup.find("form")
    name_inputs(f, ["identifier", "password", "remember"])
    set_href(soup, "نسيت كلمة المرور", "/forgot-password")
    set_href(soup, "سجل كصيدلية جديدة", "/pharmacy/register")


@page("_5", "admin-login.html", "Healup Admin - تسجيل دخول الإدارة", js="auth")
def admin_login(soup):
    f = soup.find("form")
    name_inputs(f, ["identifier", "password", "remember"])


@page("_3", "register.html", "Healup - إنشاء حساب جديد", js="auth")
def register(soup):
    f = soup.find("form")
    for i in f.find_all("input"):
        if i.get("id") == "full-name":
            i["name"] = "name"
    ph = f.find("input", id="phone")
    ph["placeholder"] = "01X XXXX XXXX"
    set_href(soup, "تسجيل الدخول", "/login")
    set_href(soup, "شروط الاستخدام", "/page/terms")
    set_href(soup, "سياسة الخصوصية", "/page/privacy")
    set_href(soup, "الرئيسية", "/home")
    set_href(soup, "خدماتنا", "/page/services")


@page("_4", "pharmacy-register.html", "Healup | تسجيل الصيدلية", js="auth")
def pharmacy_register(soup):
    f = soup.find("form")
    fields = f.find_all(["input", "select"])
    for el, n in zip(fields, ["pharmacy_name", "pharmacist", "license", "email", "phone", "password", "confirm_password", "city", "area"]):
        el["name"] = n
    p = must(T(soup, "انقر لتحديد موقع الصيدلية"), "map text")
    p["id"] = "loc-status"
    box = p.parent.parent.parent
    box["id"] = "loc-pick"
    box["style"] = (box.get("style") or "") + ";cursor:pointer"
    box["role"] = "button"
    set_href(soup, "سجل دخولك هنا", "/pharmacy/login")
    set_href(soup, "الشروط والأحكام", "/page/terms")
    set_href(soup, "سياسة الخصوصية", "/page/privacy")


@page("_2", "forgot-password.html", "Healup - نسيت كلمة المرور", js="auth")
def forgot(soup):
    f = soup.find("form")
    f.find("input")["name"] = "identifier"


@page("_8", "verify-otp.html", "Healup - التحقق من الرمز", js="auth")
def otp(soup):
    for i, inp in enumerate(soup.find_all("input")):
        inp["maxlength"] = "1"; inp["inputmode"] = "numeric"; inp["data-otp"] = str(i)
        inp["type"] = "text"
    btns = soup.find_all("button")
    btns[0]["id"] = "verify-btn"; btns[0]["type"] = "button"
    btns[1]["id"] = "resend-btn"; btns[1]["type"] = "button"
    t = must(T(soup, "يمكنك طلب كود جديد خلال"), "timer")
    t["id"] = "timer"
    # مكان لعرض كود التجربة
    from bs4 import BeautifulSoup
    note = BeautifulSoup('<div id="dev-note" class="hidden mt-4 text-center text-xs bg-amber-50 text-amber-700 border border-amber-200 rounded-lg p-3"></div>', "lxml").body.find()
    btns[0].insert_before(note)


@page("healup_4", "reset-password.html", "Healup - إعادة تعيين كلمة المرور", js="auth")
def reset(soup):
    f = soup.find("form")
    f.find_all("input")[0]["name"] = "password"
    f.find_all("input")[1]["name"] = "confirm_password"
    set_href(soup, "العودة لتسجيل الدخول", "/login")
    for li in soup.find_all("li"):
        for s in li.find_all(string=lambda t: t and "أرقام ورموز خاصة" in t):
            s.replace_with(s.replace("أرقام ورموز خاصة", "حروف وأرقام"))
