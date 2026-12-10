/* Healup - مكتبة الواجهة المشتركة */
(function () {
  'use strict';
  const H = (window.Healup = {});
  const TOKEN_KEY = 'healup_token', USER_KEY = 'healup_user';
  const LOGIN = { customer: '/login', pharmacy: '/pharmacy/login', admin: '/admin/login' };
  const HOME = { customer: '/home', pharmacy: '/pharmacy', admin: '/admin' };
  H.LOGIN = LOGIN; H.HOME = HOME;

  /* ---------------- session ---------------- */
  const store = () => (sessionStorage.getItem(TOKEN_KEY) ? sessionStorage : localStorage);
  H.token = () => sessionStorage.getItem(TOKEN_KEY) || localStorage.getItem(TOKEN_KEY);
  H.user = () => { try { return JSON.parse(store().getItem(USER_KEY) || 'null'); } catch (e) { return null; } };
  // remember=false: الجلسة تنتهي بإغلاق المتصفح
  H.setSession = (token, user, remember) => {
    const keepSession = remember === false || (remember === undefined && sessionStorage.getItem(TOKEN_KEY));
    const s = keepSession ? sessionStorage : localStorage;
    localStorage.removeItem(TOKEN_KEY); localStorage.removeItem(USER_KEY); sessionStorage.removeItem(TOKEN_KEY); sessionStorage.removeItem(USER_KEY);
    s.setItem(TOKEN_KEY, token); s.setItem(USER_KEY, JSON.stringify(user));
  };
  H.clearSession = () => { [localStorage, sessionStorage].forEach((s) => { s.removeItem(TOKEN_KEY); s.removeItem(USER_KEY); }); };
  H.logout = (role) => { const r = role || (H.user() || {}).role || 'customer'; H.clearSession(); location.href = '/'; };
  H.qs = (k) => new URLSearchParams(location.search).get(k);

  /* ---------------- helpers ---------------- */
  H.esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const arDigits = () => document.body && document.body.dataset.digits === 'ar';
  const loc = () => (arDigits() ? 'ar-EG' : 'en-US');
  H.num = (n) => Number(n || 0).toLocaleString(loc());
  H.money = (n) => Number(n || 0).toLocaleString(loc(), { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' ج.م';
  H.date = (iso) => iso ? new Date(iso).toLocaleDateString(loc() === 'ar-EG' ? 'ar-EG' : 'ar-EG-u-nu-latn', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'Africa/Cairo' }) : '';
  H.time = (iso) => iso ? new Date(iso).toLocaleTimeString(loc() === 'ar-EG' ? 'ar-EG' : 'ar-EG-u-nu-latn', { hour: '2-digit', minute: '2-digit', timeZone: 'Africa/Cairo' }) : '';
  H.dt = (iso) => iso ? H.date(iso) + ' - ' + H.time(iso) : '';
  H.ago = (iso) => {
    const m = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000));
    if (m < 1) return 'الآن';
    if (m < 60) return `منذ ${m} ${m === 1 ? 'دقيقة' : m === 2 ? 'دقيقتين' : m <= 10 ? 'دقائق' : 'دقيقة'}`;
    const h = Math.round(m / 60);
    if (h < 24) return `منذ ${h} ${h === 1 ? 'ساعة' : h === 2 ? 'ساعتين' : h <= 10 ? 'ساعات' : 'ساعة'}`;
    const d = Math.round(h / 24);
    return `منذ ${d} ${d === 1 ? 'يوم' : d === 2 ? 'يومين' : d <= 10 ? 'أيام' : 'يوم'}`;
  };
  H.pct = (v) => (v > 0 ? '+' : '') + Number(v || 0).toLocaleString(loc(), { maximumFractionDigits: 1 }) + '%';
  H.debounce = (fn, ms = 350) => { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; };
  H.$ = (s, r) => (r || document).querySelector(s);
  H.$$ = (s, r) => Array.from((r || document).querySelectorAll(s));

  const STATUS_STYLE = {
    pending: ['بانتظار التأكيد', 'bg-amber-100 text-amber-700'],
    confirmed: ['تم تأكيد التوفر', 'bg-blue-100 text-blue-700'],
    preparing: ['جاري التجهيز', 'bg-blue-100 text-blue-700'],
    ready: ['جاهز للاستلام', 'bg-indigo-100 text-indigo-700'],
    out_for_delivery: ['خرج للتوصيل', 'bg-purple-100 text-purple-700'],
    delivered: ['تم التسليم', 'bg-emerald-100 text-emerald-700'],
    cancelled: ['ملغي', 'bg-red-100 text-red-700'],
    unavailable: ['غير متوفر', 'bg-red-100 text-red-700'],
  };
  H.statusLabel = (s) => (STATUS_STYLE[s] || [s])[0];
  H.statusBadge = (s) => { const x = STATUS_STYLE[s] || [s, 'bg-slate-100 text-slate-600']; return `<span class="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-bold ${x[1]}">${H.esc(x[0])}</span>`; };

  /* ---------------- api ---------------- */
  H.api = async (method, url, body, opts = {}) => {
    const headers = {};
    if (H.token()) headers.Authorization = 'Bearer ' + H.token();
    let payload;
    if (body instanceof FormData) payload = body;
    else if (body !== undefined && body !== null) { headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body); }
    let res;
    try { res = await fetch(url, { method, headers, body: payload }); }
    catch (e) { const er = new Error('تعذر الاتصال بالخادم. تأكد من تشغيل السيرفر وحاول مرة أخرى.'); er.status = 0; throw er; }
    if (opts.raw) return res;
    let data = null;
    try { data = await res.json(); } catch (e) { /* no body */ }
    if (!res.ok) {
      if (res.status === 401 && H.token() && !opts.noRedirect) {
        const role = (H.user() || {}).role || 'customer';
        H.clearSession();
        location.href = LOGIN[role] + '?next=' + encodeURIComponent(location.pathname + location.search);
      }
      const er = new Error((data && data.error) || 'حدث خطأ غير متوقع');
      er.status = res.status; er.data = data || {};
      throw er;
    }
    return data;
  };
  H.get = (u) => H.api('GET', u); H.post = (u, b) => H.api('POST', u, b || {});
  H.put = (u, b) => H.api('PUT', u, b || {}); H.del = (u) => H.api('DELETE', u);
  H.patch = (u, b) => H.api('PATCH', u, b || {});

  /* ---------------- guard ---------------- */
  H.guard = (role) => {
    const u = H.user();
    if (!H.token() || !u || (role && u.role !== role)) {
      H.clearSession();
      location.replace(LOGIN[role || 'customer'] + '?next=' + encodeURIComponent(location.pathname + location.search));
      return false;
    }
    return true;
  };
  // يتحقق من صلاحية التوكن مع السيرفر (يعيد التوجيه عند انتهائه)
  H.verify = () => H.api('GET', '/api/auth/me').then((r) => { H.setSession(H.token(), r.user); return r; }).catch(() => null);

  /* ---------------- toast ---------------- */
  H.toast = (msg, type = 'ok', ms = 3500) => {
    let box = document.getElementById('hl-toasts');
    if (!box) {
      box = document.createElement('div'); box.id = 'hl-toasts';
      box.className = 'fixed top-4 left-1/2 -translate-x-1/2 z-[1000] flex flex-col gap-2 items-center pointer-events-none';
      document.body.appendChild(box);
    }
    const t = document.createElement('div');
    const color = type === 'err' ? 'bg-red-600' : type === 'warn' ? 'bg-amber-600' : 'bg-emerald-600';
    t.className = `hl-toast ${color} text-white px-5 py-3 rounded-xl shadow-lg text-sm font-bold pointer-events-auto max-w-md text-center`;
    t.setAttribute('role', 'alert');
    t.textContent = msg;
    box.appendChild(t);
    setTimeout(() => t.remove(), ms);
  };
  H.err = (e) => H.toast(e && e.message ? e.message : String(e), 'err', 5000);

  /* ---------------- modal ---------------- */
  H.modal = ({ title, html, actions = [], size = 'max-w-lg', onOpen }) => new Promise((resolve) => {
    const wrap = document.createElement('div');
    wrap.className = 'hl-modal fixed inset-0 z-[900] flex items-center justify-center p-4 bg-slate-900/50';
    wrap.dir = 'rtl';
    wrap.innerHTML = `<div class="bg-white rounded-2xl shadow-2xl w-full ${size} max-h-[90vh] overflow-y-auto" role="dialog" aria-modal="true">
      <div class="flex items-center justify-between p-5 border-b border-slate-100">
        <h3 class="text-lg font-bold text-slate-900">${H.esc(title || '')}</h3>
        <button type="button" data-close class="p-1 rounded-lg hover:bg-slate-100 text-slate-500" aria-label="إغلاق"><span class="material-symbols-outlined">close</span></button>
      </div>
      <div class="p-5 text-slate-700 hl-modal-body">${html || ''}</div>
      <div class="flex flex-wrap gap-3 p-5 pt-0 hl-modal-actions"></div></div>`;
    const bar = wrap.querySelector('.hl-modal-actions');
    const close = (v) => { wrap.remove(); document.removeEventListener('keydown', esc); resolve(v); };
    const esc = (ev) => { if (ev.key === 'Escape') close(null); };
    document.addEventListener('keydown', esc);
    actions.forEach((a) => {
      const b = document.createElement('button');
      b.type = 'button'; b.textContent = a.label; b.dataset.action = a.value === undefined ? a.label : a.value;
      b.className = a.primary ? 'flex-1 px-4 py-2.5 rounded-xl font-bold bg-primary text-white hover:opacity-90' :
        a.danger ? 'flex-1 px-4 py-2.5 rounded-xl font-bold bg-red-600 text-white hover:opacity-90' :
          'flex-1 px-4 py-2.5 rounded-xl font-bold bg-slate-100 text-slate-700 hover:bg-slate-200';
      b.onclick = async () => {
        if (a.onClick) {
          b.disabled = true;
          try { const r = await a.onClick(wrap); if (r === false) { b.disabled = false; return; } close(r === undefined ? a.value : r); }
          catch (e) { H.err(e); b.disabled = false; }
        } else close(a.value);
      };
      bar.appendChild(b);
    });
    wrap.addEventListener('click', (ev) => { if (ev.target === wrap || ev.target.closest('[data-close]')) close(null); });
    document.body.appendChild(wrap);
    if (onOpen) onOpen(wrap, close);
    const f = wrap.querySelector('input,select,textarea'); if (f) f.focus();
  });
  H.confirm = (msg, { title = 'تأكيد', ok = 'تأكيد', danger = false } = {}) =>
    H.modal({ title, html: `<p class="leading-7">${H.esc(msg)}</p>`, size: 'max-w-md',
      actions: [{ label: ok, value: true, primary: !danger, danger }, { label: 'إلغاء', value: false }] }).then((v) => !!v);

  // حقول نموذج داخل مودال
  H.field = (label, name, value = '', type = 'text', extra = '') =>
    `<label class="block mb-3"><span class="block text-sm font-bold mb-1">${H.esc(label)}</span>
     <input name="${name}" type="${type}" value="${H.esc(value)}" ${extra} class="w-full rounded-xl border border-slate-300 px-3 py-2.5 focus:ring-2 focus:ring-primary/30 focus:border-primary"></label>`;
  H.select = (label, name, options, value) =>
    `<label class="block mb-3"><span class="block text-sm font-bold mb-1">${H.esc(label)}</span>
     <select name="${name}" class="w-full rounded-xl border border-slate-300 px-3 py-2.5">${options.map((o) => {
       const v = typeof o === 'object' ? o.value : o, l = typeof o === 'object' ? o.label : o;
       return `<option value="${H.esc(v)}" ${String(v) === String(value) ? 'selected' : ''}>${H.esc(l)}</option>`; }).join('')}</select></label>`;
  H.formData = (root) => { const o = {}; H.$$('input,select,textarea', root).forEach((i) => { if (i.name) o[i.name] = i.type === 'checkbox' ? i.checked : i.value; }); return o; };

  /* ---------------- pagination ---------------- */
  H.pager = (el, meta, onPage) => {
    if (!el) return;
    el.innerHTML = '';
    if (!meta || meta.pages <= 1) return;
    const mk = (label, page, active, disabled) => {
      const b = document.createElement('button'); b.type = 'button'; b.innerHTML = label; b.disabled = !!disabled;
      b.className = 'w-9 h-9 rounded-lg border text-sm font-bold ' + (active ? 'bg-primary text-white border-primary' : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50') + (disabled ? ' opacity-40 cursor-not-allowed' : '');
      if (active) b.setAttribute('aria-current', 'page');
      if (!disabled && !active) b.onclick = () => onPage(page);
      return b;
    };
    el.className = (el.className || '') + ' flex items-center gap-2 flex-wrap';
    el.appendChild(mk('<span class="material-symbols-outlined text-base">chevron_right</span>', meta.page - 1, false, meta.page <= 1));
    const pages = new Set([1, meta.pages, meta.page, meta.page - 1, meta.page + 1]);
    let last = 0;
    [...pages].filter((p) => p >= 1 && p <= meta.pages).sort((a, b) => a - b).forEach((p) => {
      if (p - last > 1) { const d = document.createElement('span'); d.textContent = '...'; d.className = 'px-1 text-slate-400'; el.appendChild(d); }
      el.appendChild(mk(H.num(p), p, p === meta.page)); last = p;
    });
    el.appendChild(mk('<span class="material-symbols-outlined text-base">chevron_left</span>', meta.page + 1, false, meta.page >= meta.pages));
  };

  H.loading = (el, text = 'جاري التحميل...') => { if (el) el.innerHTML = `<div class="py-10 text-center text-slate-400 text-sm">${text}</div>`; };
  H.empty = (text, icon = 'inbox') => `<div class="py-12 text-center text-slate-400"><span class="material-symbols-outlined text-5xl block mb-2">${icon}</span><p class="font-bold">${H.esc(text)}</p></div>`;

  /* ---------------- locations ---------------- */
  H._loc = null;
  H.locations = async () => { if (!H._loc) H._loc = (await H.get('/api/locations')).cities; return H._loc; };
  H.fillCitySelect = async (citySel, areaSel, { city, area, placeholderCity = 'اختر المحافظة', placeholderArea = 'اختر الحي / المنطقة' } = {}) => {
    const cities = await H.locations();
    citySel.innerHTML = `<option value="">${placeholderCity}</option>` + cities.map((c) => `<option value="${H.esc(c.name)}">${H.esc(c.name)}</option>`).join('');
    const fillAreas = (c, a) => {
      const ct = cities.find((x) => x.name === c);
      areaSel.innerHTML = `<option value="">${placeholderArea}</option>` + (ct ? ct.areas.map((x) => `<option value="${H.esc(x.name)}">${H.esc(x.name)}</option>`).join('') : '');
      if (a) areaSel.value = a;
    };
    citySel.onchange = () => fillAreas(citySel.value);
    if (city) { citySel.value = city; fillAreas(city, area); } else fillAreas('');
  };
  // موقع العميل المحفوظ للبحث (محافظة/حي أو إحداثيات)
  H.myLocation = () => { try { return JSON.parse(localStorage.getItem('healup_loc') || 'null'); } catch (e) { return null; } };
  H.setMyLocation = (l) => localStorage.setItem('healup_loc', JSON.stringify(l));
  H.geolocate = () => new Promise((res, rej) => {
    if (!navigator.geolocation) return rej(new Error('المتصفح لا يدعم تحديد الموقع'));
    navigator.geolocation.getCurrentPosition((p) => res({ lat: p.coords.latitude, lng: p.coords.longitude }),
      () => rej(new Error('تعذر تحديد موقعك. اسمح بالوصول للموقع أو اختر المحافظة والحي يدوياً.')), { timeout: 8000 });
  });

  /* ---------------- shell wiring (nav / footer / logout / notifications) ---------------- */
  const iconText = (el) => (el.querySelector('.material-symbols-outlined,.material-icons') || {}).textContent || '';
  const labelOf = (el) => {
    const c = el.cloneNode(true);
    c.querySelectorAll('.material-symbols-outlined,.material-icons,svg').forEach((x) => x.remove());
    return c.textContent.replace(/[0-9٠-٩]+/g, '').replace(/\s+/g, ' ').trim();
  };
  const NAV = {
    customer: { 'الرئيسية': '/home', 'سلة المشتريات': '/cart', 'طلباتي': '/orders', 'تاريخ الطلبات': '/orders?status=delivered', 'الملف الشخصي': '/profile',
      'كيف يعمل': '/home#how', 'كيف يعمل Healup؟': '/home#how', 'الصيدليات': '/page/partners', 'اتصل بنا': '/page/contact', 'تسجيل الدخول': '/login', 'انضم إلينا': '/register',
      'خدماتنا': '/page/services' },
    pharmacy: { 'الرئيسية': '/pharmacy', 'طلبات جديدة': '/pharmacy/new-orders', 'الطلبات الجديدة': '/pharmacy/new-orders', 'الطلبات الحالية': '/pharmacy/current-orders',
      'الطلبات المكتملة': '/pharmacy/completed', 'التحليلات': '/pharmacy/analytics', 'المخزون': '/pharmacy/inventory', 'الإعدادات': '/pharmacy/settings' },
    admin: { 'الرئيسية': '/admin', 'لوحة القيادة': '/admin', 'إدارة الصيدليات': '/admin/pharmacies', 'إدارة المرضى': '/admin/patients', 'إدارة الطلبات': '/admin/orders',
      'الطلبات': '/admin/orders', 'التقارير المالية': '/admin/finance', 'التقارير': '/admin/finance', 'الإعدادات': '/admin/settings' },
  };
  const COMMON = {
    'سياسة الخصوصية': '/page/privacy', 'شروط الاستخدام': '/page/terms', 'شروط الخدمة': '/page/terms', 'الشروط والأحكام': '/page/terms', 'الأسئلة الشائعة': '/page/faq',
    'اتصل بنا': '/page/contact', 'تواصل معنا': '/page/contact', 'الدعم الفني': '/page/contact', 'مركز المساعدة': '/page/help', 'تواصل مع خدمة العملاء': '/page/contact',
    'سياسة الاسترجاع': '/page/returns', 'سياسة الإرجاع': '/page/returns', 'عن Healup': '/page/about', 'عن هيل أب': '/page/about', 'عن هيل اب': '/page/about',
    'الصيدليات الشريكة': '/page/partners', 'الصيدليات المتعاقدة': '/page/partners', 'انضم كمندوب': '/page/contact', 'المدونة الطبية': '/page/about', 'خدماتنا': '/page/services',
    'سياسة الخصوصية و': '/page/privacy', 'الشروط والأحكام و': '/page/terms',
  };
  const ICON_LINKS = { mail: 'mailto:support@healup.example', call: 'tel:19019', phone_in_talk: '/page/contact', chat: '/page/contact', help: '/page/help', help_center: '/page/help',
    help_outline: '/page/help', description: '/page/terms', contact_support: '/page/contact' };

  H.wire = (role) => {
    const map = Object.assign({}, COMMON, NAV[role] || {});
    document.querySelectorAll('a').forEach((a) => {
      const href = a.getAttribute('href');
      if (href && href !== '#' && href !== '') return;
      const label = labelOf(a), icon = iconText(a).trim();
      if (label === 'تسجيل الخروج' || icon === 'logout') { a.addEventListener('click', (e) => { e.preventDefault(); H.logout(role); }); a.setAttribute('href', '#'); a.dataset.wired = '1'; return; }
      if (icon === 'share' && !label) { a.dataset.wired = '1'; a.addEventListener('click', (e) => { e.preventDefault(); const u = location.origin; (navigator.share ? navigator.share({ title: 'Healup', url: u }) : navigator.clipboard.writeText(u).then(() => H.toast('تم نسخ رابط الموقع'))).catch(() => H.toast('رابط الموقع: ' + u, 'warn', 6000)); }); return; }
      let to = map[label] || (!label && ICON_LINKS[icon]) || null;
      if (to) a.setAttribute('href', to);
    });
    // أزرار (button) تعمل كروابط أو تسجيل خروج
    document.querySelectorAll('button').forEach((b) => {
      const label = labelOf(b), icon = iconText(b).trim();
      if (label === 'تسجيل الخروج' || (icon === 'logout' && !label)) { b.addEventListener('click', (e) => { e.preventDefault(); H.logout(role); }); return; }
      if (b.dataset.wired || b.getAttribute('type') === 'submit') return;
      const to = (role === 'customer' && NAV.customer[label] && ['تسجيل الدخول', 'انضم إلينا'].includes(label)) ? NAV.customer[label] : null;
      if (to) b.addEventListener('click', () => { location.href = to; });
      if (['help_outline', 'help'].includes(icon) && !b.dataset.wired) b.addEventListener('click', () => { location.href = '/page/help'; });
      if (/Google Play|App Store/i.test(b.textContent)) { b.addEventListener('click', () => H.toast('تطبيق الهاتف قريباً — حالياً يمكنك استخدام الموقع من المتصفح', 'warn')); return; }
      if (icon === 'translate') b.remove();   // الواجهة عربية فقط حالياً
      if (icon === 'menu' && !label) b.addEventListener('click', (e) => {
        e.stopPropagation();
        const old = document.getElementById('hl-mobile-menu'); if (old) return old.remove();
        const u = H.user(), r = b.getBoundingClientRect(), m = document.createElement('div');
        m.id = 'hl-mobile-menu'; m.dir = 'rtl';
        m.className = 'fixed z-[950] w-56 bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden';
        m.style.top = (r.bottom + 8) + 'px'; m.style.left = Math.max(8, r.left) + 'px';
        const items = [['/home', 'الرئيسية'], ['/orders', 'طلباتي'], ['/cart', 'سلة المشتريات'], ['/page/contact', 'اتصل بنا']].concat(u ? [[H.HOME[u.role], u.role === 'customer' ? 'حسابي' : 'لوحة التحكم']] : [['/login', 'تسجيل الدخول'], ['/register', 'انضم إلينا']]);
        m.innerHTML = items.map(([h, t]) => `<a href="${h}" class="block px-5 py-3 text-sm font-bold text-slate-700 hover:bg-slate-50 border-b border-slate-50">${t}</a>`).join('');
        document.body.appendChild(m);
        setTimeout(() => document.addEventListener('click', () => m.remove(), { once: true }), 0);
      });
    });
    // أزرار إظهار/إخفاء كلمة المرور
    document.querySelectorAll('button,span').forEach((el) => {
      const t = el.children.length === 0 ? el.textContent.trim() : '';
      if (t !== 'visibility' && t !== 'visibility_off') return;
      const target = el.closest('button') || el;
      if (target.dataset.pwWired) return;
      let anc = target.parentElement, inp = null;
      for (let k = 0; anc && k < 4 && !inp; k++, anc = anc.parentElement) inp = anc.querySelector('input[type=password],input[data-pw]');
      if (!inp) return;
      target.dataset.pwWired = '1'; target.dataset.wired = '1'; inp.dataset.pw = '1'; target.style.cursor = 'pointer';
      target.setAttribute('role', 'button'); target.setAttribute('aria-label', 'إظهار/إخفاء كلمة المرور');
      target.addEventListener('click', (e) => {
        e.preventDefault(); const show = inp.type === 'password'; inp.type = show ? 'text' : 'password';
        const ic = el.classList.contains('material-symbols-outlined') ? el : target.querySelector('.material-symbols-outlined'); if (ic) ic.textContent = show ? 'visibility_off' : 'visibility';
      });
    });
    // أي رابط ما زال بلا وجهة: لا يُترك يقفز لأعلى الصفحة بصمت
    document.querySelectorAll('a[href="#"]').forEach((a) => {
      if (a.dataset.wired || a.onclick) return;
      a.addEventListener('click', (e) => { if (a.getAttribute('href') === '#') { e.preventDefault(); H.toast('هذه الخدمة غير متاحة حالياً', 'warn'); } });
    });
    if (H.token()) { H.initNotifications(); if (role === 'customer') H.cartBadge(); }
  };

  H.cartBadge = async () => {
    try {
      const c = await H.api('GET', '/api/cart', undefined, { noRedirect: true });
      document.querySelectorAll('a[href="/cart"],button[data-cart]').forEach((a) => {
        a.classList.add('relative');
        let b = a.querySelector('.hl-cart-badge');
        if (!b) { b = document.createElement('span'); b.className = 'hl-cart-badge absolute -top-1 -left-1 bg-red-500 text-white text-[10px] min-w-[16px] h-4 px-1 rounded-full flex items-center justify-center font-bold'; a.appendChild(b); }
        b.textContent = c.count; b.style.display = c.count ? '' : 'none';
      });
    } catch (e) { /* ignore */ }
  };

  H.initNotifications = () => {
    const btns = Array.from(document.querySelectorAll('button')).filter((b) => iconText(b).trim() === 'notifications');
    if (!btns.length) return;
    let panel;
    const load = async () => { try { return await H.get('/api/notifications'); } catch (e) { return { items: [], unread: 0 }; } };
    const dots = (n) => btns.forEach((b) => b.querySelectorAll('span.absolute').forEach((d) => { if (!d.classList.contains('material-symbols-outlined')) d.style.display = n ? '' : 'none'; }));
    load().then((r) => dots(r.unread));
    btns.forEach((b) => b.addEventListener('click', async (e) => {
      e.stopPropagation();
      if (panel) { panel.remove(); panel = null; return; }
      const r = await load();
      panel = document.createElement('div'); panel.id = 'hl-notif'; panel.dir = 'rtl';
      const rc = b.getBoundingClientRect();
      panel.className = 'fixed z-[950] w-80 max-w-[92vw] bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden';
      panel.style.top = (rc.bottom + 8) + 'px'; panel.style.left = Math.max(8, rc.left - 280) + 'px';
      panel.innerHTML = `<div class="p-4 border-b border-slate-100 font-bold text-slate-800">الإشعارات</div><div class="max-h-96 overflow-y-auto">` +
        (r.items.length ? r.items.map((n) => `<a href="${H.esc(n.link || '#')}" class="block px-4 py-3 border-b border-slate-50 hover:bg-slate-50 ${n.is_read ? '' : 'bg-blue-50/60'}">
          <div class="text-sm font-bold text-slate-800">${H.esc(n.title)}</div><div class="text-xs text-slate-500 mt-0.5">${H.esc(n.body || '')}</div>
          <div class="text-[11px] text-slate-400 mt-1">${H.ago(n.created_at)}</div></a>`).join('') : '<div class="p-6 text-center text-slate-400 text-sm">لا توجد إشعارات</div>') + '</div>';
      document.body.appendChild(panel);
      if (r.unread) { H.post('/api/notifications/read').then(() => dots(0)).catch(() => {}); }
    }));
    document.addEventListener('click', (e) => { if (panel && !panel.contains(e.target)) { panel.remove(); panel = null; } });
  };

  /* ---------------- add-to-cart (used by search + others) ---------------- */
  H.addToCart = async (pharmacyId, medicineId, qty = 1) => {
    if (!H.token() || (H.user() || {}).role !== 'customer') {
      H.toast('سجّل الدخول كعميل أولاً لإضافة الأدوية للسلة', 'warn');
      setTimeout(() => { location.href = '/login?next=' + encodeURIComponent(location.pathname + location.search); }, 900);
      return false;
    }
    try {
      const r = await H.post('/api/cart/items', { pharmacy_id: pharmacyId, medicine_id: medicineId, qty });
      H.toast(r.message); H.cartBadge(); return true;
    } catch (e) {
      if (e.data && e.data.code === 'different_pharmacy') {
        if (await H.confirm(e.message, { title: 'صيدلية مختلفة', ok: 'تفريغ السلة والمتابعة' })) {
          const r = await H.post('/api/cart/items', { pharmacy_id: pharmacyId, medicine_id: medicineId, qty, replace: true });
          H.toast(r.message); H.cartBadge(); return true;
        }
        return false;
      }
      H.err(e); return false;
    }
  };

  /* ---------------- shell (pharmacy / admin) ---------------- */
  H.shellInit = async (role) => {
    const u = H.user() || {}, nm = document.getElementById('hdr-name');
    if (!nm) return;
    nm.textContent = u.name || '';
    document.getElementById('hdr-role').textContent = role === 'admin' ? 'مدير النظام' : 'مدير الصيدلية';
    document.getElementById('hdr-avatar').textContent = (u.name || '?').trim()[0];
    const gs = document.getElementById('gsearch');
    if (gs) gs.addEventListener('keydown', (e) => {
      if (e.key !== 'Enter' || !gs.value.trim()) return;
      location.href = (role === 'admin' ? '/admin/orders?q=' : '/pharmacy/new-orders?q=') + encodeURIComponent(gs.value.trim());
    });
    if (role === 'pharmacy') {
      try {
        const me = await H.get('/api/pharmacy/me'); nm.textContent = me.pharmacy.name;
        const o = await H.get('/api/pharmacy/orders?group=new&per_page=1'), b = document.getElementById('nb-new');
        if (b && o.counts.new) { b.textContent = o.counts.new; b.style.display = ''; }
      } catch (e) { /* ignore */ }
    }
  };

  /* ---------------- page bootstrap ---------------- */
  document.addEventListener('DOMContentLoaded', () => {
    const role = document.body.dataset.role;           // customer | pharmacy | admin | public
    const needAuth = document.body.dataset.auth === '1';
    if (needAuth && !H.guard(role)) return;
    if (role) H.wire(role === 'public' ? 'customer' : role);
    if (needAuth) H.verify();
    if (needAuth && (role === 'pharmacy' || role === 'admin')) H.shellInit(role);
    document.dispatchEvent(new CustomEvent('healup:ready'));
  });
})();
