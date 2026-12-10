(function () {
  const H = window.Healup;
  const st = { period: 'month', city: '', pharmacy: '', page: 1 };
  let filters = null;
  const card = (l, v, ch, icon, col) => `<div class="bg-white p-6 rounded-xl border border-slate-200 shadow-sm"><div class="flex justify-between mb-3"><div class="p-2 rounded-lg ${col}"><span class="material-symbols-outlined">${icon}</span></div><span class="text-xs font-bold h-fit px-2 py-1 rounded-full ${ch >= 0 ? 'text-emerald-600 bg-emerald-50' : 'text-red-600 bg-red-50'}">${H.pct(ch)}</span></div><p class="text-slate-500 text-sm">${l}</p><h3 class="text-2xl font-bold mt-1">${v}</h3></div>`;
  const TX = { completed: 'bg-emerald-100 text-emerald-700', processing: 'bg-amber-100 text-amber-700', failed: 'bg-red-100 text-red-700' };
  const qs = () => { const p = new URLSearchParams({ period: st.period, page: st.page }); if (st.city) p.set('city', st.city); if (st.pharmacy) p.set('pharmacy', st.pharmacy); return p; };

  async function load() {
    let d; try { d = await H.get('/api/admin/finance?' + qs()); } catch (e) { return H.err(e); }
    filters = filters || d.filters; const s = d.stats, mmax = Math.max(1, ...d.monthly.map((m) => m.value)), cmax = Math.max(1, ...d.by_city.map((c) => c.value));
    document.getElementById('root').innerHTML = `<div class="flex flex-wrap items-center justify-between gap-3"><div><h1 class="text-2xl font-black">التقارير المالية</h1><p class="text-slate-500 text-sm">الإيرادات والمعاملات (الطلبات المسلّمة) — رسوم المنصة ${H.num(d.fee_percent)}% من قيمة الأدوية</p></div>
      <button id="export" type="button" class="bg-primary text-white font-bold px-5 py-2.5 rounded-xl flex items-center gap-1"><span class="material-symbols-outlined">download</span> تصدير التقرير (CSV)</button></div>
    <div class="bg-white p-4 rounded-xl border border-slate-200 flex flex-wrap gap-3">
      <select id="f-period" class="rounded-lg border border-slate-200 px-3 py-2.5">${[['week', 'آخر 7 أيام'], ['month', 'آخر 30 يوم'], ['quarter', 'آخر 90 يوم'], ['year', 'آخر سنة']].map(([v, l]) => `<option value="${v}" ${v === st.period ? 'selected' : ''}>${l}</option>`).join('')}</select>
      <select id="f-city" class="rounded-lg border border-slate-200 px-3 py-2.5"><option value="">كل المحافظات</option>${filters.cities.map((c) => `<option ${c === st.city ? 'selected' : ''}>${H.esc(c)}</option>`).join('')}</select>
      <select id="f-ph" class="rounded-lg border border-slate-200 px-3 py-2.5 max-w-xs"><option value="">كل الصيدليات</option>${filters.pharmacies.map((p) => `<option value="${p.id}" ${String(p.id) === String(st.pharmacy) ? 'selected' : ''}>${H.esc(p.name)}</option>`).join('')}</select></div>
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">${card('إجمالي المبيعات', H.money(s.sales), s.sales_change, 'payments', 'bg-blue-50 text-blue-600')}${card('صافي أرباح المنصة', H.money(s.net), s.net_change, 'account_balance', 'bg-emerald-50 text-emerald-600')}${card('رسوم المنصة', H.money(s.fees), s.fees_change, 'percent', 'bg-amber-50 text-amber-600')}${card('عدد المعاملات', H.num(s.transactions), s.transactions_change, 'receipt_long', 'bg-indigo-50 text-indigo-600')}</div>
    <p class="text-xs text-slate-400 -mt-3">صافي الأرباح = رسوم المنصة + رسوم التوصيل المحصّلة.</p>
    <div class="grid lg:grid-cols-3 gap-6"><div class="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-6"><h2 class="font-bold mb-5">المبيعات الشهرية (آخر 6 أشهر)</h2><div class="flex items-end gap-4 h-56" dir="ltr">${d.monthly.map((m) => `<div class="flex-1 flex flex-col items-center justify-end h-full gap-1" title="${H.money(m.value)}"><span class="text-[10px] text-slate-500">${m.value ? H.num(Math.round(m.value)) : ''}</span><div class="w-full bg-primary/80 hover:bg-primary rounded-t" style="height:${Math.max(2, (m.value / mmax) * 78)}%"></div><span class="text-xs text-slate-400">${m.label}</span></div>`).join('')}</div></div>
      <div class="bg-white rounded-xl border border-slate-200 p-6"><h2 class="font-bold mb-5">المبيعات حسب المحافظة</h2>${d.by_city.length ? d.by_city.map((c) => `<div class="mb-4"><div class="flex justify-between text-sm mb-1"><span>${H.esc(c.city)}</span><b>${H.money(c.value)}</b></div><div class="h-2 bg-slate-100 rounded-full"><div class="h-2 bg-primary rounded-full" style="width:${(c.value / cmax) * 100}%"></div></div></div>`).join('') : '<p class="text-slate-400 text-sm">لا توجد بيانات</p>'}
        <h3 class="font-bold mt-6 mb-3 text-sm">أعلى الصيدليات مبيعاً</h3>${d.top_pharmacies.map((p, i) => `<div class="flex justify-between text-sm py-1.5"><span>${i + 1}. ${H.esc(p.name)}</span><b>${H.money(p.value)}</b></div>`).join('') || '<p class="text-slate-400 text-sm">—</p>'}</div></div>
    <div class="bg-white rounded-xl border border-slate-200"><div class="p-5 border-b border-slate-100 font-bold">أحدث المعاملات</div><div class="overflow-x-auto"><table class="w-full text-sm"><thead class="bg-slate-50 text-slate-500"><tr><th class="p-3 text-right">رقم المعاملة</th><th class="p-3 text-right">الطلب</th><th class="p-3 text-right">التاريخ</th><th class="p-3 text-right">الصيدلية</th><th class="p-3 text-right">المبلغ</th><th class="p-3 text-right">الحالة</th></tr></thead><tbody>
      ${d.transactions.length ? d.transactions.map((t) => `<tr class="border-t border-slate-100"><td class="p-3 font-bold">${H.esc(t.code)}</td><td class="p-3">${H.esc(t.order)}</td><td class="p-3 text-slate-500">${H.dt(t.date)}</td><td class="p-3">${H.esc(t.pharmacy)}</td><td class="p-3 font-bold">${H.money(t.amount)}</td><td class="p-3"><span class="px-2.5 py-1 rounded-full text-xs font-bold ${TX[t.status]}">${t.status_label}</span></td></tr>`).join('') : '<tr><td colspan="6" class="p-8 text-center text-slate-400">لا توجد معاملات</td></tr>'}</tbody></table></div><div id="pager" class="p-4"></div></div>`;
    const re = () => { st.page = 1; load(); };
    document.getElementById('f-period').onchange = (e) => { st.period = e.target.value; re(); };
    document.getElementById('f-city').onchange = (e) => { st.city = e.target.value; re(); };
    document.getElementById('f-ph').onchange = (e) => { st.pharmacy = e.target.value; re(); };
    H.pager(document.getElementById('pager'), d, (p) => { st.page = p; load(); });
    document.getElementById('export').onclick = async () => {
      try {
        const p = qs(); p.delete('page'); p.delete('period');
        const res = await H.api('GET', '/api/admin/finance/export?' + p, undefined, { raw: true });
        if (!res.ok) throw new Error('تعذر تصدير التقرير');
        const url = URL.createObjectURL(await res.blob()), a = document.createElement('a');
        a.href = url; a.download = 'healup-finance-report.csv'; document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url); H.toast('تم تنزيل التقرير');
      } catch (e) { H.err(e); }
    };
  }
  document.addEventListener('healup:ready', load);
})();
