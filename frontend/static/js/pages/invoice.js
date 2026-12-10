(function () {
  const H = window.Healup;
  document.addEventListener('healup:ready', async () => {
    const root = document.getElementById('root'), code = H.qs('id');
    if (!code) return (location.href = '/orders');
    let o; try { o = await H.get('/api/orders/' + encodeURIComponent(code)); } catch (e) { root.innerHTML = H.empty(e.message, 'error'); return; }
    root.innerHTML = `<div class="bg-white rounded-2xl border border-slate-200 p-8">
      <div class="flex justify-between items-start border-b border-slate-100 pb-5 mb-5"><div><div class="text-primary font-black text-2xl">Healup</div><p class="text-sm text-slate-500">فاتورة ضريبية مبسطة</p></div>
        <div class="text-left text-sm"><p class="font-bold">فاتورة ${H.esc(o.code)}</p><p class="text-slate-500">${H.dt(o.created_at)}</p></div></div>
      <div class="grid grid-cols-2 gap-6 text-sm mb-6"><div><p class="text-slate-500 text-xs">الصيدلية</p><p class="font-bold">${H.esc(o.pharmacy.name)}</p><p>${H.esc(o.pharmacy.area)}، ${H.esc(o.pharmacy.city)}</p></div>
        <div><p class="text-slate-500 text-xs">العميل</p><p class="font-bold">${H.esc(o.recipient_name)}</p><p>${H.esc(o.recipient_phone)}</p></div></div>
      <table class="w-full text-sm mb-6"><thead><tr class="bg-slate-50 text-slate-500"><th class="p-2 text-right">الصنف</th><th class="p-2">الكمية</th><th class="p-2">السعر</th><th class="p-2 text-left">الإجمالي</th></tr></thead>
        <tbody>${o.items.map((i) => `<tr class="border-b border-slate-50"><td class="p-2">${H.esc(i.name)}</td><td class="p-2 text-center">${H.num(i.qty)}</td><td class="p-2 text-center">${H.money(i.unit_price)}</td><td class="p-2 text-left">${H.money(i.qty * i.unit_price)}</td></tr>`).join('')}</tbody></table>
      <div class="w-64 mr-auto text-sm space-y-2"><div class="flex justify-between"><span>المجموع الفرعي</span><span>${H.money(o.subtotal)}</span></div>
        ${o.discount ? `<div class="flex justify-between text-emerald-600"><span>الخصم</span><span>− ${H.money(o.discount)}</span></div>` : ''}
        <div class="flex justify-between"><span>رسوم التوصيل</span><span>${H.money(o.delivery_fee)}</span></div><div class="flex justify-between"><span>الضريبة</span><span>${H.money(o.vat)}</span></div>
        <div class="flex justify-between font-black text-lg border-t border-slate-200 pt-2"><span>الإجمالي</span><span>${H.money(o.total)}</span></div></div>
      <p class="text-xs text-slate-500 mt-6">طريقة الدفع: ${H.esc(o.payment_label)} · الحالة: ${H.statusLabel(o.status)}</p></div>
      <div class="flex gap-3 mt-5 print:hidden"><button id="print" class="bg-primary text-white font-bold px-6 py-3 rounded-xl">طباعة / حفظ PDF</button><a href="/order?id=${H.esc(o.code)}" class="bg-white border border-slate-200 font-bold px-6 py-3 rounded-xl">رجوع</a></div>`;
    document.getElementById('print').onclick = () => window.print();
  });
})();
