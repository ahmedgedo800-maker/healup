(function () {
  const H = window.Healup;
  const st = { q: '', low: '', page: 1 };
  const card = (l, v, c) => `<div class="bg-white p-5 rounded-xl border border-slate-200"><p class="text-sm text-slate-500">${l}</p><h3 class="text-2xl font-bold ${c}">${H.num(v)}</h3></div>`;

  function shell() {
    document.getElementById('root').innerHTML = `<div class="flex flex-wrap items-center justify-between gap-3"><div><h1 class="text-2xl font-black">مخزون الصيدلية</h1><p class="text-slate-500 text-sm">الأدوية المتوفرة عندك تظهر للعملاء في نتائج البحث بالسعر والكمية المسجلة هنا</p></div>
      <button id="add" type="button" class="bg-primary text-white font-bold px-5 py-2.5 rounded-xl flex items-center gap-1"><span class="material-symbols-outlined">add</span> إضافة دواء للمخزون</button></div>
      <div id="sum" class="grid grid-cols-3 gap-4"></div>
      <div class="flex flex-wrap gap-3 items-center"><input id="isearch" placeholder="ابحث باسم الدواء" class="flex-1 min-w-[220px] rounded-lg border border-slate-200 px-4 py-2.5 bg-white"><label class="flex items-center gap-2 text-sm font-bold"><input id="low" type="checkbox"> المنخفض والنافد فقط</label></div>
      <div class="bg-white rounded-xl border border-slate-200 overflow-x-auto"><table class="w-full text-sm"><thead class="bg-slate-50 text-slate-500"><tr><th class="p-3 text-right">الدواء</th><th class="p-3 text-right">الفئة</th><th class="p-3 text-right">السعر</th><th class="p-3 text-right">الكمية</th><th class="p-3 text-right">الإجراءات</th></tr></thead><tbody id="tb"></tbody></table></div><div id="pager"></div>`;
    document.getElementById('isearch').oninput = H.debounce((e) => { st.q = e.target.value.trim(); st.page = 1; load(); });
    document.getElementById('low').onchange = (e) => { st.low = e.target.checked ? '1' : ''; st.page = 1; load(); };
    document.getElementById('add').onclick = addDialog;
  }
  async function load() {
    const qs = new URLSearchParams({ page: st.page }); if (st.q) qs.set('q', st.q); if (st.low) qs.set('low', '1');
    try {
      const r = await H.get('/api/pharmacy/inventory?' + qs);
      document.getElementById('sum').innerHTML = card('إجمالي الأصناف', r.summary.total, '') + card('مخزون منخفض (≤5)', r.summary.low, 'text-orange-600') + card('نافد', r.summary.out, 'text-red-600');
      document.getElementById('tb').innerHTML = r.items.length ? r.items.map((i) => `<tr class="border-t border-slate-100" data-mid="${i.medicine_id}"><td class="p-3"><b>${H.esc(i.name_ar)}</b><div class="text-xs text-slate-400">${H.esc(i.name_en || '')}</div></td><td class="p-3 text-slate-500">${H.esc(i.category || '')}</td><td class="p-3 font-bold">${H.money(i.price)}</td>
        <td class="p-3"><span class="px-2 py-1 rounded-full text-xs font-bold ${i.qty === 0 ? 'bg-red-100 text-red-700' : i.qty <= 5 ? 'bg-orange-100 text-orange-700' : 'bg-emerald-100 text-emerald-700'}">${i.qty === 0 ? 'نافد' : H.num(i.qty)}</span></td>
        <td class="p-3"><div class="flex gap-2"><button type="button" class="edit text-primary font-bold" data-name="${H.esc(i.name_ar)}" data-price="${i.price}" data-qty="${i.qty}">تعديل</button><button type="button" class="del text-red-600 font-bold" data-name="${H.esc(i.name_ar)}">حذف</button></div></td></tr>`).join('')
        : `<tr><td colspan="5">${H.empty('لا توجد أصناف مطابقة', 'inventory_2')}</td></tr>`;
      H.pager(document.getElementById('pager'), r, (p) => { st.page = p; load(); });
    } catch (e) { H.err(e); }
  }
  async function addDialog() {
    let chosen = null;
    const r = await H.modal({ title: 'إضافة دواء للمخزون', html: `<label class="block mb-3"><span class="block text-sm font-bold mb-1">ابحث عن الدواء في الكتالوج</span><input id="cat-q" autocomplete="off" class="w-full rounded-xl border border-slate-300 px-3 py-2.5" placeholder="اكتب اسم الدواء"></label>
      <div id="cat-res" class="mb-3 border border-slate-100 rounded-xl overflow-hidden hidden"></div><p id="chosen" class="text-sm font-bold text-primary mb-3"></p>
      <details class="mb-3"><summary class="text-sm font-bold cursor-pointer text-slate-600">الدواء غير موجود؟ أضفه كدواء جديد</summary><div class="mt-3">${H.field('اسم الدواء بالعربية', 'name_ar')}${H.field('الاسم بالإنجليزية (اختياري)', 'name_en')}${H.field('الشكل الدوائي (أقراص، شراب...)', 'form')}</div></details>
      <div class="grid grid-cols-2 gap-3">${H.field('السعر (ج.م)', 'price', '', 'number', 'min="0" step="0.5"')}${H.field('الكمية', 'qty', '', 'number', 'min="0" step="1"')}</div>`,
      onOpen: (w) => {
        const q = w.querySelector('#cat-q'), res = w.querySelector('#cat-res');
        q.oninput = H.debounce(async () => {
          if (q.value.trim().length < 2) { res.classList.add('hidden'); return; }
          const r2 = await H.get('/api/pharmacy/catalog?q=' + encodeURIComponent(q.value.trim()));
          res.innerHTML = r2.items.map((m) => `<button type="button" class="block w-full text-right px-4 py-2 hover:bg-slate-50 text-sm" data-id="${m.id}" data-n="${H.esc(m.name_ar)}" data-p="${m.price}">${H.esc(m.name_ar)}</button>`).join('') || '<p class="p-3 text-sm text-slate-400">لا نتائج — أضفه كدواء جديد</p>';
          res.classList.remove('hidden'); res.style.display = 'block';
        }, 250);
        res.onclick = (e) => { const b = e.target.closest('button[data-id]'); if (!b) return; chosen = b.dataset.id; w.querySelector('#chosen').textContent = 'تم اختيار: ' + b.dataset.n; w.querySelector('[name=price]').value = b.dataset.p; res.style.display = 'none'; };
      },
      actions: [{ label: 'حفظ', primary: true, value: 'ok', onClick: async (w) => { const d = H.formData(w); delete d['']; if (chosen) { d.medicine_id = +chosen; } await H.post('/api/pharmacy/inventory', d); } }, { label: 'إلغاء', value: null }] });
    if (r === 'ok') { H.toast('تمت إضافة الدواء للمخزون'); load(); }
  }
  document.addEventListener('healup:ready', () => {
    shell(); load();
    document.getElementById('tb').addEventListener('click', async (e) => {
      const tr = e.target.closest('tr[data-mid]'); if (!tr) return; const mid = tr.dataset.mid;
      const ed = e.target.closest('.edit'), dl = e.target.closest('.del');
      if (ed) {
        const r = await H.modal({ title: 'تعديل: ' + ed.dataset.name, html: H.field('السعر (ج.م)', 'price', ed.dataset.price, 'number', 'min="0" step="0.5"') + H.field('الكمية', 'qty', ed.dataset.qty, 'number', 'min="0" step="1"'),
          actions: [{ label: 'حفظ', primary: true, value: 'ok', onClick: async (w) => { await H.put('/api/pharmacy/inventory/' + mid, H.formData(w)); } }, { label: 'إلغاء', value: null }] });
        if (r === 'ok') { H.toast('تم التحديث'); load(); }
      } else if (dl && await H.confirm(`حذف «${dl.dataset.name}» من المخزون؟`, { ok: 'حذف', danger: true })) {
        try { await H.del('/api/pharmacy/inventory/' + mid); H.toast('تم الحذف'); load(); } catch (er) { H.err(er); }
      }
    });
  });
})();
