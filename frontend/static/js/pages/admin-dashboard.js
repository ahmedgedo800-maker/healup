(function () {
  const H = window.Healup;
  let range = '7';
  const card = (l, v, ch, icon, col) => `<div class="bg-white p-6 rounded-xl border border-slate-200 shadow-sm"><div class="flex justify-between mb-3"><div class="p-2 rounded-lg ${col}"><span class="material-symbols-outlined">${icon}</span></div><span class="text-xs font-bold h-fit px-2 py-1 rounded-full ${ch >= 0 ? 'text-emerald-600 bg-emerald-50' : 'text-red-600 bg-red-50'}">${H.pct(ch)}</span></div><p class="text-slate-500 text-sm">${l}</p><h3 class="text-2xl font-bold mt-1">${v}</h3></div>`;
  async function load() {
    let d; try { d = await H.get('/api/admin/dashboard?range=' + range); } catch (e) { return H.err(e); }
    const s = d.stats, max = Math.max(1, ...d.trend.map((x) => x.orders));
    document.getElementById('root').innerHTML = `<div><h1 class="text-2xl font-black">لوحة القيادة</h1><p class="text-slate-500 text-sm">نظرة عامة على أداء المنصة</p></div>
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">${card('إجمالي المرضى', H.num(s.patients), s.patients_change, 'group', 'bg-blue-50 text-blue-600')}${card('الصيدليات النشطة', H.num(s.pharmacies), s.pharmacies_change, 'storefront', 'bg-emerald-50 text-emerald-600')}
      ${card('طلبات اليوم', H.num(s.orders_today), s.orders_change, 'shopping_cart', 'bg-amber-50 text-amber-600')}${card('إجمالي الإيرادات', H.money(s.revenue), s.revenue_change, 'payments', 'bg-indigo-50 text-indigo-600')}</div>
    <div class="grid lg:grid-cols-3 gap-6"><div class="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-6"><div class="flex justify-between items-center mb-5"><h2 class="font-bold">الطلبات المستلمة</h2>
      <div class="flex bg-slate-100 rounded-lg p-1 text-sm"><button data-r="7" class="px-3 py-1 rounded-md font-bold ${range === '7' ? 'bg-white shadow text-primary' : 'text-slate-500'}">7 أيام</button><button data-r="30" class="px-3 py-1 rounded-md font-bold ${range === '30' ? 'bg-white shadow text-primary' : 'text-slate-500'}">30 يوم</button></div></div>
      <div class="flex items-end gap-1.5 h-56" dir="ltr">${d.trend.map((x) => `<div class="flex-1 flex flex-col items-center justify-end h-full gap-1 min-w-0" title="${H.esc(x.label)}: ${H.num(x.orders)} طلب"><span class="text-[10px] text-slate-500">${x.orders ? H.num(x.orders) : ''}</span><div class="w-full bg-primary/80 hover:bg-primary rounded-t" style="height:${Math.max(2, (x.orders / max) * 80)}%"></div><span class="text-[10px] text-slate-400 truncate w-full text-center">${H.esc(x.label)}</span></div>`).join('')}</div></div>
    <div class="bg-white rounded-xl border border-slate-200 p-6"><div class="flex justify-between mb-4"><h2 class="font-bold">أحدث الطلبات النشطة</h2><a href="/admin/orders" class="text-primary text-sm font-bold">عرض الكل</a></div>
      ${d.latest_orders.map((o) => `<div class="flex justify-between items-center py-3 border-b border-slate-50 last:border-0"><div><p class="font-bold text-sm">${H.esc(o.code)}</p><p class="text-xs text-slate-400">${H.ago(o.created_at)}</p></div>${H.statusBadge(o.status)}</div>`).join('') || '<p class="text-slate-400 text-sm">لا توجد طلبات</p>'}</div></div>
    <div class="bg-white rounded-xl border border-slate-200"><div class="p-5 border-b border-slate-100 flex justify-between"><h2 class="font-bold">طلبات انضمام الصيدليات الجديدة</h2><span class="bg-amber-100 text-amber-700 text-xs font-bold px-3 py-1 rounded-full">${H.num(d.pending_pharmacies.length)} قيد المراجعة</span></div>
      ${d.pending_pharmacies.length ? d.pending_pharmacies.map((p) => `<div class="flex flex-wrap items-center gap-4 p-5 border-b border-slate-50 last:border-0" data-id="${p.id}"><div class="flex-1 min-w-[200px]"><p class="font-bold">${H.esc(p.name)}</p><p class="text-xs text-slate-500">${H.esc(p.area)}، ${H.esc(p.city)} · ترخيص ${H.esc(p.license)} · ${H.ago(p.created_at)}</p></div>
        <button type="button" class="approve bg-emerald-600 text-white font-bold px-5 py-2 rounded-lg text-sm">قبول</button><button type="button" class="reject bg-red-50 text-red-600 border border-red-200 font-bold px-5 py-2 rounded-lg text-sm">رفض</button></div>`).join('') : H.empty('لا توجد طلبات انضمام معلقة', 'task_alt')}</div>`;
    document.querySelectorAll('[data-r]').forEach((b) => (b.onclick = () => { range = b.dataset.r; load(); }));
    document.querySelectorAll('[data-id]').forEach((row) => {
      const id = row.dataset.id;
      row.querySelector('.approve').onclick = async () => { try { await H.post(`/api/admin/pharmacies/${id}/status`, { status: 'active' }); H.toast('تم قبول الصيدلية وتفعيل حسابها'); load(); } catch (e) { H.err(e); } };
      row.querySelector('.reject').onclick = async () => { if (await H.confirm('هل تريد رفض طلب انضمام هذه الصيدلية؟', { ok: 'رفض', danger: true })) { try { await H.post(`/api/admin/pharmacies/${id}/status`, { status: 'rejected' }); H.toast('تم رفض الطلب'); load(); } catch (e) { H.err(e); } } };
    });
  }
  document.addEventListener('healup:ready', load);
})();
