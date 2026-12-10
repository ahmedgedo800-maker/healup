(function () {
  const H = window.Healup;
  const st = { q: H.qs('q') || '', status: '', period: '', page: 1 };
  function shell() {
    document.getElementById('root').innerHTML = `<div><h1 class="text-2xl font-black">إدارة الطلبات</h1><p class="text-slate-500 text-sm">متابعة جميع طلبات الأدوية على المنصة</p></div><div id="stats" class="grid grid-cols-2 lg:grid-cols-4 gap-4"></div>
      <div class="bg-white p-4 rounded-xl border border-slate-200 flex flex-wrap gap-3"><input id="q" value="${H.esc(st.q)}" placeholder="بحث برقم الطلب أو اسم العميل أو الصيدلية" class="flex-1 min-w-[220px] rounded-lg border border-slate-200 px-4 py-2.5">
        <select id="status" class="rounded-lg border border-slate-200 px-3 py-2.5"><option value="">كل الحالات</option><option value="pending">بانتظار التأكيد</option><option value="preparing">جاري التحضير</option><option value="delivery">قيد التوصيل</option><option value="delivered">تم التسليم</option><option value="cancelled">ملغي</option></select>
        <select id="period" class="rounded-lg border border-slate-200 px-3 py-2.5"><option value="">كل الفترات</option><option value="today">اليوم</option><option value="7">آخر 7 أيام</option><option value="30">آخر 30 يوم</option></select></div>
      <div class="bg-white rounded-xl border border-slate-200 overflow-x-auto"><table class="w-full text-sm"><thead class="bg-slate-50 text-slate-500"><tr><th class="p-3 text-right">رقم الطلب</th><th class="p-3 text-right">العميل</th><th class="p-3 text-right">الصيدلية</th><th class="p-3 text-right">التاريخ</th><th class="p-3 text-right">المبلغ</th><th class="p-3 text-right">الحالة</th><th class="p-3 text-right">إجراء</th></tr></thead><tbody id="tb"></tbody></table></div><div id="pager"></div>`;
    const q = document.getElementById('q'); q.oninput = H.debounce(() => { st.q = q.value.trim(); st.page = 1; load(); });
    document.getElementById('status').onchange = (e) => { st.status = e.target.value; st.page = 1; load(); };
    document.getElementById('period').onchange = (e) => { st.period = e.target.value; st.page = 1; load(); };
  }
  async function load() {
    const qs = new URLSearchParams({ page: st.page }); ['q', 'status', 'period'].forEach((k) => st[k] && qs.set(k, st[k]));
    try {
      const r = await H.get('/api/admin/orders?' + qs), s = r.stats;
      document.getElementById('stats').innerHTML = [['إجمالي الطلبات', s.total, ''], ['قيد التنفيذ', s.active, 'text-blue-600'], ['مكتملة', s.completed, 'text-emerald-600'], ['ملغاة', s.cancelled, 'text-red-600']].map(([l, v, c]) => `<div class="bg-white p-5 rounded-xl border border-slate-200"><p class="text-sm text-slate-500">${l}</p><h3 class="text-2xl font-bold ${c}">${H.num(v)}</h3></div>`).join('');
      document.getElementById('tb').innerHTML = r.items.length ? r.items.map((o) => `<tr class="border-t border-slate-100" data-code="${H.esc(o.code)}"><td class="p-3 font-bold">${H.esc(o.code)}</td><td class="p-3">${H.esc(o.customer)}</td><td class="p-3">${H.esc(o.pharmacy)}</td><td class="p-3 text-slate-500">${H.dt(o.created_at)}</td><td class="p-3 font-bold">${H.money(o.total)}</td><td class="p-3">${H.statusBadge(o.status)}</td><td class="p-3"><button type="button" class="view text-primary font-bold">التفاصيل</button></td></tr>`).join('')
        : `<tr><td colspan="7">${H.empty('لا توجد طلبات مطابقة', 'shopping_cart')}</td></tr>`;
      H.pager(document.getElementById('pager'), r, (p) => { st.page = p; load(); });
    } catch (e) { H.err(e); }
  }
  document.addEventListener('healup:ready', () => {
    shell(); load();
    document.getElementById('tb').addEventListener('click', async (e) => {
      const tr = e.target.closest('tr[data-code]'); if (!tr || !e.target.closest('.view')) return;
      const o = await H.get('/api/admin/orders/' + encodeURIComponent(tr.dataset.code));
      const r = (l, v) => `<div class="flex justify-between gap-4 py-1.5 text-sm"><span class="text-slate-500">${l}</span><span class="font-medium text-left">${v}</span></div>`;
      const open = !['delivered', 'cancelled', 'unavailable'].includes(o.status);
      const res = await H.modal({ title: 'طلب ' + o.code, html: r('الحالة', H.statusBadge(o.status)) + r('العميل', H.esc((o.customer || {}).name || '')) + r('الهاتف', H.esc(o.recipient_phone)) + r('الصيدلية', H.esc(o.pharmacy.name)) + r('العنوان', H.esc(o.delivery_type === 'pickup' ? 'استلام من الصيدلية' : `${o.city} - ${o.area}، ${o.address}`)) + r('الدفع', H.esc(o.payment_label)) + r('التاريخ', H.dt(o.created_at))
        + `<div class="border-t border-slate-100 mt-3 pt-3">${o.items.map((i) => r(`${H.esc(i.name)} × ${i.qty}`, H.money(i.unit_price * i.qty))).join('')}${r('<b>الإجمالي</b>', '<b class="text-primary">' + H.money(o.total) + '</b>')}</div>`,
        actions: [...(open ? [{ label: 'إلغاء الطلب', value: 'cancelled', danger: true }, { label: 'تأكيد التسليم', value: 'delivered', primary: true }] : []), { label: 'إغلاق', value: null }] });
      if (res && await H.confirm(res === 'cancelled' ? 'إلغاء هذا الطلب وإرجاع المخزون؟' : 'تأكيد أن الطلب تم تسليمه؟', { danger: res === 'cancelled' })) {
        try { await H.post(`/api/admin/orders/${o.code}/status`, { status: res }); H.toast('تم تحديث الطلب'); load(); } catch (er) { H.err(er); }
      }
    });
  });
})();
