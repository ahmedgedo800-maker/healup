(function () {
  const H = window.Healup;
  const st = { q: '', city: '', status: '', page: 1 };
  const BADGE = { active: 'bg-emerald-100 text-emerald-700', inactive: 'bg-slate-100 text-slate-600', pending: 'bg-amber-100 text-amber-700', rejected: 'bg-red-100 text-red-700' };
  let cities = [];

  function phForm(p = {}, creating = false) {
    return `<div class="grid grid-cols-2 gap-x-4">${H.field('اسم الصيدلية', 'name', p.name || '')}${H.field('اسم الصيدلي', 'pharmacist', p.pharmacist || '')}${H.field('رقم الترخيص', 'license', p.license || '')}${H.field('رقم الهاتف', 'phone', p.phone || '', 'tel')}
      ${H.select('المحافظة', 'city', cities.map((c) => c.name), p.city || cities[0].name)}<label class="block mb-3"><span class="block text-sm font-bold mb-1">الحي</span><select name="area" class="w-full rounded-xl border border-slate-300 px-3 py-2.5"></select></label></div>
      ${H.field('العنوان بالتفصيل', 'address', p.address || '')}${creating ? '<div class="grid grid-cols-2 gap-x-4">' + H.field('البريد الإلكتروني للحساب', 'email', '', 'email') + H.field('كلمة مرور مؤقتة', 'password', '', 'password') + '</div>' : ''}`;
  }
  const areaWire = (w, area) => { const cs = w.querySelector('[name=city]'), as = w.querySelector('[name=area]'); const f = (a) => { as.innerHTML = cities.find((c) => c.name === cs.value).areas.map((x) => `<option ${x.name === a ? 'selected' : ''}>${H.esc(x.name)}</option>`).join(''); }; cs.onchange = () => f(); f(area); };

  function shell() {
    document.getElementById('root').innerHTML = `<div class="flex flex-wrap items-center justify-between gap-3"><div><h1 class="text-2xl font-black">إدارة الصيدليات</h1><p class="text-slate-500 text-sm">متابعة الصيدليات المسجلة وحالاتها</p></div>
      <button id="add" type="button" class="bg-primary text-white font-bold px-5 py-2.5 rounded-xl flex items-center gap-1"><span class="material-symbols-outlined">add</span> إضافة صيدلية جديدة</button></div>
      <div id="stats" class="grid grid-cols-3 gap-4"></div>
      <div class="bg-white p-4 rounded-xl border border-slate-200 flex flex-wrap gap-3"><input id="q" placeholder="بحث بالاسم أو الترخيص أو المنطقة" class="flex-1 min-w-[220px] rounded-lg border border-slate-200 px-4 py-2.5" value="${H.esc(st.q)}">
        <select id="city" class="rounded-lg border border-slate-200 px-3 py-2.5"><option value="">كل المحافظات</option>${cities.map((c) => `<option>${H.esc(c.name)}</option>`).join('')}</select>
        <select id="status" class="rounded-lg border border-slate-200 px-3 py-2.5"><option value="">كل الحالات</option><option value="active">نشط</option><option value="inactive">غير نشط</option><option value="pending">قيد المراجعة</option><option value="rejected">مرفوضة</option></select></div>
      <div class="bg-white rounded-xl border border-slate-200 overflow-x-auto"><table class="w-full text-sm"><thead class="bg-slate-50 text-slate-500"><tr><th class="p-3 text-right">الصيدلية</th><th class="p-3 text-right">الترخيص</th><th class="p-3 text-right">الموقع</th><th class="p-3 text-right">الحالة</th><th class="p-3 text-right">الإجراءات</th></tr></thead><tbody id="tb"></tbody></table></div><div id="pager"></div>`;
    const q = document.getElementById('q'); q.oninput = H.debounce(() => { st.q = q.value.trim(); st.page = 1; load(); });
    document.getElementById('city').onchange = (e) => { st.city = e.target.value; st.page = 1; load(); };
    document.getElementById('status').onchange = (e) => { st.status = e.target.value; st.page = 1; load(); };
    document.getElementById('add').onclick = async () => {
      const r = await H.modal({ title: 'إضافة صيدلية جديدة', size: 'max-w-2xl', html: phForm({}, true), onOpen: (w) => areaWire(w),
        actions: [{ label: 'إضافة', primary: true, value: 'ok', onClick: async (w) => { await H.post('/api/admin/pharmacies', H.formData(w)); } }, { label: 'إلغاء', value: null }] });
      if (r === 'ok') { H.toast('تمت إضافة الصيدلية'); load(); }
    };
  }
  async function load() {
    const qs = new URLSearchParams({ page: st.page }); ['q', 'city', 'status'].forEach((k) => st[k] && qs.set(k, st[k]));
    try {
      const r = await H.get('/api/admin/pharmacies?' + qs);
      document.getElementById('stats').innerHTML = [['إجمالي الصيدليات', r.stats.total, ''], ['صيدليات نشطة', r.stats.active, 'text-emerald-600'], ['قيد المراجعة', r.stats.pending, 'text-amber-600']].map(([l, v, c]) => `<div class="bg-white p-5 rounded-xl border border-slate-200"><p class="text-sm text-slate-500">${l}</p><h3 class="text-2xl font-bold ${c}">${H.num(v)}</h3></div>`).join('');
      document.getElementById('tb').innerHTML = r.items.length ? r.items.map((p) => `<tr class="border-t border-slate-100" data-id="${p.id}"><td class="p-3"><b>${H.esc(p.name)}</b><div class="text-xs text-slate-400">${H.esc(p.pharmacist || '')} · ${H.esc(p.email)}</div></td><td class="p-3">${H.esc(p.license)}</td><td class="p-3">${H.esc(p.area)}، ${H.esc(p.city)}</td>
        <td class="p-3"><span class="px-2.5 py-1 rounded-full text-xs font-bold ${BADGE[p.status]}">${p.status_label}</span></td>
        <td class="p-3"><div class="flex flex-wrap gap-3 text-sm font-bold"><button type="button" class="view text-slate-600">عرض</button><button type="button" class="edit text-primary">تعديل</button>
        ${p.status === 'pending' ? '<button type="button" class="st text-emerald-600" data-s="active">قبول</button><button type="button" class="st text-red-600" data-s="rejected">رفض</button>' : p.status === 'active' ? '<button type="button" class="st text-orange-600" data-s="inactive">تعطيل</button>' : '<button type="button" class="st text-emerald-600" data-s="active">تفعيل</button>'}</div></td></tr>`).join('')
        : `<tr><td colspan="5">${H.empty('لا توجد صيدليات مطابقة', 'storefront')}</td></tr>`;
      H.pager(document.getElementById('pager'), r, (p) => { st.page = p; load(); });
    } catch (e) { H.err(e); }
  }
  document.addEventListener('healup:ready', async () => {
    cities = await H.locations(); shell(); load();
    document.getElementById('tb').addEventListener('click', async (e) => {
      const tr = e.target.closest('tr[data-id]'); if (!tr) return; const id = tr.dataset.id;
      if (e.target.closest('.view')) {
        const p = await H.get('/api/admin/pharmacies/' + id); const r = (l, v) => `<div class="flex justify-between py-2 border-b border-slate-50 text-sm"><span class="text-slate-500">${l}</span><span class="font-medium">${v}</span></div>`;
        H.modal({ title: p.name, html: r('الصيدلي', H.esc(p.pharmacist || '-')) + r('البريد', H.esc(p.email)) + r('الهاتف', H.esc(p.phone || '-')) + r('الترخيص', H.esc(p.license)) + r('العنوان', H.esc(`${p.city} - ${p.area}، ${p.address || ''}`)) + r('الحالة', p.status_label) + r('عدد الطلبات', H.num(p.orders)) + r('إجمالي المبيعات المسلّمة', H.money(p.revenue)) + r('أصناف المخزون', H.num(p.inventory)), actions: [{ label: 'إغلاق', value: null }] });
      } else if (e.target.closest('.edit')) {
        const p = await H.get('/api/admin/pharmacies/' + id);
        const r = await H.modal({ title: 'تعديل الصيدلية', size: 'max-w-2xl', html: phForm(p), onOpen: (w) => areaWire(w, p.area),
          actions: [{ label: 'حفظ', primary: true, value: 'ok', onClick: async (w) => { await H.put('/api/admin/pharmacies/' + id, H.formData(w)); } }, { label: 'إلغاء', value: null }] });
        if (r === 'ok') { H.toast('تم حفظ التعديلات'); load(); }
      } else if (e.target.closest('.st')) {
        const s = e.target.closest('.st').dataset.s, lab = { active: 'تفعيل', inactive: 'تعطيل', rejected: 'رفض' }[s];
        if (await H.confirm(`هل تريد ${lab} هذه الصيدلية؟`, { ok: lab, danger: s !== 'active' })) { try { await H.post(`/api/admin/pharmacies/${id}/status`, { status: s }); H.toast('تم تحديث الحالة'); load(); } catch (er) { H.err(er); } }
      }
    });
  });
})();
