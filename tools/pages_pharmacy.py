from build import page
from shell import std_shell


def mk(src, out, title, active, js):
    @page(src, out, title, role="pharmacy", auth=True, js=js)
    def _(soup, active=active):
        std_shell(soup, "pharmacy", active)
        soup.body.append(soup.new_tag("script", src="/static/js/pharmacy-common.js"))
    return _


mk("healup_2", "pharmacy-dashboard.html", "Healup - لوحة تحكم الصيدلية", "dash", "pharmacy-dashboard")
mk("_7", "pharmacy-new-orders.html", "Healup - الطلبات الجديدة", "new", "pharmacy-orders")
mk("_9", "pharmacy-current-orders.html", "Healup - الطلبات الحالية", "current", "pharmacy-orders")
mk("_12", "pharmacy-completed.html", "Healup - الطلبات المكتملة", "completed", "pharmacy-orders")
mk("_13", "pharmacy-analytics.html", "Healup - تحليلات الصيدلية", "analytics", "pharmacy-analytics")
mk("_13", "pharmacy-inventory.html", "Healup - المخزون", "inventory", "pharmacy-inventory")
mk("_10", "pharmacy-settings.html", "Healup - إعدادات الصيدلية", "settings", "pharmacy-settings")
