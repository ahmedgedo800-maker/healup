/* أدوات مشتركة لصفحات الصيدلية: عرض الطلب والإجراءات */
(function () {
  const H = window.Healup, PH = (window.PH = {});

  PH.rxLink = (o) => (o.prescription_url ? `<a class="text-primary font-bold underline" target="_blank" rel="noopener" href="${o.prescription_url}?token=${encodeURIComponent(H.token())}">عرض الوصفة الطبية</a>` : '<span class="text-slate-400">لا توجد وصفة مرفقة</span>');

  PH.actionsFor = (o) => {
    const pick = o.delivery_type === 'pickup';
    switch (o.status) {
      case 'pending': return [['available', 'متوفر', 'bg-emerald-600 text-white'], ['unavailable', 'غير متوفر', 'bg-red-50 text-red-600 border border-red-200']];
      case 'confirmed': return [['preparing', 'بدء التجهيز', 'bg-primary text-white']];
      case 'preparing': return [[pick ? 'ready' : 'out_for_delivery', pick ? 'جاهز للاستلام' : 'خرج للتوصيل', 'bg-primary text-white']];
      case 'out_for_delivery': case 'ready': return [['delivered', pick ? 'تأكيد الاستلام' : 'تأكيد التسليم', 'bg-emerald-600 text-white']];
      default: return [];
    }
  };
  PH.actionButtons = (o) => PH.actionsFor(o).map(([a, l, c]) => `<button type="button" data-act="${a}" data-code="${H.esc(o.code)}" class="px-4 py-2 rounded-lg text-sm font-bold ${c}">${l}</button>`).join('');

  PH.act = async (code, action) => {
    let extra = {};
    if (action === 'unavailable') {
      if (!(await H.confirm('سيتم تحويل الطلب تلقائياً لأقرب صيدلية أخرى متوفر عندها الدواء. هل أنت متأكد أن الدواء غير متوفر لديك؟', { ok: 'غير متوفر', danger: true }))) return null;
    }
    if (action === 'out_for_delivery') {
      const r = await H.modal({ title: 'بيانات المندوب', html: '<p class="text-sm text-slate-500 mb-3">اترك الحقول فارغة ليتم تعيين مندوب تلقائياً.</p>' + H.field('اسم المندوب', 'driver_name') + H.field('رقم هاتف المندوب', 'driver_phone', '', 'tel'),
        actions: [{ label: 'تأكيد الخروج للتوصيل', primary: true, value: 'ok', onClick: (w) => { extra = H.formData(w); } }, { label: 'إلغاء', value: null }] });
      if (r !== 'ok') return null;
    }
    try {
      const res = await H.post(`/api/pharmacy/orders/${encodeURIComponent(code)}/action`, { action, ...extra });
      const msgs = { confirmed: 'تم تأكيد التوفر وحجز الكميات من المخزون', rerouted: 'تم تحويل الطلب لصيدلية أخرى قريبة', unavailable: 'لا توجد صيدلية بديلة، تم إبلاغ العميل',
        preparing: 'بدأ تجهيز الطلب', out_for_delivery: 'خرج الطلب للتوصيل', ready: 'الطلب جاهز للاستلام', delivered: 'تم تسليم الطلب' };
      H.toast(msgs[res.result] || 'تم'); document.dispatchEvent(new CustomEvent('ph:changed')); return res;
    } catch (e) { H.err(e); return null; }
  };

  PH.printInvoice = (o) => {
    const w = window.open('', '_blank'); if (!w) return H.toast('اسمح بالنوافذ المنبثقة لطباعة الفاتورة', 'warn');
    w.document.write(`<html dir="rtl" lang="ar"><head><meta charset="utf-8"><title>فاتورة ${H.esc(o.code)}</title><style>body{font-family:Tahoma,Arial;padding:30px;color:#222}table{width:100%;border-collapse:collapse;margin:16px 0}td,th{border-bottom:1px solid #ddd;padding:8px;text-align:right}h1{color:#0b5cab}.t{font-size:18px;font-weight:bold}</style></head><body>
      <h1>Healup — فاتورة ${H.esc(o.code)}</h1><p>${H.dt(o.created_at)}</p><p>العميل: ${H.esc(o.recipient_name)} — ${H.esc(o.recipient_phone)}</p>
      <table><tr><th>الصنف</th><th>الكمية</th><th>السعر</th><th>الإجمالي</th></tr>${o.items.map((i) => `<tr><td>${H.esc(i.name)}</td><td>${i.qty}</td><td>${H.money(i.unit_price)}</td><td>${H.money(i.qty * i.unit_price)}</td></tr>`).join('')}</table>
      <p>المجموع الفرعي: ${H.money(o.subtotal)}</p>${o.discount ? `<p>الخصم: ${H.money(o.discount)}</p>` : ''}<p>التوصيل: ${H.money(o.delivery_fee)}</p><p>الضريبة: ${H.money(o.vat)}</p><p class="t">الإجمالي: ${H.money(o.total)}</p><p>الدفع: ${H.esc(o.payment_label)}</p>
      <script>window.onload=()=>window.print()<\/script></body></html>`);
    w.document.close();
  };

  PH.show = async (code) => {
    let o; try { o = await H.get('/api/pharmacy/orders/' + encodeURIComponent(code)); } catch (e) { return H.err(e); }
    const pick = o.delivery_type === 'pickup', c = o.customer || {};
    const r = (l, v) => `<div class="flex justify-between gap-4 py-1.5 text-sm"><span class="text-slate-500">${l}</span><span class="font-medium text-left">${v}</span></div>`;
    const html = `<div class="space-y-1">${r('رقم الطلب', H.esc(o.code))}${r('الحالة', H.statusBadge(o.status))}${r('العميل', H.esc(c.name || o.recipient_name))}
      ${r('هاتف المستلم', `<a class="text-primary" href="tel:${H.esc(o.recipient_phone)}">${H.esc(o.recipient_phone)}</a>`)}${r(pick ? 'الاستلام' : 'العنوان', H.esc(pick ? 'من الصيدلية' : `${o.city} - ${o.area}، ${o.address}`))}
      ${o.distance_km != null ? r('المسافة', H.num(o.distance_km) + ' كم') : ''}${r('الدفع', H.esc(o.payment_label) + (o.payment_status === 'paid' ? ' (مدفوع)' : ''))}${o.notes ? r('ملاحظات', H.esc(o.notes)) : ''}${o.driver_name ? r('المندوب', H.esc(o.driver_name)) : ''}
      ${r('الوصفة', PH.rxLink(o))}</div>
      <div class="mt-4 border-t border-slate-100 pt-3"><p class="font-bold mb-2">الأدوية</p>${o.items.map((i) => `<div class="flex justify-between text-sm py-1"><span>${H.esc(i.name)} × ${i.qty}</span><span class="font-bold">${H.money(i.unit_price * i.qty)}</span></div>`).join('')}
      <div class="flex justify-between font-black text-primary pt-2 border-t border-slate-100 mt-2"><span>الإجمالي</span><span>${H.money(o.total)}</span></div></div>`;
    const acts = PH.actionsFor(o).map(([a, l, cl]) => ({ label: l, value: a, primary: cl.includes('bg-primary') || cl.includes('emerald'), danger: cl.includes('red') }));
    if (o.status === 'delivered') acts.unshift({ label: 'طباعة الفاتورة', value: 'print', primary: true });
    acts.push({ label: 'إغلاق', value: null });
    const res = await H.modal({ title: 'تفاصيل الطلب', html, actions: acts });
    if (res === 'print') return PH.printInvoice(o);
    if (res) await PH.act(o.code, res);
  };

  // تفويض الأحداث لأزرار الإجراء/التفاصيل في أي صفحة
  document.addEventListener('click', (e) => {
    const a = e.target.closest('[data-act]'); if (a) { a.disabled = true; PH.act(a.dataset.code, a.dataset.act).finally(() => (a.disabled = false)); return; }
    const d = e.target.closest('[data-show]'); if (d) PH.show(d.dataset.show);
  });

  PH.card = (o, { compact = false } = {}) => {
    const c = o.customer || {};
    return `<div class="bg-white rounded-xl border ${o.urgent && o.status === 'pending' ? 'border-red-300' : 'border-slate-200'} shadow-sm p-5">
      <div class="flex flex-wrap justify-between items-start gap-3 mb-3"><div><div class="flex items-center gap-2 flex-wrap"><h3 class="font-bold text-lg">${H.esc(c.name || o.recipient_name)}</h3>
        ${o.urgent ? '<span class="bg-red-100 text-red-600 text-xs font-bold px-2 py-0.5 rounded-full">عاجل</span>' : ''}${H.statusBadge(o.status)}</div>
        <p class="text-xs text-slate-500 mt-1">${H.esc(o.code)} · ${H.ago(o.created_at)}${o.distance_km != null ? ' · ' + H.num(o.distance_km) + ' كم' : ''}</p></div>
        <span class="font-black text-primary">${H.money(o.total)}</span></div>
      <p class="text-sm text-slate-600 mb-1"><b>المطلوب:</b> ${H.esc(o.items_text)}</p>
      <p class="text-xs text-slate-500 mb-4 flex items-center gap-3 flex-wrap"><span>${o.delivery_type === 'pickup' ? 'استلام من الصيدلية' : H.esc(o.area + '، ' + o.address)}</span>${PH.rxLink(o)}</p>
      <div class="flex flex-wrap gap-2">${PH.actionButtons(o)}<button type="button" data-show="${H.esc(o.code)}" class="px-4 py-2 rounded-lg text-sm font-bold border border-slate-200 hover:bg-slate-50">التفاصيل</button></div></div>`;
  };
})();
