(function () {
  const H = window.Healup, $ = (s) => document.querySelector(s);
  const TABS = [['all', 'الكل'], ['active', 'قيد التنفيذ'], ['delivered', 'المكتملة'], ['cancelled', 'الملغاة']];
  let cur = TABS.some((t) => t[0] === H.qs('status')) ? H.qs('status') : 'all';

  function tabs() {
    $('#tabs').innerHTML = TABS.map(([k, l]) => `<button type="button" data-tab="${k}" class="pb-4 text-sm ${k === cur ? 'font-bold text-primary border-b-2 border-primary' : 'font-medium text-slate-500 hover:text-slate-700'}">${l}</button>`).join('');
  }
  const card = (o) => `<div class="bg-white rounded-xl shadow-sm border border-slate-200 p-5 flex flex-col md:flex-row gap-6" data-code="${H.esc(o.code)}">
    <div class="h-24 w-24 rounded-lg bg-primary/5 flex items-center justify-center flex-shrink-0"><span class="material-symbols-outlined text-primary text-4xl">local_pharmacy</span></div>
    <div class="flex-grow flex flex-col gap-4">
      <div class="flex justify-between items-start"><div><span class="text-xs font-semibold text-slate-400">رقم الطلب</span><h3 class="text-lg font-bold">${H.esc(o.code)}</h3></div>${H.statusBadge(o.status)}</div>
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm text-slate-600">
        <div class="flex items-center gap-2"><span class="material-symbols-outlined text-sm">store</span>${H.esc(o.pharmacy.name)}</div>
        <div class="flex items-center gap-2"><span class="material-symbols-outlined text-sm">calendar_today</span>${H.date(o.created_at)}</div>
        <div class="flex items-center gap-2 font-bold text-slate-900"><span class="material-symbols-outlined text-sm">payments</span>${H.money(o.total)}</div></div>
      <div class="text-sm text-slate-500 border-t border-slate-100 pt-3"><b>المحتويات:</b> ${H.esc(o.items_text)}</div>
      <div class="flex flex-wrap gap-3 pt-2">
        ${['pending', 'confirmed', 'preparing', 'ready', 'out_for_delivery'].includes(o.status) ? `<a href="/orders/track?id=${H.esc(o.code)}" class="bg-primary text-white text-sm font-bold px-6 py-2 rounded-lg">تتبع الطلب</a>` : ''}
        <a href="/order?id=${H.esc(o.code)}" class="border border-slate-200 text-slate-700 text-sm font-bold px-6 py-2 rounded-lg hover:bg-slate-50">تفاصيل الطلب</a>
        ${['delivered', 'cancelled', 'unavailable'].includes(o.status) ? '<button type="button" class="reorder border border-primary text-primary text-sm font-bold px-6 py-2 rounded-lg hover:bg-primary/5">إعادة الطلب</button>' : ''}
        ${o.can_cancel ? '<button type="button" class="cancel text-red-600 text-sm font-bold px-4 py-2 rounded-lg hover:bg-red-50">إلغاء الطلب</button>' : ''}</div></div></div>`;

  async function load() {
    tabs(); H.loading($('#orders-list'));
    try {
      const r = await H.get('/api/orders?status=' + cur);
      $('#orders-list').innerHTML = r.items.length ? r.items.map(card).join('') : H.empty('لا توجد طلبات هنا بعد', 'receipt_long');
    } catch (e) { $('#orders-list').innerHTML = H.empty(e.message, 'error'); }
  }
  document.addEventListener('healup:ready', () => {
    load();
    document.addEventListener('click', async (e) => {
      const t = e.target.closest('[data-tab]'); if (t) { cur = t.dataset.tab; history.replaceState({}, '', cur === 'all' ? '/orders' : '/orders?status=' + cur); return load(); }
      const c = e.target.closest('[data-code]'); if (!c) return;
      if (e.target.closest('.reorder')) {
        try { const r = await H.post(`/api/orders/${c.dataset.code}/reorder`); H.toast(`تمت إضافة الأدوية من ${r.pharmacy}`); setTimeout(() => (location.href = '/cart'), 700); } catch (er) { H.err(er); }
      } else if (e.target.closest('.cancel')) {
        if (await H.confirm('هل أنت متأكد من إلغاء هذا الطلب؟', { ok: 'نعم، إلغاء الطلب', danger: true })) {
          try { await H.post(`/api/orders/${c.dataset.code}/cancel`, { reason: 'ألغاه العميل' }); H.toast('تم إلغاء الطلب'); load(); } catch (er) { H.err(er); }
        }
      }
    });
  });
})();
