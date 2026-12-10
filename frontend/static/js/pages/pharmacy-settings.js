(function () {
  const H = window.Healup;
  document.addEventListener('healup:ready', async () => {
    let d; try { d = await H.get('/api/pharmacy/me'); } catch (e) { return H.err(e); }
    const p = d.pharmacy; let coords = { lat: p.lat, lng: p.lng };
    const root = document.getElementById('root');
    root.innerHTML = `<div><h1 class="text-2xl font-black">إعدادات الصيدلية</h1><p class="text-slate-500 text-sm">بيانات الصيدلية وموقعها (يُستخدم لترتيب نتائج البحث حسب القرب)</p></div>
    <form id="sform" class="bg-white rounded-2xl border border-slate-200 p-6 max-w-3xl"><div class="grid md:grid-cols-2 gap-x-5">
      ${H.field('اسم الصيدلية', 'name', p.name)}${H.field('اسم الصيدلي المسؤول', 'pharmacist', p.pharmacist || '')}${H.field('رقم الترخيص (لا يمكن تعديله)', 'license', p.license || '', 'text', 'disabled')}${H.field('البريد الإلكتروني', 'email', p.email, 'email')}
      ${H.field('رقم الهاتف', 'phone', p.phone || '', 'tel')}${H.field('هاتف الطوارئ', 'emergency_phone', p.emergency_phone || '', 'tel')}
      <label class="block mb-3"><span class="block text-sm font-bold mb-1">المحافظة</span><select name="city" id="s-city" class="w-full rounded-xl border border-slate-300 px-3 py-2.5"></select></label>
      <label class="block mb-3"><span class="block text-sm font-bold mb-1">الحي / المنطقة</span><select name="area" id="s-area" class="w-full rounded-xl border border-slate-300 px-3 py-2.5"></select></label></div>
      ${H.field('العنوان بالتفصيل', 'address', p.address || '')}
      <div class="flex flex-wrap items-center gap-3 mb-5 p-4 bg-slate-50 rounded-xl"><span class="material-symbols-outlined text-primary">location_on</span><span id="loc-txt" class="text-sm flex-1">موقع الصيدلية: ${coords.lat ? coords.lat.toFixed(4) + ', ' + coords.lng.toFixed(4) : 'غير محدد'}</span>
        <button type="button" id="loc-btn" class="text-primary font-bold text-sm">تحديث موقعي الحالي</button></div>
      <div id="serr" class="text-red-600 text-sm font-bold mb-3 hidden"></div>
      <div class="flex gap-3"><button type="submit" class="bg-primary text-white font-bold px-6 py-2.5 rounded-xl">حفظ التغييرات</button><button type="button" id="chg-pw" class="bg-slate-100 font-bold px-6 py-2.5 rounded-xl">تغيير كلمة المرور</button></div></form>`;
    await H.fillCitySelect(document.getElementById('s-city'), document.getElementById('s-area'), { city: p.city, area: p.area });
    document.getElementById('loc-btn').onclick = async () => {
      try { coords = await H.geolocate(); document.getElementById('loc-txt').textContent = `تم التحديد: ${coords.lat.toFixed(4)}, ${coords.lng.toFixed(4)} (اضغط حفظ للتأكيد)`; } catch (e) { H.err(e); }
    };
    document.getElementById('sform').onsubmit = async (e) => {
      e.preventDefault(); const er = document.getElementById('serr'); er.classList.add('hidden');
      const body = H.formData(e.target); delete body.license; Object.assign(body, coords);
      try { await H.put('/api/pharmacy/me', body); H.toast('تم حفظ إعدادات الصيدلية'); const me = await H.get('/api/pharmacy/me'); document.getElementById('hdr-name').textContent = me.pharmacy.name; }
      catch (x) { er.textContent = x.message; er.classList.remove('hidden'); er.style.display = 'block'; }
    };
    document.getElementById('chg-pw').onclick = async () => {
      const r = await H.modal({ title: 'تغيير كلمة المرور', html: H.field('كلمة المرور الحالية', 'current', '', 'password') + H.field('كلمة المرور الجديدة', 'new', '', 'password'),
        actions: [{ label: 'تغيير', primary: true, value: 'ok', onClick: async (w) => { await H.post('/api/auth/change-password', H.formData(w)); } }, { label: 'إلغاء', value: null }] });
      if (r === 'ok') H.toast('تم تغيير كلمة المرور');
    };
  });
})();
