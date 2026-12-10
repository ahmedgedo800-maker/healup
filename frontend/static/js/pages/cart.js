(function () {
  const H = window.Healup, $ = (s) => document.querySelector(s);
  let cart;
  const row = (l, v, cls = '') => `<div class="flex justify-between text-sm ${cls}"><span class="text-slate-500">${l}</span><span class="font-medium">${v}</span></div>`;

  function render() {
    const list = $('#cart-items'), sum = $('#cart-summary');
    $('#cart-count').textContent = `${H.num(cart.items.length)} ${cart.items.length === 1 ? 'صنف' : 'أصناف'}`;
    const t = cart.totals;
    if ($('#m-total')) $('#m-total').textContent = H.money(t.total);
    if (!cart.items.length) {
      list.innerHTML = H.empty('سلتك فارغة. ابحث عن دوائك وأضفه للسلة.', 'shopping_cart');
      sum.innerHTML = '<a href="/home" class="block text-center bg-primary text-white font-bold py-3 rounded-xl">ابحث عن دواء</a>';
      return;
    }
    list.innerHTML = cart.items.map((i) => `<div class="bg-white rounded-xl p-4 shadow-sm border border-slate-100 flex gap-4 items-center" data-mid="${i.medicine_id}">
      <div class="w-16 h-16 rounded-lg bg-primary/10 text-primary flex items-center justify-center flex-shrink-0"><span class="material-symbols-outlined text-3xl">${H.esc(i.icon || 'medication')}</span></div>
      <div class="flex-1 min-w-0"><h3 class="font-bold">${H.esc(i.name_ar)}</h3>
        <p class="text-xs text-slate-500">${H.esc(cart.pharmacy.name)} — ${H.esc(cart.pharmacy.area)}</p>
        <p class="text-primary font-bold mt-1">${H.money(i.price)}</p>
        ${i.needs_prescription ? '<p class="text-xs text-amber-700 font-bold mt-1">يتطلب وصفة طبية</p>' : ''}
        ${i.available ? '' : `<p class="text-xs text-red-600 font-bold mt-1">المتاح حالياً ${H.num(i.stock || 0)} فقط — عدّل الكمية أو احذف الصنف</p>`}</div>
      <div class="flex flex-col items-end gap-3">
        <div class="flex items-center border border-slate-200 rounded-lg overflow-hidden">
          <button type="button" class="qty-dec w-9 h-9 hover:bg-slate-50 font-bold" aria-label="إنقاص">−</button>
          <span class="w-10 text-center font-bold qty-val">${i.qty}</span>
          <button type="button" class="qty-inc w-9 h-9 hover:bg-slate-50 font-bold" aria-label="زيادة">+</button></div>
        <div class="flex items-center gap-3"><span class="font-black">${H.money(i.line_total)}</span>
          <button type="button" class="rm text-red-500 hover:bg-red-50 rounded-lg p-1" aria-label="حذف"><span class="material-symbols-outlined">delete</span></button></div></div></div>`).join('');
    sum.innerHTML = `<h3 class="text-xl font-bold mb-2">ملخص الطلب</h3>
      <p class="text-xs text-slate-500 mb-4">من: <b>${H.esc(cart.pharmacy.name)}</b></p>
      <div class="flex gap-2 mb-5"><input id="coupon" placeholder="كود الخصم" value="${H.esc(t.coupon || '')}" class="flex-1 rounded-lg border border-slate-200 px-3 py-2 uppercase" ${t.coupon ? 'readonly' : ''}>
        <button type="button" id="coupon-btn" class="px-4 rounded-lg bg-slate-100 font-bold hover:bg-slate-200">${t.coupon ? 'إزالة' : 'تطبيق'}</button></div>
      <div class="space-y-3">${row('المجموع الفرعي', H.money(t.subtotal))}
        ${t.discount ? row(`الخصم (${H.esc(t.coupon)})`, '− ' + H.money(t.discount), 'text-emerald-600') : ''}
        ${row('رسوم التوصيل', t.delivery_fee ? H.money(t.delivery_fee) : '<span class="text-emerald-600 font-bold">مجاني</span>')}
        ${row(`ضريبة القيمة المضافة (${H.num(t.vat_percent)}%)`, H.money(t.vat))}</div>
      <div class="mt-5 pt-5 border-t border-slate-100 flex justify-between items-center"><span class="font-bold">الإجمالي</span><span class="text-2xl font-black text-primary">${H.money(t.total)}</span></div>
      <p class="text-xs text-slate-400 mt-2">التوصيل مجاني للطلبات من 200 ج.م فأكثر.</p>
      <button type="button" id="checkout-btn" class="mt-5 w-full bg-primary text-white py-3.5 rounded-xl font-bold hover:opacity-90 ${cart.all_available ? '' : 'opacity-50 cursor-not-allowed'}">إتمام الطلب</button>`;
  }

  async function reload() { cart = await H.get('/api/cart'); render(); H.cartBadge(); }
  async function mutate(p) { try { cart = await p; render(); H.cartBadge(); } catch (e) { H.err(e); } }
  function toCheckout() {
    if (!cart.items.length) return H.toast('السلة فارغة', 'warn');
    if (!cart.all_available) return H.toast('بعض الأصناف غير متوفرة بالكمية المطلوبة. عدّل السلة أولاً.', 'err');
    location.href = '/checkout';
  }

  document.addEventListener('healup:ready', async () => {
    try { await reload(); } catch (e) { return H.err(e); }
    document.addEventListener('click', async (e) => {
      const card = e.target.closest('[data-mid]'), mid = card && card.dataset.mid;
      if (card && e.target.closest('.qty-inc')) { const i = cart.items.find((x) => x.medicine_id == mid); mutate(H.patch(`/api/cart/items/${mid}`, { qty: i.qty + 1 })); }
      else if (card && e.target.closest('.qty-dec')) { const i = cart.items.find((x) => x.medicine_id == mid); mutate(H.patch(`/api/cart/items/${mid}`, { qty: i.qty - 1 })); }
      else if (card && e.target.closest('.rm')) { if (await H.confirm('هل تريد حذف هذا الدواء من السلة؟', { ok: 'حذف', danger: true })) mutate(H.del(`/api/cart/items/${mid}`)); }
      else if (e.target.closest('#coupon-btn')) {
        const code = cart.totals.coupon ? '' : $('#coupon').value.trim();
        if (!cart.totals.coupon && !code) return H.toast('أدخل كود الخصم', 'warn');
        mutate(H.post('/api/cart/coupon', { code }).then((r) => { H.toast(code ? 'تم تطبيق الكود' : 'تم إلغاء الكود'); return r; }));
      }
      else if (e.target.closest('#checkout-btn') || e.target.closest('#m-checkout')) toCheckout();
      else if (e.target.closest('#add-more')) location.href = '/home';
    });
  });
})();
