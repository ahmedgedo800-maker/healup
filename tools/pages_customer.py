from bs4 import BeautifulSoup
from build import page, T, must


def frag(html):
    return BeautifulSoup(html, "lxml").body.find()


def root_main(soup):
    m = must(soup.find("main"), "main")
    m.clear()
    r = soup.new_tag("div", id="root")
    m.append(r)
    return m


def new_body(soup, html):
    """يستبدل محتوى body بالكامل (للصفحات الجديدة مثل الفاتورة والصفحات التعريفية)."""
    soup.body.clear()
    for k in list(soup.body.attrs):
        if k.startswith("data-"):
            continue
        del soup.body[k]
    soup.body["class"] = "bg-background-light text-slate-900 font-display min-h-screen"
    for el in list(BeautifulSoup(html, "lxml").body.children):
        soup.body.append(el)


HEADER = """
<header class="bg-white border-b border-slate-200 sticky top-0 z-30 print:hidden"><div class="max-w-6xl mx-auto px-4 h-16 flex items-center justify-between">
<a href="/home" class="flex items-center gap-2 text-primary font-black text-xl"><span class="material-symbols-outlined">medical_services</span> Healup</a>
<nav class="flex items-center gap-5 text-sm font-bold text-slate-600"><a href="/home">الرئيسية</a><a href="/orders">طلباتي</a><a href="/cart">سلة المشتريات</a><a href="/page/contact">اتصل بنا</a></nav></div></header>"""
FOOTER = """
<footer class="border-t border-slate-200 bg-white mt-12 print:hidden"><div class="max-w-6xl mx-auto px-4 py-6 flex flex-wrap gap-4 justify-between text-sm text-slate-500">
<span>© 2026 Healup. جميع الحقوق محفوظة.</span><div class="flex gap-4"><a href="/page/privacy">سياسة الخصوصية</a><a href="/page/terms">شروط الاستخدام</a><a href="/page/faq">الأسئلة الشائعة</a></div></div></footer>"""


# ------------------------------------------------------------------ الصفحة الرئيسية
@page("healup_1", "index.html", "Healup - ابحث عن دوائك بسهولة", role="public", js="home")
def home(soup):
    inp = must(soup.find("input", placeholder=lambda p: p and "اسم الدواء" in p), "search input")
    inp["id"] = "q"; inp["autocomplete"] = "off"
    box = inp.parent.parent.parent
    box["id"] = "search-box"
    sel = inp.parent.parent.find("select")
    sel["id"] = "city"
    sel.parent.parent.find_all("button")[-1]["id"] = "go"
    sel.parent.parent.find_all("button")[-1]["type"] = "button"
    # زر استخدام موقعي + قائمة الاقتراحات
    box.append(frag('<div class="px-4 pb-2 flex items-center justify-between text-sm"><button type="button" id="geo" class="text-primary font-bold flex items-center gap-1"><span class="material-symbols-outlined text-base">my_location</span> استخدم موقعي الحالي</button><span id="geo-status" class="text-slate-500"></span></div>'))
    box.append(frag('<div id="suggest" class="hidden text-right border-t border-slate-100"></div>'))
    for b in soup.find_all("button"):
        t = b.get_text(" ", strip=True)
        if "رفع الروشتة" in t or "رفع الوصفة" in t:
            b["id"] = "rx-btn"; b["type"] = "button"
        elif "ابدأ البحث" in t:
            b["id"] = "cta"
        elif t == "اشترك":
            b["id"] = "nl-btn"
    nl = soup.find("input", type="email")
    if nl:
        nl["id"] = "nl-email"
    for sec in soup.find_all(string=lambda s: s and "كيف يعمل" in s):
        h = sec.parent
        if h.name in ("h2", "h3"):
            sec_el = h.find_parent("section")
            if sec_el:
                sec_el["id"] = "how"
            break
    soup.body.append(frag('<input type="file" id="rx-file" accept="image/*,.pdf" class="hidden">'))


# ------------------------------------------------------------------ نتائج البحث (جديدة)
@page("_16", "search.html", "Healup - نتائج البحث", role="public", js="search")
def search(soup):
    new_body(soup, HEADER + """
<main class="max-w-5xl mx-auto px-4 py-8">
 <h1 class="text-2xl font-black mb-1">البحث عن دواء</h1>
 <p class="text-slate-500 mb-5">نعرض لك الصيدليات الأقرب أولاً، ولو الدواء مش متوفر قريب منك بنوسّع البحث للصيدليات الأبعد.</p>
 <form id="sform" class="bg-white rounded-2xl border border-slate-200 shadow-sm p-4 grid gap-3 md:grid-cols-12">
  <input id="q" name="q" placeholder="اسم الدواء (مثال: بانادول)" class="md:col-span-4 rounded-xl border border-slate-300 px-4 py-3" autocomplete="off">
  <select id="city" class="md:col-span-3 rounded-xl border border-slate-300 px-3 py-3"></select>
  <select id="area" class="md:col-span-3 rounded-xl border border-slate-300 px-3 py-3"></select>
  <button type="submit" class="md:col-span-2 bg-primary text-white rounded-xl font-bold py-3">بحث</button>
  <div class="md:col-span-12 flex items-center gap-3 text-sm"><button type="button" id="geo" class="text-primary font-bold flex items-center gap-1"><span class="material-symbols-outlined text-base">my_location</span> استخدم موقعي الحالي</button><span id="geo-status" class="text-slate-500"></span></div>
 </form>
 <div id="results" class="mt-6 space-y-5"></div>
</main>""" + FOOTER)


# ------------------------------------------------------------------ السلة
@page("_6", "cart.html", "Healup - سلة المشتريات", role="customer", auth=True, js="cart")
def cart(soup):
    items = must(soup.find("div", class_="space-y-4"), "cart items")
    items["id"] = "cart-items"; items.clear()
    must(soup.find("span", class_=lambda c: c and "bg-primary/10" in c and "rounded-full" in c), "count")["id"] = "cart-count"
    for b in soup.find_all("button"):
        if "إضافة دواء آخر" in b.get_text():
            b["id"] = "add-more"
    summ = must([h for h in soup.find_all("h3") if "ملخص الطلب" in h.get_text()][0], "summary").parent
    summ["id"] = "cart-summary"; summ.clear()
    for sp in soup.find_all("span", class_=lambda c: c and "text-xl" in c and "text-primary" in c):
        if "ج.م" in sp.get_text():
            sp["id"] = "m-total"
    for b in soup.find_all("button"):
        if b.get_text(strip=True) == "إتمام الطلب":
            b["id"] = "m-checkout"


# ------------------------------------------------------------------ الدفع
@page("healup_3", "checkout.html", "Healup - إتمام الطلب", role="customer", auth=True, js="checkout")
def checkout(soup):
    for r, v in zip(soup.find_all("input", attrs={"name": "shipping_type"}), ["delivery", "pickup"]):
        r["value"] = v
    for r, v in zip(soup.find_all("input", attrs={"name": "payment"}), ["card", "cash", "instapay", "fawry"]):
        r["value"] = v
    grid = must(soup.find("label", string=lambda s: s and "المدينة" in s), "city label").parent.parent
    grid["id"] = "addr-grid"
    grid.clear()
    cls = "w-full rounded-lg border border-slate-200 px-3 py-2.5"
    grid.append(frag(f"""<div id="addr-fields" class="contents">
<div class="flex flex-col gap-2 md:col-span-2"><label class="text-sm font-medium">عنوان محفوظ</label><select id="saved-addr" class="{cls}"><option value="">إدخال عنوان جديد</option></select></div>
<div class="flex flex-col gap-2"><label class="text-sm font-medium">المحافظة</label><select id="f-city" class="{cls}"></select></div>
<div class="flex flex-col gap-2"><label class="text-sm font-medium">المنطقة / الحي</label><select id="f-area" class="{cls}"></select></div>
<div class="flex flex-col gap-2 md:col-span-2"><label class="text-sm font-medium">عنوان الشارع ورقم العقار</label><input id="f-street" type="text" placeholder="اسم الشارع، رقم العمارة، رقم الشقة" class="{cls}"></div></div>"""))
    grid.append(frag(f"""<div class="flex flex-col gap-2"><label class="text-sm font-medium">اسم المستلم</label><input id="f-name" type="text" class="{cls}"></div>"""))
    grid.append(frag(f"""<div class="flex flex-col gap-2"><label class="text-sm font-medium">رقم هاتف المستلم</label><input id="f-phone" type="tel" placeholder="01X XXXX XXXX" class="{cls}"></div>"""))
    grid.append(frag(f"""<div class="flex flex-col gap-2 md:col-span-2"><label class="text-sm font-medium">ملاحظات للصيدلية (اختياري)</label><input id="f-notes" type="text" maxlength="300" class="{cls}"></div>"""))
    grid.append(frag(f"""<div id="rx-box" class="hidden md:col-span-2 bg-amber-50 border border-amber-200 rounded-lg p-4"><p class="text-sm font-bold text-amber-800 mb-2">سلتك تحتوي على دواء يتطلب وصفة طبية — ارفع صورة الوصفة (PNG / JPG / PDF)</p><input id="rx-file" type="file" accept="image/*,.pdf" class="text-sm"><p id="rx-status" class="text-xs text-slate-600 mt-2"></p></div>"""))
    # ملخص
    item = must(soup.find("div", class_=lambda c: c and "w-16" in c and "h-16" in c), "item").parent
    item["id"] = "sum-items"
    rows = must(soup.find("span", string=lambda s: s and "المجموع الفرعي" in s), "rows").parent.parent
    rows["id"] = "sum-rows"
    for b in soup.find_all("button"):
        if "تأكيد الطلب" in b.get_text():
            b["id"] = "confirm-btn"; b["type"] = "button"


# ------------------------------------------------------------------ تم الطلب
@page("._2", "order-success.html", "Healup - تم استلام طلبك", role="customer", auth=True, js="success")
def success(soup):
    root_main(soup)


# ------------------------------------------------------------------ طلباتي
@page("_16", "orders.html", "Healup - طلباتي", role="customer", auth=True, js="orders")
def orders(soup):
    tabs = must(soup.find("div", class_="whitespace-nowrap"), "tabs")
    tabs["id"] = "tabs"; tabs.clear()
    g = must(soup.find("div", class_="grid gap-4"), "grid")
    g["id"] = "orders-list"; g.clear()


@page("_18", "order-details.html", "Healup - تفاصيل الطلب", role="customer", auth=True, js="order")
def order_details(soup):
    root_main(soup)


@page("._1", "order-track.html", "Healup - تتبع الطلب", role="customer", auth=True, js="track")
def track(soup):
    root_main(soup)


@page("_19", "profile.html", "Healup - الملف الشخصي", role="customer", auth=True, js="profile")
def profile(soup):
    root_main(soup)


# ------------------------------------------------------------------ الفاتورة + صفحات تعريفية
@page("_16", "invoice.html", "Healup - فاتورة", role="customer", auth=True, js="invoice")
def invoice(soup):
    new_body(soup, '<main class="max-w-3xl mx-auto px-4 py-8"><div id="root"></div></main>')


@page("_16", "info.html", "Healup", role="public", js="info")
def info(soup):
    new_body(soup, HEADER + '<main class="max-w-3xl mx-auto px-4 py-10"><article id="root" class="bg-white rounded-2xl border border-slate-200 p-8"></article></main>' + FOOTER)


@page("_16", "404.html", "Healup - الصفحة غير موجودة", role="public", js="info")
def notfound(soup):
    new_body(soup, HEADER + '<main class="max-w-xl mx-auto px-4 py-24 text-center"><span class="material-symbols-outlined text-7xl text-slate-300">search_off</span><h1 class="text-3xl font-black mt-4">الصفحة غير موجودة</h1><p class="text-slate-500 mt-2">الرابط الذي طلبته غير صحيح أو تم نقله.</p><a href="/" class="inline-block mt-6 bg-primary text-white font-bold px-6 py-3 rounded-xl">العودة للرئيسية</a></main>')
    soup.body["data-page"] = "404"


# ------------------------------------------------------------------ صفحة اختيار الحساب (أول صفحة)
@page("_16", "choose.html", "Healup - اختر نوع حسابك", role="public", js="choose")
def choose(soup):
    card = "bg-white rounded-3xl border border-slate-200 shadow-sm p-8 flex flex-col items-center text-center hover:shadow-xl hover:-translate-y-1 transition"
    btn1 = "block w-full bg-primary text-white font-bold py-3 rounded-xl hover:opacity-90"
    btn2 = "block w-full bg-white border border-primary text-primary font-bold py-3 rounded-xl hover:bg-primary/5"
    new_body(soup, f"""
<main class="min-h-screen flex flex-col items-center justify-center px-4 py-10">
 <div class="flex items-center gap-2 text-primary font-black text-3xl mb-2"><span class="material-symbols-outlined text-4xl">medical_services</span> Healup</div>
 <h1 class="text-3xl md:text-4xl font-black text-slate-900 mt-4">مرحباً بك في Healup</h1>
 <p class="text-slate-500 mt-2 mb-6 text-center">اختر نوع حسابك للمتابعة</p>
 <div id="resume" class="hidden mb-6 w-full max-w-3xl bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3"></div>
 <div class="grid md:grid-cols-3 gap-6 w-full max-w-5xl">
  <section class="{card}"><div class="w-20 h-20 rounded-2xl bg-primary/10 text-primary flex items-center justify-center mb-5"><span class="material-symbols-outlined text-5xl">person</span></div>
   <h2 class="text-xl font-black mb-2">عميل</h2><p class="text-sm text-slate-500 mb-6 flex-1">ابحث عن دوائك في أقرب صيدلية واطلبه ويوصلك لحد البيت.</p>
   <div class="w-full space-y-3"><a href="/login" class="{btn1}">تسجيل الدخول</a><a href="/register" class="{btn2}">إنشاء حساب جديد</a><a href="/home" class="block text-sm text-slate-500 hover:text-primary pt-1">أو تصفّح كزائر</a></div></section>
  <section class="{card}"><div class="w-20 h-20 rounded-2xl bg-emerald-50 text-emerald-600 flex items-center justify-center mb-5"><span class="material-symbols-outlined text-5xl">local_pharmacy</span></div>
   <h2 class="text-xl font-black mb-2">صيدلية</h2><p class="text-sm text-slate-500 mb-6 flex-1">استقبل الطلبات، أكّد توفر الأدوية، وأدِر مخزونك ومبيعاتك.</p>
   <div class="w-full space-y-3"><a href="/pharmacy/login" class="{btn1}">تسجيل الدخول</a><a href="/pharmacy/register" class="{btn2}">تسجيل صيدلية جديدة</a></div></section>
  <section class="{card}"><div class="w-20 h-20 rounded-2xl bg-indigo-50 text-indigo-600 flex items-center justify-center mb-5"><span class="material-symbols-outlined text-5xl">admin_panel_settings</span></div>
   <h2 class="text-xl font-black mb-2">مدير النظام</h2><p class="text-sm text-slate-500 mb-6 flex-1">إدارة الصيدليات والمرضى والطلبات والتقارير المالية.</p>
   <div class="w-full space-y-3"><a href="/admin/login" class="{btn1}">تسجيل الدخول</a></div></section>
 </div>
 <p class="text-xs text-slate-400 mt-10">© 2026 Healup</p>
</main>""")
