"""قالب موحد للقائمة الجانبية والشريط العلوي لصفحات الصيدلية والإدارة."""
from bs4 import BeautifulSoup

ACT = "flex items-center gap-3 px-3 py-2 rounded-lg bg-primary text-white"
IDLE = "flex items-center gap-3 px-3 py-2 rounded-lg text-slate-600 hover:bg-slate-100"

NAVS = {
    "pharmacy": [("/pharmacy", "dashboard", "الرئيسية", "dash"), ("/pharmacy/new-orders", "pending_actions", "الطلبات الجديدة", "new"),
                 ("/pharmacy/current-orders", "schedule", "الطلبات الحالية", "current"), ("/pharmacy/completed", "check_circle", "الطلبات المكتملة", "completed"),
                 ("/pharmacy/inventory", "inventory_2", "المخزون", "inventory"), ("/pharmacy/analytics", "analytics", "التحليلات", "analytics")],
    "admin": [("/admin", "dashboard", "لوحة القيادة", "dash"), ("/admin/pharmacies", "storefront", "إدارة الصيدليات", "pharmacies"),
              ("/admin/patients", "group", "إدارة المرضى", "patients"), ("/admin/orders", "shopping_cart", "إدارة الطلبات", "orders"),
              ("/admin/finance", "payments", "التقارير المالية", "finance")],
}
SETTINGS = {"pharmacy": "/pharmacy/settings", "admin": "/admin/settings"}
SEARCH_PH = {"pharmacy": "بحث عن مريض أو دواء أو رقم طلب...", "admin": "بحث عن طلبات أو مرضى أو صيدليات..."}


def frag(html):
    return BeautifulSoup(html, "lxml").body.find()


def std_shell(soup, role, active, root_cls="p-8 space-y-6"):
    aside = soup.find("aside")
    kids = [c for c in aside.children if getattr(c, "name", None)]
    logo = kids[0]
    for c in kids[1:]:
        c.decompose()
    items = []
    for href, icon, label, key in NAVS[role]:
        badge = '<span id="nb-new" class="mr-auto bg-red-500 text-white text-[10px] px-1.5 py-0.5 rounded-full" style="display:none"></span>' if (role == "pharmacy" and key == "new") else ""
        items.append(f'<a href="{href}" class="{ACT if key == active else IDLE}"><span class="material-symbols-outlined">{icon}</span><span class="font-medium">{label}</span>{badge}</a>')
    aside.append(frag(f'<nav class="flex-1 px-4 py-4 flex flex-col space-y-1">{"".join(items)}</nav>'))
    aside.append(frag(f'<div class="px-4 py-4 border-t border-slate-100 space-y-1"><a href="{SETTINGS[role]}" class="{ACT if active == "settings" else IDLE}"><span class="material-symbols-outlined">settings</span><span class="font-medium">الإعدادات</span></a>'
                      f'<a href="#" class="{IDLE} text-red-600"><span class="material-symbols-outlined">logout</span><span class="font-medium">تسجيل الخروج</span></a></div>'))
    main = soup.find("main")
    for h in soup.find_all("header"):
        if not h.find_parent("aside"):
            h.decompose()
    for c in [c for c in main.children if getattr(c, "name", None) and c.name != "footer"]:
        c.decompose()
    main.insert(0, frag(f"""<header class="h-16 bg-white border-b border-slate-200 flex items-center justify-between px-8 sticky top-0 z-20">
<div class="relative w-1/3"><span class="material-symbols-outlined absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 text-xl">search</span>
<input id="gsearch" type="text" placeholder="{SEARCH_PH[role]}" class="w-full pr-10 pl-4 py-2 bg-slate-100 border-none rounded-lg text-sm focus:ring-2 focus:ring-primary/20"></div>
<div class="flex items-center gap-4"><button type="button" class="relative p-2 text-slate-500 hover:bg-slate-100 rounded-lg" aria-label="الإشعارات"><span class="material-symbols-outlined">notifications</span><span class="absolute top-2 right-2 w-2 h-2 bg-red-500 rounded-full" style="display:none"></span></button>
<div class="flex items-center gap-3"><div class="text-right"><p id="hdr-name" class="text-sm font-bold"></p><p id="hdr-role" class="text-xs text-slate-500"></p></div>
<div id="hdr-avatar" class="w-10 h-10 rounded-full bg-primary/10 text-primary flex items-center justify-center font-bold"></div></div></div></header>"""))
    main.insert(1, frag(f'<div id="root" class="{root_cls}"></div>'))
    # ضمان وجود محتوى قابل للتمرير بدون تعارض مع تصميم الصفحة الأصلية
    return main.find(id="root")
