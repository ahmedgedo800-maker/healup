from e2e_lib import *
import backend as appmod
srv = start_server()
routes = sorted(appmod.PAGE_ROUTES) + ["/page/about", "/page/faq", "/page/contact", "/page/privacy", "/nope"]
with sync_playwright() as p:
    B = Browser(p); pg = B.page
    for r in routes:
        B.errors.clear(); B.goto(r)
        print(f"{r:28s} -> {pg.url.replace(BASE,''):45s} title={pg.title()[:30]!r} errors={len(B.errors)}")
        for e in B.errors: print("    ", e[:200])
    B.close()
srv.shutdown()
