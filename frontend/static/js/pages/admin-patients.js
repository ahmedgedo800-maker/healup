(function () {
  const H = window.Healup;
  const st = { q: '', status: '', page: 1 };
  function shell() {
    document.getElementById('root').innerHTML = `<div><h1 class="text-2xl font-black">إدارة المرضى</h1><p class="text-slate-500 text-sm">عرض وإدارة حسابات العملاء</p></div><div id="stats" class="grid grid-cols-2 lg:grid-cols-4 gap-4"></div>
      <div class="bg-white p-4 rounded-xl border border-slate-200 flex flex-wrap gap-3"><input id="q" placeholder="بحث بالاسم أو البريد أو الهاتف أو رقم المريض" class="flex-1 min-w-[220px] rounded-lg border border-slate-200 px-4 py-2.5">
        <select id="status" class="rounded-lg border border-slate-200 px-3 py-2.5"><option value="">كل الحسابات</option><option value="active">نشط</option><option value="inactive">معطّل</option></select></div>
      <div class="bg-white rounded-xl border border-slate-200 overflow-x-auto"><table class="w-full text-sm"><thead class="bg-slate-50 text-slate-500"><tr><th class="p-3 text-right">المريض</th><th class="p-3 text-right">رقم المريض</th><th class="p-3 text-right">الهاتف</th><th class="p-3 text-right">الطلبات</th><th class="p-3 text-right">الحالة</th><th class="p-3 text-right">الإجراءات</th></tr></thead><tbody id="tb"></tbody></table></div><div id="pager"></div>`;
    const q = document.getElementById('q'); q.oninput = H.debounce(() => { st.q = q.value.trim(); st.page = 1; load(); });
    document.getElementById('status').onchange = (e) => { st.status = e.target.value; st.page = 1; load(); };
  }
  async function load() {
    const qs = new URLSearchParams({ page: st.page }); ['q', 'status'].forEach((k) => st[k] && qs.set(k, st[k]));
    try {
      const r = await H.get('/api/admin/patients?' + qs), s = r.stats;
      document.getElementById('stats').innerHTML = [['إجمالي المرضى', H.num(s.total)], ['الحسابات النشطة', `${H.num(s.active)} (${H.num(s.active_pct)}%)`], ['مسجلون آخر 30 يوم', H.num(s.new_30d)], ['معدل الطلبات اليومي', H.num(s.orders_per_day)]].map(([l, v]) => `<div class="bg-white p-5 rounded-xl border border-slate-200"><p class="text-sm text-slate-500">${l}</p><h3 class="text-xl font-bold">${v}</h3></div>`).join('');
      document.getElementById('tb').innerHTML = r.items.length ? r.items.map((u) => `<tr class="border-t border-slate-100" data-id="${u.id}"><td class="p-3"><b>${H.esc(u.name)}</b><div class="text-xs text-slate-400">${H.esc(u.email)}</div></td><td class="p-3">${H.esc(u.code)}</td><td class="p-3">${H.esc(u.phone || '-')}</td><td class="p-3">${H.num(u.orders)}</td>
        <td class="p-3"><span class="px-2.5 py-1 rounded-full text-xs font-bold ${u.active ? 'bg-emerald-100 text-emerald-700' : 'bg-red-100 text-red-700'}">${u.active ? 'نشط' : 'معطّل'}</span></td><td class="p-3"><div class="flex gap-3 font-bold"><button type="button" class="view text-slate-600">عرض</button><button type="button" class="edit text-primary">تعديل</button></div></td></tr>`).join('')
        : `<tr><td colspan="6">${H.empty('لا يوجد مرضى مطابقون', 'group')}</td></tr>`;
      H.pager(document.getElementById('pager'), r, (p) => { st.page = p; load(); });
    } catch (e) { H.err(e); }
  }
  document.addEventListener('healup:ready', () => {
    shell(); load();
    document.getElementById('tb').addEventListener('click', async (e) => {
      const tr = e.target.closest('tr[data-id]'); if (!tr) return; const id = tr.dataset.id, u = await H.get('/api/admin/patients/' + id);
      if (e.target.closest('.view')) {
        const r = (l, v) => `<div class="flex justify-between py-2 border-b border-slate-50 text-sm"><span class="text-slate-500">${l}</span><span class="font-medium">${v}</span></div>`;
        H.modal({ title: u.name, html: r('رقم المريض', H.esc(u.code)) + r('البريد', H.esc(u.email)) + r('الهاتف', H.esc(u.phone || '-')) + r('تاريخ الميلاد', H.esc(u.birth_date || '-')) + r('فصيلة الدم', H.esc(u.blood_type || '-')) + r('تاريخ التسجيل', H.date(u.created_at)) + r('عدد الطلبات', H.num(u.orders)) + r('إجمالي المشتريات', H.money(u.spent)) + r('العناوين', u.addresses.map((a) => H.esc(a.label + ': ' + a.area)).join('، ') || '-'), actions: [{ label: 'إغلاق', value: null }] });
      } else if (e.target.closest('.edit')) {
        const r = await H.modal({ title: 'تعديل بيانات المريض', html: H.field('الاسم', 'name', u.name) + H.field('البريد الإلكتروني', 'email', u.email, 'email') + H.field('الهاتف', 'phone', u.phone || '', 'tel') + H.select('حالة الحساب', 'active', [{ value: 'true', label: 'نشط' }, { value: 'false', label: 'معطّل' }], String(!!u.active)),
          actions: [{ label: 'حفظ', primary: true, value: 'ok', onClick: async (w) => { const d = H.formData(w); d.active = d.active === 'true'; await H.put('/api/admin/patients/' + id, d); } }, { label: 'إلغاء', value: null }] });
        if (r === 'ok') { H.toast('تم تحديث بيانات المريض'); load(); }
      }
    });
  });
})();
