(function () {
  const H = window.Healup;
  let data;
  const BT = ['', 'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-'];
  const KIND = { home: 'home', work: 'work', other: 'location_on' };

  function render() {
    const u = data.user, root = document.getElementById('root');
    root.className = 'w-full max-w-4xl space-y-6';
    root.innerHTML = `<div class="bg-white rounded-2xl border border-slate-200 p-6 flex flex-wrap items-center gap-5">
      <div class="w-20 h-20 rounded-full bg-primary/10 text-primary flex items-center justify-center text-3xl font-black">${H.esc((u.name || '?').trim()[0])}</div>
      <div class="flex-1"><h1 class="text-2xl font-black">${H.esc(u.name)}</h1><p class="text-slate-500 text-sm">رقم المريض: ${H.esc(u.code)} · ${H.num(data.stats.orders)} طلب</p></div>
      <a href="/orders" class="bg-primary/10 text-primary font-bold px-5 py-2 rounded-xl">طلباتي</a></div>
    <form id="pform" class="bg-white rounded-2xl border border-slate-200 p-6" id="basic"><h2 class="font-bold text-lg mb-4 flex items-center gap-2"><span class="material-symbols-outlined text-primary">person</span> البيانات الأساسية</h2>
      <div class="grid md:grid-cols-2 gap-x-5">${H.field('الاسم بالكامل', 'name', u.name)}${H.field('البريد الإلكتروني', 'email', u.email, 'email')}${H.field('رقم الهاتف', 'phone', u.phone || '', 'tel')}${H.field('تاريخ الميلاد', 'birth_date', u.birth_date || '', 'date')}
      ${H.select('فصيلة الدم', 'blood_type', BT.map((b) => ({ value: b, label: b || 'غير محددة' })), u.blood_type || '')}</div>
      <div id="perr" class="text-red-600 text-sm font-bold mb-3 hidden"></div>
      <div class="flex gap-3 mt-2"><button class="bg-primary text-white font-bold px-6 py-2.5 rounded-xl" type="submit">حفظ التغييرات</button><button type="button" id="reset" class="bg-slate-100 font-bold px-6 py-2.5 rounded-xl">إلغاء</button></div></form>
    <div class="bg-white rounded-2xl border border-slate-200 p-6"><div class="flex items-center justify-between mb-4"><h2 class="font-bold text-lg flex items-center gap-2"><span class="material-symbols-outlined text-primary">location_on</span> العناوين المسجلة</h2>
      <button type="button" id="add-addr" class="text-primary font-bold text-sm">+ إضافة عنوان</button></div>
      <div class="space-y-3">${data.addresses.length ? data.addresses.map((a) => `<div class="flex items-center gap-4 p-4 border border-slate-100 rounded-xl"><span class="material-symbols-outlined text-primary">${KIND[a.kind] || 'location_on'}</span>
        <div class="flex-1"><p class="font-bold">${H.esc(a.label)}</p><p class="text-sm text-slate-500">${H.esc(a.city)} - ${H.esc(a.area)}، ${H.esc(a.street)}</p></div>
        <button type="button" class="del-addr text-red-500 hover:bg-red-50 rounded-lg p-1" data-id="${a.id}" aria-label="حذف العنوان"><span class="material-symbols-outlined">delete</span></button></div>`).join('') : '<p class="text-slate-400 text-sm">لم تضف أي عنوان بعد.</p>'}</div></div>
    <div class="bg-white rounded-2xl border border-slate-200 p-6"><h2 class="font-bold text-lg mb-4 flex items-center gap-2"><span class="material-symbols-outlined text-primary">shield</span> الأمان</h2>
      <div class="flex items-center justify-between"><div><p class="font-bold">كلمة المرور</p><p class="text-sm text-slate-500">يُنصح بتغييرها بشكل دوري</p></div><button type="button" id="chg-pw" class="bg-slate-100 font-bold px-5 py-2 rounded-xl">تغيير كلمة المرور</button></div></div>
    <button type="button" id="logout2" class="text-red-600 font-bold">تسجيل الخروج</button>`;

    document.getElementById('reset').onclick = render;
    document.getElementById('logout2').onclick = () => H.logout('customer');
    document.getElementById('pform').onsubmit = async (e) => {
      e.preventDefault(); const d = H.formData(e.target), er = document.getElementById('perr'); er.classList.add('hidden');
      try { const r = await H.put('/api/me/profile', d); H.setSession(H.token(), r.user); data.user = r.user; H.toast('تم حفظ التغييرات'); render(); }
      catch (x) { er.textContent = x.message; er.classList.remove('hidden'); er.style.display = 'block'; }
    };
    document.querySelectorAll('.del-addr').forEach((b) => (b.onclick = async () => {
      if (await H.confirm('حذف هذا العنوان؟', { ok: 'حذف', danger: true })) { try { await H.del('/api/me/addresses/' + b.dataset.id); await load(); H.toast('تم حذف العنوان'); } catch (x) { H.err(x); } }
    }));
    document.getElementById('add-addr').onclick = async () => {
      const cities = await H.locations();
      const r = await H.modal({ title: 'إضافة عنوان', html: H.field('اسم العنوان (مثال: المنزل)', 'label') + H.select('النوع', 'kind', [{ value: 'home', label: 'المنزل' }, { value: 'work', label: 'العمل' }, { value: 'other', label: 'آخر' }], 'home') +
        H.select('المحافظة', 'city', cities.map((c) => c.name), cities[0].name) + '<label class="block mb-3"><span class="block text-sm font-bold mb-1">الحي</span><select name="area" class="w-full rounded-xl border border-slate-300 px-3 py-2.5"></select></label>' + H.field('الشارع ورقم العقار', 'street'),
        onOpen: (w) => { const cs = w.querySelector('[name=city]'), as = w.querySelector('[name=area]'); const f = () => { as.innerHTML = cities.find((c) => c.name === cs.value).areas.map((a) => `<option>${H.esc(a.name)}</option>`).join(''); }; cs.onchange = f; f(); },
        actions: [{ label: 'حفظ', primary: true, value: 'ok', onClick: async (w) => { await H.post('/api/me/addresses', H.formData(w)); } }, { label: 'إلغاء', value: null }] });
      if (r === 'ok') { await load(); H.toast('تمت إضافة العنوان'); }
    };
    document.getElementById('chg-pw').onclick = async () => {
      const r = await H.modal({ title: 'تغيير كلمة المرور', html: H.field('كلمة المرور الحالية', 'current', '', 'password') + H.field('كلمة المرور الجديدة (8 أحرف على الأقل بحروف وأرقام)', 'new', '', 'password'),
        actions: [{ label: 'تغيير', primary: true, value: 'ok', onClick: async (w) => { await H.post('/api/auth/change-password', H.formData(w)); } }, { label: 'إلغاء', value: null }] });
      if (r === 'ok') H.toast('تم تغيير كلمة المرور');
    };
  }
  async function load() { data = await H.get('/api/me/profile'); render(); }
  document.addEventListener('healup:ready', () => load().catch(H.err));
})();
