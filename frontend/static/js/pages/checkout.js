(function () {
  const H = window.Healup, $ = (s) => document.querySelector(s);
  let cart, rxFile = localStorage.getItem('hl_rx') || null, profile;
  const dtype = () => (document.querySelector('input[name=shipping_type]:checked') || {}).value || 'delivery';
  const method = () => (document.querySelector('input[name=payment]:checked') || {}).value || 'card';

  function renderSummary() {
    const t = cart.totals;
    $('#sum-items').innerHTML = cart.items.map((i) => `<div class="flex gap-3 mb-3 text-sm"><div class="w-12 h-12 rounded-lg bg-primary/10 text-primary flex items-center justify-center"><span class="material-symbols-outlined">${H.esc(i.icon || 'medication')}</span></div>
      <div class="flex-1"><h3 class="font-bold">${H.esc(i.name_ar)} × ${i.qty}</h3><p class="text-xs text-slate-500">${H.esc(cart.pharmacy.name)}</p><p class="text-primary font-bold">${H.money(i.line_total)}</p></div></div>`).join('');
    const r = (l, v, c = '') => `<div class="flex justify-between text-sm ${c}"><span class="text-slate-500">${l}</span><span class="font-medium">${v}</span></div>`;
    $('#sum-rows').innerHTML = r('المجموع الفرعي', H.money(t.subtotal)) + (t.discount ? r('الخصم', '− ' + H.money(t.discount), 'text-emerald-600') : '') +
      r('رسوم التوصيل', t.delivery_fee ? H.money(t.delivery_fee) : 'مجاني') + r('ضريبة القيمة المضافة', H.money(t.vat)) +
      `<div class="border-t border-slate-100 pt-3 flex justify-between"><span class="font-bold">الإجمالي</span><span class="font-bold text-primary text-lg">${H.money(t.total)}</span></div>`;
  }
  async function reload() { cart = await H.get('/api/cart?delivery_type=' + dtype()); renderSummary(); }

  document.addEventListener('healup:ready', async () => {
    try { cart = await H.get('/api/cart?delivery_type=delivery'); profile = await H.get('/api/me/profile'); } catch (e) { return H.err(e); }
    if (!cart.items.length) { H.toast('السلة فارغة', 'warn'); return setTimeout(() => (location.href = '/cart'), 800); }
    renderSummary();
    const u = profile.user;
    $('#f-name').value = u.name; $('#f-phone').value = u.phone || '';
    await H.fillCitySelect($('#f-city'), $('#f-area'));
    const sa = $('#saved-addr');
    profile.addresses.forEach((a) => sa.insertAdjacentHTML('beforeend', `<option value="${a.id}">${H.esc(a.label)} — ${H.esc(a.area)}، ${H.esc(a.street)}</option>`));
    sa.addEventListener('change', async () => {
      const a = profile.addresses.find((x) => x.id == sa.value);
      if (!a) { $('#f-street').value = ''; return; }
      await H.fillCitySelect($('#f-city'), $('#f-area'), { city: a.city, area: a.area }); $('#f-street').value = a.street;
    });
    if (profile.addresses[0]) { sa.value = profile.addresses[0].id; sa.dispatchEvent(new Event('change')); }

    document.querySelectorAll('input[name=shipping_type]').forEach((r) => r.addEventListener('change', async () => {
      $('#addr-fields').style.display = dtype() === 'pickup' ? 'none' : ''; await reload();
    }));
    // الدفع: الافتراضي = أول خيار
    const pay = document.querySelectorAll('input[name=payment]'); if (pay[0] && !document.querySelector('input[name=payment]:checked')) pay[0].checked = true;
    const sh = document.querySelectorAll('input[name=shipping_type]'); if (sh[0] && !document.querySelector('input[name=shipping_type]:checked')) sh[0].checked = true;

    if (cart.needs_prescription) {
      $('#rx-box').classList.remove('hidden'); $('#rx-box').style.display = 'block';
      if (rxFile) $('#rx-status').textContent = 'تم إرفاق الروشتة التي رفعتها سابقاً ✓';
      $('#rx-file').addEventListener('change', async (e) => {
        const f = e.target.files[0]; if (!f) return;
        const fd = new FormData(); fd.append('file', f);
        $('#rx-status').textContent = 'جاري الرفع...';
        try { const r = await H.api('POST', '/api/uploads', fd); rxFile = r.file; localStorage.setItem('hl_rx', rxFile); $('#rx-status').textContent = 'تم رفع الوصفة ✓'; }
        catch (er) { $('#rx-status').textContent = ''; H.err(er); }
      });
    }

    $('#confirm-btn').addEventListener('click', async () => {
      const btn = $('#confirm-btn');
      const d = { delivery_type: dtype(), payment_method: method(), city: $('#f-city').value, area: $('#f-area').value, address: $('#f-street').value.trim(),
        recipient_name: $('#f-name').value.trim(), recipient_phone: $('#f-phone').value.trim(), notes: $('#f-notes').value.trim() };
      if (cart.needs_prescription) d.prescription_file = rxFile;
      btn.disabled = true; const orig = btn.innerHTML; btn.textContent = 'جاري تأكيد الطلب...';
      try { const r = await H.post('/api/orders', d); localStorage.removeItem('hl_rx'); location.href = '/order-success?id=' + r.code; }
      catch (e) { btn.disabled = false; btn.innerHTML = orig; H.err(e); }
    });
  });
})();
