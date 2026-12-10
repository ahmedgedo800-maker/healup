(function () {
  const H = window.Healup;
  const stat = (label, val, icon, ch, color) => `<div class="bg-white p-6 rounded-xl border border-slate-200 shadow-sm"><div class="flex items-center justify-between mb-4"><div class="p-2 rounded-lg ${color}"><span class="material-symbols-outlined">${icon}</span></div>${ch == null ? '' : `<span class="text-xs font-bold ${ch >= 0 ? 'text-emerald-600 bg-emerald-50' : 'text-red-600 bg-red-50'} px-2 py-1 rounded-full">${H.pct(ch)}</span>`}</div><p class="text-slate-500 text-sm font-medium">${label}</p><h3 class="text-2xl font-bold mt-1">${val}</h3></div>`;
  async function load() {
    let d; try { d = await H.get('/api/pharmacy/dashboard'); } catch (e) { return H.err(e); }
    const s = d.stats;
    document.getElementById('root').innerHTML = `<div><h1 class="text-2xl font-black">أهلاً، ${H.esc(d.pharmacy.name)}</h1><p class="text-slate-500 text-sm">نظرة سريعة على نشاط صيدليتك اليوم</p></div>
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">${stat('طلبات جديدة', H.num(s.new), 'pending_actions', null, 'bg-amber-50 text-amber-600')}${stat('طلبات قيد التنفيذ', H.num(s.in_progress), 'schedule', null, 'bg-blue-50 text-blue-600')}
      ${stat('مكتمل اليوم', H.num(s.completed_today), 'check_circle', s.completed_change, 'bg-emerald-50 text-emerald-600')}${stat('إيرادات آخر 7 أيام', H.money(s.revenue_week), 'payments', s.revenue_change, 'bg-indigo-50 text-indigo-600')}</div>
    ${s.low_stock ? `<a href="/pharmacy/inventory" class="block bg-orange-50 border border-orange-200 text-orange-800 rounded-xl p-4 text-sm font-bold">لديك ${H.num(s.low_stock)} صنف مخزونه منخفض أو نافد — راجع المخزون</a>` : ''}
    <div class="grid lg:grid-cols-3 gap-8"><div class="lg:col-span-2 space-y-4"><div class="flex items-center justify-between"><h2 class="text-lg font-bold">طلبات جديدة تحتاج تأكيد التوفر</h2><a href="/pharmacy/new-orders" class="text-primary text-sm font-bold">عرض الكل</a></div>
      ${d.new_orders.length ? d.new_orders.map((o) => window.PH.card(o)).join('') : H.empty('لا توجد طلبات جديدة الآن', 'inbox')}</div>
    <div class="space-y-4"><h2 class="text-lg font-bold">نشاط حالي</h2><div class="bg-white rounded-xl border border-slate-200 divide-y divide-slate-100">
      ${d.activity.length ? d.activity.map((o) => `<div class="p-4"><div class="flex justify-between"><b class="text-sm">${H.esc((o.customer || {}).name || o.recipient_name)}</b>${H.statusBadge(o.status)}</div><p class="text-xs text-slate-500 my-1">${H.esc(o.code)} · ${H.ago(o.updated_at)}</p><div class="flex gap-2 mt-2">${window.PH.actionButtons(o)}<button type="button" data-show="${H.esc(o.code)}" class="px-3 py-2 rounded-lg text-sm font-bold border border-slate-200">التفاصيل</button></div></div>`).join('') : '<p class="p-6 text-center text-slate-400 text-sm">لا يوجد نشاط حالياً</p>'}</div>
      <div class="grid grid-cols-2 gap-4"><a href="/pharmacy/inventory" class="bg-primary text-white rounded-xl p-5 text-center font-bold"><span class="material-symbols-outlined block text-3xl mb-1">add_box</span>إضافة مخزون</a>
      <a href="/page/contact" class="bg-white border border-slate-200 rounded-xl p-5 text-center font-bold"><span class="material-symbols-outlined block text-3xl mb-1 text-primary">support_agent</span>الدعم الفني</a></div></div></div>`;
  }
  document.addEventListener('healup:ready', () => { load(); document.addEventListener('ph:changed', load); setInterval(load, 45000); });
})();
