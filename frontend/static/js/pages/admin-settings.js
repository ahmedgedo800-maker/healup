(function () {
  const H = window.Healup;
  document.addEventListener('healup:ready', async () => {
    let s; try { s = await H.get('/api/admin/settings'); } catch (e) { return H.err(e); }
    document.getElementById('root').innerHTML = `<div><h1 class="text-2xl font-black">إعدادات المنصة</h1><p class="text-slate-500 text-sm">الرسوم والتوصيل والضرائب</p></div>
    <form id="f" class="bg-white rounded-2xl border border-slate-200 p-6 max-w-2xl"><div class="grid md:grid-cols-2 gap-x-5">
      ${H.field('رسوم المنصة (% من قيمة الأدوية)', 'platform_fee_percent', s.platform_fee_percent, 'number', 'min="0" max="100" step="0.1"')}${H.field('ضريبة القيمة المضافة (%)', 'vat_percent', s.vat_percent, 'number', 'min="0" max="100" step="0.1"')}
      ${H.field('رسوم التوصيل (ج.م)', 'delivery_fee', s.delivery_fee, 'number', 'min="0" step="0.5"')}${H.field('حد التوصيل المجاني (ج.م)', 'free_delivery_threshold', s.free_delivery_threshold, 'number', 'min="0" step="1"')}</div>
      <p class="text-xs text-slate-400 mb-4">التغييرات تسري على الطلبات الجديدة فقط.</p>
      <div class="flex gap-3"><button class="bg-primary text-white font-bold px-6 py-2.5 rounded-xl" type="submit">حفظ الإعدادات</button><button type="button" id="pw" class="bg-slate-100 font-bold px-6 py-2.5 rounded-xl">تغيير كلمة المرور</button></div></form>`;
    document.getElementById('f').onsubmit = async (e) => { e.preventDefault(); try { await H.put('/api/admin/settings', H.formData(e.target)); H.toast('تم حفظ الإعدادات'); } catch (x) { H.err(x); } };
    document.getElementById('pw').onclick = async () => {
      const r = await H.modal({ title: 'تغيير كلمة المرور', html: H.field('كلمة المرور الحالية', 'current', '', 'password') + H.field('كلمة المرور الجديدة', 'new', '', 'password'),
        actions: [{ label: 'تغيير', primary: true, value: 'ok', onClick: async (w) => { await H.post('/api/auth/change-password', H.formData(w)); } }, { label: 'إلغاء', value: null }] });
      if (r === 'ok') H.toast('تم تغيير كلمة المرور');
    };
  });
})();
