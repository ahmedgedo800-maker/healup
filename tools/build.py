"""يحوّل تصميمات Stitch (HTML ثابت) إلى صفحات Healup المرتبطة بالـ API.

الاستخدام:  python tools/build.py design_source
"""
import os, sys, re, importlib
from bs4 import BeautifulSoup

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "frontend", "pages")
REGISTRY = []


def page(src, out, title, role="public", auth=False, js=None, data=None):
    def deco(fn):
        REGISTRY.append(dict(src=src, out=out, title=title, role=role, auth=auth, js=js or out[:-5], data=data or {}, fn=fn))
        return fn
    return deco


def T(soup, text):
    """ابحث عن أقرب عنصر نصه يساوي/يحتوي text."""
    el = soup.find(string=lambda s: s and text in s)
    return el.parent if el else None


def must(x, what):
    if x is None:
        raise SystemExit(f"[build] عنصر غير موجود: {what}")
    return x


def build_all(src_root):
    os.makedirs(OUT, exist_ok=True)
    for spec in REGISTRY:
        path = os.path.join(src_root, spec["src"], "code.html")
        soup = BeautifulSoup(open(path, encoding="utf8").read(), "lxml") if spec["src"] else BeautifulSoup(BLANK, "lxml")
        html = soup.find("html")
        html["lang"], html["dir"] = "ar", "rtl"
        body = soup.body
        body["data-role"], body["data-auth"], body["data-page"] = spec["role"], "1" if spec["auth"] else "0", spec["out"][:-5]
        for k, v in spec["data"].items():
            body[k] = v
        if soup.title:
            soup.title.string = spec["title"]
        else:
            t = soup.new_tag("title"); t.string = spec["title"]; soup.head.append(t)
        spec["fn"](soup)
        if spec["out"] != "choose.html":
            for a in soup.find_all("a", href="/"):
                a["href"] = "/home"
        # أزرار الفورم: submit صريح، وأزرار أيقونة العين لا ترسل الفورم
        for form in soup.find_all("form"):
            for b in form.find_all("button"):
                txt = b.get_text(strip=True)
                if txt in ("visibility", "visibility_off") or not txt.replace("_", "").isalpha() is False and txt in ("visibility", "visibility_off"):
                    b["type"] = "button"
                elif not b.get("type"):
                    b["type"] = "submit"
        s1 = soup.new_tag("script", src="/static/js/app.js"); soup.head.append(s1)
        s2 = soup.new_tag("script", src=f"/static/js/pages/{spec['js']}.js"); body.append(s2)
        with open(os.path.join(OUT, spec["out"]), "w", encoding="utf8") as f:
            f.write(str(soup))
        print("built", spec["out"])


BLANK = "<!DOCTYPE html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width, initial-scale=1'></head><body></body></html>"

if __name__ == "__main__":
    src_root = sys.argv[1]
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    for m in ("pages_auth", "pages_customer", "pages_pharmacy", "pages_admin"):
        if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), m + ".py")):
            importlib.import_module(m)
    import build as _b          # نفس الوحدة التي تسجل فيها الصفحات
    _b.build_all(src_root)
