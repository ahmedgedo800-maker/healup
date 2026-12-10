(function () {
  const H = window.Healup;
  let timer;
  const evAt = (o, st) => { const e = o.events.filter((x) => x.status === st).pop(); return e ? H.time(e.at) + ' - ' + H.date(e.at) : ''; };

  function steps(o) {
    const pick = o.delivery_type === 'pickup', st = o.status;
    const rank = { pending: 0, confirmed: 1, preparing: 2, ready: 3, out_for_delivery: 3, delivered: 4 }[st];
    const list = [['تم استلام الطلب', 'receipt_long', st === 'pending' ? 'بانتظار تأكيد توفر الأدوية من الصيدلية' : evAt(o, 'pending')],
      ['تم تأكيد التوفر', 'verified', evAt(o, 'confirmed')],
      ['جاري التجهيز', 'inventory_2', evAt(o, 'preparing')],
      [pick ? 'جاهز للاستلام' : 'خرج للتوصيل', pick ? 'storefront' : 'local_shipping', evAt(o, pick ? 'ready' : 'out_for_delivery')],
      ['تم التسليم', 'task_alt', evAt(o, 'delivered')]];
    return list.map(([t, ic, sub], i) => {
      const done = rank !== undefined && i < rank || (rank === 4 && i === 4), active = i === rank && rank !== 4;
      return `<div class="flex gap-4"><div class="flex flex-col items-center"><div class="w-10 h-10 rounded-full flex items-center justify-center ${done ? 'bg-emerald-500 text-white' : active ? 'bg-primary text-white ring-4 ring-primary/20' : 'bg-slate-100 text-slate-400'}"><span class="material-symbols-outlined text-xl">${done ? 'check' : ic}</span></div>${i < list.length - 1 ? `<div class="w-0.5 flex-1 min-h-[28px] ${done ? 'bg-emerald-500' : 'bg-slate-200'}"></div>` : ''}</div>
        <div class="pb-6"><p class="font-bold ${active ? 'text-primary' : done ? 'text-slate-900' : 'text-slate-400'}">${t}</p><p class="text-xs text-slate-500 mt-0.5">${H.esc(sub)}</p></div></div>`;
    }).join('');
  }
  function render(o) {
    const root = document.getElementById('root');
    const bad = ['cancelled', 'unavailable'].includes(o.status), pick = o.delivery_type === 'pickup';
    const maps = o.lat ? `https://www.google.com/maps?q=${o.lat},${o.lng}` : '';
    const phMaps = o.pharmacy.lat ? `https://www.google.com/maps?q=${o.pharmacy.lat},${o.pharmacy.lng}` : '';
    root.innerHTML = `<div class="flex flex-wrap items-center justify-between gap-3 mb-6"><div><p class="text-sm text-slate-500">تتبع الطلب</p><h1 class="text-2xl font-black">${H.esc(o.code)}</h1></div>${H.statusBadge(o.status)}</div>
    ${bad ? `<div class="bg-red-50 border border-red-200 text-red-700 rounded-xl p-5 mb-6 font-bold">${o.status === 'unavailable' ? 'عذراً، لم نجد صيدلية متاحة لطلبك حالياً.' : 'تم إلغاء هذا الطلب.'} ${H.esc(o.cancel_reason || '')}</div>` : ''}
    <div class="grid lg:grid-cols-3 gap-6"><div class="lg:col-span-2 space-y-6">
      ${bad ? '' : `<div class="bg-white rounded-2xl border border-slate-200 p-6"><h2 class="font-bold mb-5">حالة الطلب</h2>${steps(o)}</div>`}
      ${o.events.some((e) => e.note && e.note.includes('تم تحويل')) ? `<div class="bg-amber-50 border border-amber-200 rounded-xl p-4 text-sm text-amber-800"><b>تحويل الطلب:</b> ${H.esc(o.events.filter((e) => e.note && e.note.includes('تم تحويل')).pop().note)}</div>` : ''}
      ${o.driver_name ? `<div class="bg-white rounded-2xl border border-slate-200 p-5 flex items-center gap-4"><div class="w-12 h-12 rounded-full bg-primary/10 text-primary flex items-center justify-center"><span class="material-symbols-outlined">person</span></div><div class="flex-1"><p class="text-xs text-slate-500">مندوب التوصيل</p><p class="font-bold">${H.esc(o.driver_name)}</p></div>${o.driver_phone ? `<a href="tel:${H.esc(o.driver_phone)}" class="bg-primary text-white font-bold px-5 py-2 rounded-xl flex items-center gap-1"><span class="material-symbols-outlined text-base">call</span> اتصال</a>` : ''}</div>` : ''}
      <div class="bg-white rounded-2xl border border-slate-200 p-6"><h2 class="font-bold mb-4">الأدوية</h2>${o.items.map((i) => `<div class="flex justify-between py-2 text-sm border-b border-slate-50 last:border-0"><span>${H.esc(i.name)} × ${i.qty}</span><span class="font-bold">${H.money(i.unit_price * i.qty)}</span></div>`).join('')}</div></div>
    <div class="space-y-6">
      <div class="bg-white rounded-2xl border border-slate-200 p-5 space-y-4 text-sm">
        <div><p class="text-xs text-slate-500">${pick ? 'الاستلام من' : 'عنوان التوصيل'}</p><p class="font-bold">${H.esc(pick ? o.pharmacy.name : o.city + ' - ' + o.area + '، ' + o.address)}</p>${(pick ? phMaps : maps) ? `<a class="text-primary font-bold text-xs" target="_blank" rel="noopener" href="${pick ? phMaps : maps}">فتح في الخرائط</a>` : ''}</div>
        <div><p class="text-xs text-slate-500">الصيدلية</p><p class="font-bold">${H.esc(o.pharmacy.name)}</p>${o.pharmacy.phone ? `<a class="text-primary font-bold text-xs" href="tel:${H.esc(o.pharmacy.phone)}">اتصال بالصيدلية</a>` : ''}</div>
        <div><p class="text-xs text-slate-500">المستلم</p><p class="font-bold">${H.esc(o.recipient_name)} — ${H.esc(o.recipient_phone)}</p></div>
        <div><p class="text-xs text-slate-500">الدفع</p><p class="font-bold">${H.esc(o.payment_label)}</p></div>
        <div class="border-t border-slate-100 pt-3 flex justify-between"><span class="font-bold">الإجمالي</span><span class="font-black text-primary text-lg">${H.money(o.total)}</span></div></div>
      <div class="flex flex-col gap-3"><a href="/order?id=${H.esc(o.code)}" class="text-center bg-white border border-slate-200 font-bold py-3 rounded-xl">تفاصيل الطلب والفاتورة</a>
        ${o.can_cancel ? '<button id="cancel-btn" type="button" class="bg-red-50 text-red-600 font-bold py-3 rounded-xl hover:bg-red-100">إلغاء الطلب</button>' : ''}
        <a href="/page/contact" class="text-center text-slate-500 text-sm">تحتاج مساعدة؟ تواصل مع الدعم</a></div></div></div>`;
    const cb = document.getElementById('cancel-btn');
    if (cb) cb.onclick = async () => {
      if (!(await H.confirm('هل أنت متأكد من إلغاء الطلب؟ سيتم رد المبلغ لو كنت دفعت أونلاين.', { ok: 'نعم، إلغاء الطلب', danger: true }))) return;
      try { await H.post(`/api/orders/${o.code}/cancel`, { reason: 'ألغاه العميل' }); H.toast('تم إلغاء الطلب'); load(); } catch (e) { H.err(e); }
    };
  }
  async function load() {
    const code = H.qs('id'); if (!code) return (location.href = '/orders');
    try {
      const o = await H.get('/api/orders/' + encodeURIComponent(code)); render(o);
      clearTimeout(timer); if (!['delivered', 'cancelled', 'unavailable'].includes(o.status)) timer = setTimeout(load, 15000);
    } catch (e) { document.getElementById('root').innerHTML = H.empty(e.message, 'error'); }
  }
  document.addEventListener('healup:ready', load);
})();
