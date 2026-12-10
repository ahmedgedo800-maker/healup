(function () {
  const H = window.Healup, $ = (s) => document.querySelector(s);
  document.addEventListener('healup:ready', async () => {
    const city = $('#city'), q = $('#q');
    const cities = await H.locations().catch(() => []);
    city.innerHTML = '<option value="">كل المدن</option>' + cities.map((c) => `<option>${H.esc(c.name)}</option>`).join('');
    const saved = H.myLocation();
    if (saved && saved.city) city.value = saved.city;
    if (saved && saved.lat && !saved.city) $('#geo-status').textContent = 'تم استخدام موقعك الحالي';

    const go = () => {
      const term = q.value.trim();
      if (term.length < 2) { H.toast('اكتب حرفين على الأقل من اسم الدواء', 'warn'); q.focus(); return; }
      const p = new URLSearchParams({ q: term });
      const loc = H.myLocation();
      if (city.value) { p.set('city', city.value); H.setMyLocation({ city: city.value }); }
      else if (loc && loc.lat) { p.set('lat', loc.lat); p.set('lng', loc.lng); }
      location.href = '/search?' + p.toString();
    };
    $('#go').addEventListener('click', go);
    q.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); go(); } });

    const box = $('#suggest');
    q.addEventListener('input', H.debounce(async () => {
      const t = q.value.trim();
      if (t.length < 2) { box.classList.add('hidden'); return; }
      try {
        const r = await H.get('/api/medicines/suggest?q=' + encodeURIComponent(t));
        box.innerHTML = r.items.map((m) => `<button type="button" class="block w-full text-right px-5 py-2.5 hover:bg-slate-50 text-slate-700 text-sm" data-name="${H.esc(m.name_ar)}">${H.esc(m.name_ar)}</button>`).join('');
        box.classList.toggle('hidden', !r.items.length);
        box.style.display = r.items.length ? 'block' : 'none';
      } catch (e) { /* ignore */ }
    }, 250));
    box.addEventListener('click', (e) => { const b = e.target.closest('button[data-name]'); if (b) { q.value = b.dataset.name; box.style.display = 'none'; go(); } });

    $('#geo').addEventListener('click', async () => {
      const st = $('#geo-status'); st.textContent = 'جاري تحديد موقعك...';
      try { const p = await H.geolocate(); H.setMyLocation(p); city.value = ''; st.textContent = 'تم تحديد موقعك ✓'; }
      catch (e) { st.textContent = ''; H.err(e); }
    });

    const cta = $('#cta'); if (cta) cta.addEventListener('click', () => { window.scrollTo({ top: 0, behavior: 'smooth' }); q.focus(); });

    const rxBtn = $('#rx-btn'), rxFile = $('#rx-file');
    if (rxBtn) {
      rxBtn.addEventListener('click', () => {
        if (!H.token() || (H.user() || {}).role !== 'customer') { H.toast('سجّل الدخول كعميل أولاً لرفع الروشتة', 'warn'); setTimeout(() => (location.href = '/login?next=/home'), 900); return; }
        rxFile.click();
      });
      rxFile.addEventListener('change', async () => {
        const f = rxFile.files[0]; if (!f) return;
        const fd = new FormData(); fd.append('file', f);
        try { const r = await H.api('POST', '/api/uploads', fd); localStorage.setItem('hl_rx', r.file); H.toast('تم رفع الروشتة وستُرفق تلقائياً بطلبك القادم. ابحث عن الأدوية المكتوبة فيها.'); q.focus(); }
        catch (e) { H.err(e); }
        rxFile.value = '';
      });
    }

    const nl = $('#nl-btn');
    if (nl) nl.addEventListener('click', async () => {
      try { const r = await H.post('/api/newsletter', { email: $('#nl-email').value }); H.toast(r.message); $('#nl-email').value = ''; } catch (e) { H.err(e); }
    });

    // تحديث أزرار الهيدر حسب حالة الدخول
    const u = H.user();
    if (H.token() && u && u.role === 'customer') {
      document.querySelectorAll('header a, header button').forEach((el) => {
        const t = el.textContent.trim();
        if (t === 'تسجيل الدخول') el.style.display = 'none';
        if (t === 'انضم إلينا') { el.textContent = 'حسابي'; if (el.tagName === 'A') el.href = '/profile'; else el.onclick = () => (location.href = '/profile'); }
      });
    } else if (H.token() && u) {
      document.querySelectorAll('header a, header button').forEach((el) => {
        if (el.textContent.trim() === 'تسجيل الدخول') { el.textContent = 'لوحة التحكم'; if (el.tagName === 'A') el.href = H.HOME[u.role]; else el.onclick = () => (location.href = H.HOME[u.role]); }
      });
    }
  });
})();
