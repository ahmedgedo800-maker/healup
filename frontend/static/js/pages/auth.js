/* صفحات الدخول والتسجيل واستعادة كلمة المرور */
(function () {
  const H = window.Healup, page = document.body.dataset.page;
  const $ = (s, r) => (r || document).querySelector(s);

  function formError(form, msg) {
    let e = $('#form-error');
    if (!e) {
      e = document.createElement('div'); e.id = 'form-error'; e.setAttribute('role', 'alert');
      e.className = 'bg-red-50 text-red-700 border border-red-200 rounded-lg px-4 py-3 text-sm font-bold';
      const btn = form.querySelector('[type=submit]'); btn.parentNode.insertBefore(e, btn);
    }
    e.textContent = msg; e.style.display = msg ? '' : 'none';
  }
  function busy(btn, on, text) {
    if (on) { btn.dataset.orig = btn.innerHTML; btn.disabled = true; btn.textContent = text || 'جاري المعالجة...'; }
    else { btn.disabled = false; if (btn.dataset.orig) btn.innerHTML = btn.dataset.orig; }
  }
  const safeNext = () => { const n = H.qs('next'); return n && n.startsWith('/') && !n.startsWith('//') ? n : null; };
  const val = (f, n) => ((f.querySelector(`[name=${n}]`) || {}).value || '').trim();

  // لو المستخدم مسجل بالفعل لا حاجة لصفحات الدخول
  const ROLE_OF = { login: 'customer', 'pharmacy-login': 'pharmacy', 'admin-login': 'admin' };
  if (ROLE_OF[page] && H.token() && (H.user() || {}).role === ROLE_OF[page]) {
    H.verify().then((r) => { if (r) location.replace(safeNext() || H.HOME[ROLE_OF[page]]); });
  }

  /* ---------- login (3 roles) ---------- */
  if (ROLE_OF[page]) {
    const form = $('form'), role = ROLE_OF[page];
    form.addEventListener('submit', async (e) => {
      e.preventDefault(); formError(form, '');
      const identifier = val(form, 'identifier'), password = form.querySelector('[name=password]').value;
      if (!identifier || !password) return formError(form, 'أدخل بيانات الدخول وكلمة المرور');
      const btn = form.querySelector('[type=submit]'); busy(btn, true, 'جاري الدخول...');
      try {
        const r = await H.post('/api/auth/login', { identifier, password, role });
        H.setSession(r.token, r.user, form.querySelector('[name=remember]').checked);
        location.href = safeNext() || r.redirect;
      } catch (er) {
        busy(btn, false); formError(form, er.message);
        if (er.data && er.data.redirect) {
          const a = document.createElement('a'); a.href = er.data.redirect; a.textContent = ' الانتقال لصفحة الدخول الصحيحة'; a.className = 'underline'; $('#form-error').appendChild(a);
        }
      }
    });
  }

  /* ---------- customer register ---------- */
  if (page === 'register') {
    const form = $('form');
    document.querySelectorAll('input[name=account-type]').forEach((r) => r.addEventListener('change', () => { if (r.checked && r.value === 'pharmacy') location.href = '/pharmacy/register'; }));
    form.addEventListener('submit', async (e) => {
      e.preventDefault(); formError(form, '');
      const d = { role: 'customer', name: form.querySelector('#full-name').value.trim(), email: form.querySelector('#email').value.trim(), phone: form.querySelector('#phone').value.trim(),
        password: form.querySelector('#password').value, confirm_password: form.querySelector('#confirm-password').value };
      if (!form.querySelector('#terms').checked) return formError(form, 'يجب الموافقة على شروط الاستخدام وسياسة الخصوصية');
      const btn = form.querySelector('[type=submit]'); busy(btn, true, 'جاري إنشاء الحساب...');
      try {
        const r = await H.post('/api/auth/register', d);
        H.setSession(r.token, r.user, true); location.href = safeNext() || '/home';
      } catch (er) { busy(btn, false); formError(form, er.message); }
    });
  }

  /* ---------- pharmacy register ---------- */
  if (page === 'pharmacy-register') {
    const form = $('form'); let coords = null;
    H.fillCitySelect(form.querySelector('[name=city]'), form.querySelector('[name=area]'));
    $('#loc-pick').addEventListener('click', async () => {
      const st = $('#loc-status'); st.textContent = 'جاري تحديد موقعك...';
      try { coords = await H.geolocate(); st.textContent = `تم تحديد موقع الصيدلية (${coords.lat.toFixed(4)}, ${coords.lng.toFixed(4)}) — اضغط لتغييره`; }
      catch (er) { st.textContent = 'انقر لتحديد موقع الصيدلية بدقة'; H.toast(er.message + ' سنستخدم موقع الحي المختار.', 'warn', 6000); }
    });
    form.addEventListener('submit', async (e) => {
      e.preventDefault(); formError(form, '');
      const g = (n) => val(form, n);
      const d = { role: 'pharmacy', pharmacy_name: g('pharmacy_name'), name: g('pharmacist'), license: g('license'), email: g('email'), phone: g('phone'),
        password: form.querySelector('[name=password]').value, confirm_password: form.querySelector('[name=confirm_password]').value, city: g('city'), area: g('area') };
      if (coords) { d.lat = coords.lat; d.lng = coords.lng; }
      const btn = form.querySelector('[type=submit]'); busy(btn, true, 'جاري إرسال الطلب...');
      try {
        const r = await H.post('/api/auth/register', d);
        await H.modal({ title: 'تم استلام طلبك', html: `<p class="leading-7">${H.esc(r.message)}</p>`, actions: [{ label: 'حسناً', value: true, primary: true }] });
        location.href = '/pharmacy/login';
      } catch (er) { busy(btn, false); formError(form, er.message); }
    });
  }

  /* ---------- forgot password ---------- */
  if (page === 'forgot-password') {
    const form = $('form');
    form.addEventListener('submit', async (e) => {
      e.preventDefault(); formError(form, '');
      const identifier = val(form, 'identifier');
      if (!identifier) return formError(form, 'أدخل البريد الإلكتروني أو رقم الهاتف');
      const btn = form.querySelector('[type=submit]'); busy(btn, true, 'جاري الإرسال...');
      try {
        const r = await H.post('/api/auth/forgot', { identifier });
        sessionStorage.setItem('hl_ident', identifier);
        if (r.dev_code) sessionStorage.setItem('hl_dev', r.dev_code); else sessionStorage.removeItem('hl_dev');
        location.href = '/verify-otp';
      } catch (er) { busy(btn, false); formError(form, er.message); }
    });
  }

  /* ---------- OTP ---------- */
  if (page === 'verify-otp') {
    const ident = sessionStorage.getItem('hl_ident');
    if (!ident) { location.replace('/forgot-password'); return; }
    const inputs = Array.from(document.querySelectorAll('[data-otp]'));
    const dev = sessionStorage.getItem('hl_dev');
    const showDev = (c) => { const n = $('#dev-note'); if (c) { n.classList.remove('hidden'); n.style.display = 'block'; n.textContent = `وضع التجربة: لا يوجد مزود رسائل مربوط بعد، كود التحقق هو ${c}`; } };
    showDev(dev);
    inputs.forEach((inp, i) => {
      inp.addEventListener('input', () => { inp.value = inp.value.replace(/\D/g, '').slice(0, 1); if (inp.value && inputs[i + 1]) inputs[i + 1].focus(); });
      inp.addEventListener('keydown', (e) => { if (e.key === 'Backspace' && !inp.value && inputs[i - 1]) inputs[i - 1].focus(); if (e.key === 'Enter') $('#verify-btn').click(); });
      inp.addEventListener('paste', (e) => { const t = (e.clipboardData.getData('text') || '').replace(/\D/g, '').slice(0, 4); if (!t) return; e.preventDefault(); t.split('').forEach((c, k) => { if (inputs[k]) inputs[k].value = c; }); (inputs[Math.min(t.length, 3)]).focus(); });
    });
    inputs[0].focus();
    $('#verify-btn').addEventListener('click', async () => {
      const code = inputs.map((i) => i.value).join('');
      if (code.length < 4) return H.toast('أدخل الكود المكوّن من 4 أرقام', 'err');
      const btn = $('#verify-btn'); busy(btn, true, 'جاري التحقق...');
      try {
        const r = await H.post('/api/auth/verify-otp', { identifier: ident, code });
        sessionStorage.setItem('hl_reset', r.reset_token); location.href = '/reset-password';
      } catch (er) { busy(btn, false); H.err(er); inputs.forEach((i) => (i.value = '')); inputs[0].focus(); }
    });
    let left = 59, timer;
    const rb = $('#resend-btn'), tl = $('#timer');
    const tick = () => {
      const lab = tl.querySelector('span:last-child') || tl;
      if (left > 0) { lab.textContent = `يمكنك طلب كود جديد خلال 00:${String(left).padStart(2, '0')}`; rb.disabled = true; rb.style.opacity = '.5'; left--; }
      else { clearInterval(timer); lab.textContent = 'يمكنك الآن طلب كود جديد'; rb.disabled = false; rb.style.opacity = '1'; }
    };
    const start = () => { left = 59; clearInterval(timer); tick(); timer = setInterval(tick, 1000); };
    start();
    rb.addEventListener('click', async () => {
      try { const r = await H.post('/api/auth/forgot', { identifier: ident }); if (r.dev_code) { sessionStorage.setItem('hl_dev', r.dev_code); showDev(r.dev_code); } H.toast('تم إرسال كود جديد'); start(); }
      catch (er) { H.err(er); }
    });
  }

  /* ---------- reset password ---------- */
  if (page === 'reset-password') {
    const tok = sessionStorage.getItem('hl_reset');
    if (!tok) { location.replace('/forgot-password'); return; }
    const form = $('form');
    form.addEventListener('submit', async (e) => {
      e.preventDefault(); formError(form, '');
      const password = form.querySelector('[name=password]').value, confirm_password = form.querySelector('[name=confirm_password]').value;
      const btn = form.querySelector('[type=submit]'); busy(btn, true, 'جاري الحفظ...');
      try {
        const r = await H.post('/api/auth/reset', { reset_token: tok, password, confirm_password });
        sessionStorage.removeItem('hl_reset'); sessionStorage.removeItem('hl_ident'); sessionStorage.removeItem('hl_dev');
        H.toast('تم تغيير كلمة المرور بنجاح'); setTimeout(() => { location.href = r.login; }, 1200);
      } catch (er) { busy(btn, false); formError(form, er.message); }
    });
  }
})();
