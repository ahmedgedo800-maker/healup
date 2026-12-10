(function () {
  const H = window.Healup;
  document.addEventListener('healup:ready', async () => {
    const root = document.getElementById('root'), code = H.qs('id');
    if (!code) return (location.href = '/orders');
    let o; try { o = await H.get('/api/orders/' + encodeURIComponent(code)); } catch (e) { root.innerHTML = H.empty(e.message, 'error'); return; }
    const r = (l, v, c = '') => `<div class="flex justify-between text-sm ${c}"><span class="text-slate-500">${l}</span><span class="font-medium">${v}</span></div>`;
    const pick = o.delivery_type === 'pickup';
    root.innerHTML = `<nav class="text-sm text-slate-500 mb-4"><a href="/orders" class="hover:text-primary">طلباتي</a> / <span class="text-primary font-bold">${H.esc(o.code)}</span></nav>
    <div class="flex flex-wrap items-center justify-between gap-4 mb-6"><div><h1 class="text-3xl font-black">طلب رقم ${H.esc(o.code)}</h1><p class="text-slate-500 text-sm mt-1">تم الطلب في ${H.dt(o.created_at)}</p></div>
      <div class="flex gap-3">${H.statusBadge(o.status)}<a href="/invoice?id=${H.esc(o.code)}" class="bg-white border border-slate-200 font-bold px-4 py-2 rounded-xl flex items-center gap-1 text-sm"><span class="material-symbols-outlined text-base">receipt</span> الفاتورة</a>
      <button id="reorder" type="button" class="bg-primary text-white font-bold px-4 py-2 rounded-xl text-sm">إعادة الطلب</button></div></div>
    <div class="grid lg:grid-cols-3 gap-6"><div class="lg:col-span-2 space-y-6">
      <div class="bg-white rounded-2xl border border-slate-200 p-6"><h2 class="font-bold mb-4">الأدوية المطلوبة</h2>
        ${o.items.map((i) => `<div class="flex items-center gap-4 py-3 border-b border-slate-50 last:border-0"><div class="w-12 h-12 rounded-lg bg-primary/10 text-primary flex items-center justify-center"><span class="material-symbols-outlined">medication</span></div><div class="flex-1"><p class="font-bold">${H.esc(i.name)}</p><p class="text-xs text-slate-500">${H.num(i.qty)} × ${H.money(i.unit_price)}</p></div><span class="font-bold">${H.money(i.unit_price * i.qty)}</span></div>`).join('')}</div>
      <div class="bg-white rounded-2xl border border-slate-200 p-6"><h2 class="font-bold mb-4">سجل الطلب</h2>${o.events.map((e) => `<div class="flex gap-3 py-2 text-sm"><span class="material-symbols-outlined text-primary text-base mt-0.5">radio_button_checked</span><div><b>${H.statusLabel(e.status)}</b>${e.note ? ` — <span class="text-slate-500">${H.esc(e.note)}</span>` : ''}<div class="text-xs text-slate-400">${H.dt(e.at)}</div></div></div>`).join('')}</div></div>
    <div class="space-y-6"><div class="bg-white rounded-2xl border border-slate-200 p-6 space-y-3"><h2 class="font-bold mb-2">ملخص الدفع</h2>
      ${r('المجموع الفرعي', H.money(o.subtotal))}${o.discount ? r('الخصم' + (o.coupon ? ` (${H.esc(o.coupon)})` : ''), '− ' + H.money(o.discount), 'text-emerald-600') : ''}${r('رسوم التوصيل', o.delivery_fee ? H.money(o.delivery_fee) : 'مجاني')}${r('الضريبة', H.money(o.vat))}
      <div class="border-t border-slate-100 pt-3 flex justify-between"><span class="font-bold">الإجمالي</span><span class="font-black text-primary text-xl">${H.money(o.total)}</span></div>
      <p class="text-xs text-slate-500">${H.esc(o.payment_label)} — ${o.payment_status === 'paid' ? 'مدفوع' : o.payment_status === 'refunded' ? 'تم الاسترداد' : 'غير مدفوع'}</p></div>
    <div class="bg-white rounded-2xl border border-slate-200 p-6 text-sm space-y-3"><h2 class="font-bold">${pick ? 'الاستلام' : 'التوصيل'}</h2>
      <p>${H.esc(pick ? 'من ' + o.pharmacy.name : o.city + ' - ' + o.area + '، ' + o.address)}</p><p class="text-slate-500">${H.esc(o.recipient_name)} — ${H.esc(o.recipient_phone)}</p></div>
    <div class="bg-white rounded-2xl border border-slate-200 p-6 text-sm space-y-2"><h2 class="font-bold">الصيدلية</h2><p>${H.esc(o.pharmacy.name)}</p><p class="text-slate-500">${H.esc(o.pharmacy.area)}، ${H.esc(o.pharmacy.city)}</p>${o.pharmacy.phone ? `<a href="tel:${H.esc(o.pharmacy.phone)}" class="text-primary font-bold">اتصال بالصيدلية</a>` : ''}</div>
    <a href="/orders/track?id=${H.esc(o.code)}" class="block text-center bg-primary/10 text-primary font-bold py-3 rounded-xl">تتبع الطلب</a>
    ${o.can_cancel ? '<button id="cancel" type="button" class="w-full bg-red-50 text-red-600 font-bold py-3 rounded-xl">إلغاء الطلب</button>' : ''}</div></div>`;
    document.getElementById('reorder').onclick = async () => { try { await H.post(`/api/orders/${o.code}/reorder`); location.href = '/cart'; } catch (e) { H.err(e); } };
    const c = document.getElementById('cancel');
    if (c) c.onclick = async () => { if (await H.confirm('هل أنت متأكد من إلغاء هذا الطلب؟', { ok: 'نعم، إلغاء', danger: true })) { try { await H.post(`/api/orders/${o.code}/cancel`, {}); location.reload(); } catch (e) { H.err(e); } } };
  });
})();
