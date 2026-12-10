(function () {
  const H = window.Healup;
  document.addEventListener('healup:ready', async () => {
    const root = document.getElementById('root'), code = H.qs('id');
    if (!code) return (location.href = '/orders');
    let o; try { o = await H.get('/api/orders/' + encodeURIComponent(code)); } catch (e) { root.innerHTML = H.empty(e.message, 'error'); return; }
    const pick = o.delivery_type === 'pickup';
    const r = (l, v, c = '') => `<div class="flex justify-between text-sm ${c}"><span class="text-slate-500">${l}</span><span class="font-medium">${v}</span></div>`;
    root.className = 'w-full max-w-2xl space-y-5';
    root.innerHTML = `<div class="bg-white rounded-2xl border border-slate-200 shadow-sm p-8 text-center">
      <div class="w-20 h-20 mx-auto rounded-full bg-emerald-100 text-emerald-600 flex items-center justify-center mb-4"><span class="material-symbols-outlined text-5xl">check_circle</span></div>
      <h1 class="text-2xl font-black">تم استلام طلبك بنجاح!</h1>
      <p class="text-slate-500 mt-2">أرسلنا طلبك إلى <b>${H.esc(o.pharmacy.name)}</b> لتأكيد توفر الأدوية. لو غير متوفرة هنحوّله تلقائياً لأقرب صيدلية تانية.</p>
      <p class="mt-4 inline-block bg-primary/10 text-primary font-bold px-4 py-1.5 rounded-full">رقم الطلب ${H.esc(o.code)}</p></div>
    <div class="grid sm:grid-cols-2 gap-4">
      <div class="bg-white rounded-xl border border-slate-200 p-5"><p class="text-xs text-slate-500 mb-1">${pick ? 'الاستلام' : 'الوقت المتوقع للتوصيل'}</p><p class="font-bold text-lg">${pick ? 'من الصيدلية' : '30 - 45 دقيقة'}</p></div>
      <div class="bg-white rounded-xl border border-slate-200 p-5"><p class="text-xs text-slate-500 mb-1">${pick ? 'مكان الاستلام' : 'عنوان التوصيل'}</p><p class="font-bold">${H.esc(pick ? o.pharmacy.name + ' - ' + o.pharmacy.area : o.area + '، ' + o.address)}</p></div></div>
    <div class="bg-white rounded-2xl border border-slate-200 p-6"><h2 class="font-bold mb-4">ملخص الطلب</h2>
      <div class="space-y-3 mb-4">${o.items.map((i) => r(`${H.esc(i.name)} × ${i.qty}`, H.money(i.unit_price * i.qty))).join('')}</div>
      <div class="border-t border-slate-100 pt-4 space-y-2">${r('المجموع الفرعي', H.money(o.subtotal))}${o.discount ? r('الخصم', '− ' + H.money(o.discount), 'text-emerald-600') : ''}${r('رسوم التوصيل', o.delivery_fee ? H.money(o.delivery_fee) : 'مجاني')}${r('الضريبة', H.money(o.vat))}
      <div class="flex justify-between pt-2"><span class="font-bold">الإجمالي</span><span class="font-black text-primary text-xl">${H.money(o.total)}</span></div></div>
      <p class="text-xs text-slate-500 mt-3">طريقة الدفع: ${H.esc(o.payment_label)}</p></div>
    <div class="flex flex-col sm:flex-row gap-3"><a href="/orders/track?id=${H.esc(o.code)}" class="flex-1 text-center bg-primary text-white font-bold py-3 rounded-xl">تتبع الطلب</a>
      <a href="/home" class="flex-1 text-center bg-white border border-slate-200 font-bold py-3 rounded-xl">العودة للرئيسية</a></div>`;
  });
})();
