from build import page
from shell import std_shell


def mk(src, out, title, active, js):
    @page(src, out, title, role="admin", auth=True, js=js, data={"data-digits": "ar"})
    def _(soup, active=active):
        std_shell(soup, "admin", active)
    return _


mk("._3", "admin-dashboard.html", "Healup Admin - لوحة القيادة", "dash", "admin-dashboard")
mk("_14", "admin-pharmacies.html", "Healup Admin - إدارة الصيدليات", "pharmacies", "admin-pharmacies")
mk("_17", "admin-patients.html", "Healup Admin - إدارة المرضى", "patients", "admin-patients")
mk("_11", "admin-orders.html", "Healup Admin - إدارة الطلبات", "orders", "admin-orders")
mk("_20", "admin-finance.html", "Healup Admin - التقارير المالية", "finance", "admin-finance")
mk("_14", "admin-settings.html", "Healup Admin - الإعدادات", "settings", "admin-settings")
