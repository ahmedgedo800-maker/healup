(function () {
  const H = window.Healup, $ = (s) => document.querySelector(s);
  const TIER = { near: ['قريبة', 'bg-emerald-100 text-emerald-700'], mid: ['متوسطة البعد', 'bg-amber-100 text-amber-700'], far: ['بعيدة', 'bg-red-100 text-red-700'], unknown: ['', ''] };
  const TIER_HEAD = { near: 'صيدليات قريبة منك (حتى 5 كم)', mid: 'صيدليات أبعد قليلاً (5 - 15 كم)', far: 'صيدليات بعيدة — وسّعنا البحث عشانك' };

  function origin() {
    const p = new URLSearchParams(location.search);
    if (p.get('lat')) return { lat: p.get('lat'), lng: p.get('lng') };
    if (p.get('city')) return { city: p.get('city'), area: p.get('area') || '' };
    return H.myLocation() || {};
  }
  function card(r) {
    const m = r.medicine;
    let rows = '', lastTier = null;
    r.pharmacies.forEach((p) => {
      if (p.tier !== lastTier && TIER_HEAD[p.tier]) {
        rows += `<div class="px-5 py-2 bg-slate-50 text-xs font-bold text-slate-500 border-y border-slate-100">${TIER_HEAD[p.tier]}</div>`;
      }
      lastTier = p.tier;
      const t = TIER[p.tier];
      rows += `<div class="flex flex-wrap items-center gap-3 px-5 py-4 border-b border-slate-100 last:border-0" data-ph="${p.pharmacy_id}">
        <div class="flex-1 min-w-[200px]"><div class="font-bold text-slate-900">${H.esc(p.name)}</div>
          <div class="text-xs text-slate-500 mt-1 flex flex-wrap gap-2 items-center"><span>${H.esc(p.area)}، ${H.esc(p.city)}</span>
          ${p.distance_km != null ? `<span class="font-bold text-slate-700">${H.num(p.distance_km)} كم</span>` : ''}
          ${t[0] ? `<span class="px-2 py-0.5 rounded-full font-bold ${t[1]}">${t[0]}</span>` : ''}
          ${p.low_stock ? `<span class="px-2 py-0.5 rounded-full bg-orange-100 text-orange-700 font-bold">آخر ${p.qty} قطع</span>` : ''}</div></div>
        <div class="text-lg font-black text-primary">${H.money(p.price)}</div>
        <button type="button" class="add bg-primary text-white font-bold px-5 py-2 rounded-xl hover:opacity-90" data-ph="${p.pharmacy_id}" data-med="${m.id}">أضف للسلة</button></div>`;
    });
    const body = r.available ? rows : `<div class="px-5 py-8 text-center text-slate-500"><span class="material-symbols-outlined text-4xl block mb-2 text-slate-300">remove_shopping_cart</span>هذا الدواء غير متوفر حالياً في أي صيدلية. جرّب اسماً تجارياً آخر أو ابحث عن بديل.</div>`;
    return `<section class="bg-white rounded-2xl border border-slate-200 shadow-sm overflow-hidden">
      <div class="p-5 flex flex-wrap items-center gap-4 border-b border-slate-100"><div class="w-12 h-12 rounded-xl bg-primary/10 text-primary flex items-center justify-center"><span class="material-symbols-outlined">${H.esc(m.icon || 'medication')}</span></div>
        <div class="flex-1"><h2 class="font-bold text-lg">${H.esc(m.name_ar)}</h2><p class="text-xs text-slate-500">${H.esc(m.name_en || '')} · ${H.esc(m.form || '')} · ${H.esc(m.category || '')}</p>
        ${r.note ? `<p class="text-sm mt-1 ${r.pharmacies[0] && r.pharmacies[0].tier === 'near' ? 'text-emerald-600' : 'text-amber-600'} font-bold">${H.esc(r.note)}</p>` : ''}</div>
        ${m.needs_prescription ? '<span class="px-3 py-1 rounded-full bg-amber-100 text-amber-800 text-xs font-bold">يتطلب وصفة طبية</span>' : ''}</div>${body}</section>`;
  }

  async function run() {
    const p = new URLSearchParams(location.search), q = (p.get('q') || '').trim();
    $('#q').value = q;
    const box = $('#results');
    if (q.length < 2) { box.innerHTML = H.empty('اكتب اسم الدواء للبحث عنه', 'search'); return; }
    H.loading(box, 'جاري البحث في الصيدليات...');
    const o = origin(), qs = new URLSearchParams({ q });
    Object.entries(o).forEach(([k, v]) => v && qs.set(k, v));
    try {
      const r = await H.get('/api/search?' + qs);
      if (!r.results.length) { box.innerHTML = H.empty('لم نجد دواءً بهذا الاسم. جرّب كتابة جزء من الاسم أو الاسم التجاري.', 'search_off'); return; }
      const hint = r.has_origin ? '' : '<div class="bg-amber-50 border border-amber-200 text-amber-800 rounded-xl p-4 text-sm font-bold">حدّد محافظتك أو موقعك الحالي لنعرض لك الصيدليات الأقرب أولاً.</div>';
      box.innerHTML = hint + r.results.map(card).join('');
    } catch (e) { box.innerHTML = H.empty(e.message, 'error'); }
  }

  document.addEventListener('healup:ready', async () => {
    const o = origin();
    await H.fillCitySelect($('#city'), $('#area'), { city: o.city, area: o.area, placeholderCity: 'كل المحافظات', placeholderArea: 'كل الأحياء' });
    if (o.lat) $('#geo-status').textContent = 'يتم استخدام موقعك الحالي';
    $('#sform').addEventListener('submit', (e) => {
      e.preventDefault();
      const q = $('#q').value.trim(); if (q.length < 2) return H.toast('اكتب حرفين على الأقل', 'warn');
      const np = new URLSearchParams({ q });
      if ($('#city').value) { np.set('city', $('#city').value); if ($('#area').value) np.set('area', $('#area').value); H.setMyLocation({ city: $('#city').value, area: $('#area').value }); }
      else { const l = H.myLocation(); if (l && l.lat) { np.set('lat', l.lat); np.set('lng', l.lng); } }
      history.pushState({}, '', '/search?' + np); run();
    });
    $('#geo').addEventListener('click', async () => {
      $('#geo-status').textContent = 'جاري تحديد موقعك...';
      try { const g = await H.geolocate(); H.setMyLocation(g); $('#city').value = ''; $('#area').value = ''; $('#geo-status').textContent = 'تم تحديد موقعك ✓';
        const np = new URLSearchParams({ q: $('#q').value.trim() || (H.qs('q') || ''), lat: g.lat, lng: g.lng }); history.pushState({}, '', '/search?' + np); run(); }
      catch (e) { $('#geo-status').textContent = ''; H.err(e); }
    });
    $('#results').addEventListener('click', async (e) => {
      const b = e.target.closest('button.add'); if (!b) return;
      b.disabled = true; await H.addToCart(+b.dataset.ph, +b.dataset.med, 1); b.disabled = false;
    });
    window.addEventListener('popstate', run);
    run();
  });
})();
