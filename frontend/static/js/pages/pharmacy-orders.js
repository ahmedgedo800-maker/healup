(function () {
  const H = window.Healup, page = document.body.dataset.page;
  const cfg = { 'pharmacy-new-orders': { group: 'new', title: 'الطلبات الجديدة', sub: 'أكّد توفر الأدوية ليبدأ تجهيز الطلب' },
    'pharmacy-current-orders': { group: 'current', title: 'الطلبات الحالية', sub: 'تابع الطلبات قيد التجهيز والتوصيل' },
    'pharmacy-completed': { group: 'completed', title: 'الطلبات المكتملة', sub: 'سجل الطلبات التي تم تسليمها' } }[page];
  const st = { q: H.qs('q') || '', status: '', period: '', urgent: '', page: 1 };
  let last;

  function shell() {
    const tabs = cfg.group === 'current' ? `<div id="tabs" class="flex gap-6 border-b border-slate-200"></div>` : '';
    const period = cfg.group === 'completed' ? `<select id="period" class="rounded-lg border border-slate-200 px-3 py-2 text-sm"><option value="">كل الفترات</option><option value="today">اليوم</option><option value="week">آخر 7 أيام</option><option value="month">آخر 30 يوم</option></select>` : '';
    const urgent = cfg.group === 'new' ? `<label class="flex items-center gap-2 text-sm font-bold"><input id="urgent" type="checkbox" class="rounded"> العاجلة فقط</label>` : '';
    document.getElementById('root').innerHTML = `<div><h1 class="text-2xl font-black">${cfg.title}</h1><p class="text-slate-500 text-sm">${cfg.sub}</p></div>${tabs}
      <div class="flex flex-wrap gap-3 items-center"><div class="relative flex-1 min-w-[220px]"><span class="material-symbols-outlined absolute right-3 top-1/2 -translate-y-1/2 text-slate-400">search</span>
        <input id="search" value="${H.esc(st.q)}" placeholder="بحث باسم العميل أو الدواء أو رقم الطلب" class="w-full pr-10 pl-3 py-2.5 rounded-lg border border-slate-200 bg-white"></div>${period}${urgent}</div>
      <div id="list" class="space-y-4"></div><div id="pager" class="pt-2"></div>`;
    document.getElementById('search').addEventListener('input', H.debounce((e) => { st.q = e.target.value.trim(); st.page = 1; load(); }));
    const p = document.getElementById('period'); if (p) p.onchange = () => { st.period = p.value; st.page = 1; load(); };
    const u = document.getElementById('urgent'); if (u) u.onchange = () => { st.urgent = u.checked ? '1' : ''; st.page = 1; load(); };
  }
  function tabs(c) {
    const t = document.getElementById('tabs'); if (!t) return;
    const list = [['', 'الكل', c.all], ['preparing', 'جاري التجهيز', c.preparing], ['out_for_delivery', 'خرج للتوصيل / جاهز', c.out]];
    t.innerHTML = list.map(([k, l, n]) => `<button type="button" data-tab="${k}" class="pb-3 text-sm ${st.status === k ? 'font-bold text-primary border-b-2 border-primary' : 'font-medium text-slate-500'}">${l} (${H.num(n)})</button>`).join('');
    t.querySelectorAll('[data-tab]').forEach((b) => (b.onclick = () => { st.status = b.dataset.tab; st.page = 1; load(); }));
  }
  async function load() {
    const qs = new URLSearchParams({ group: cfg.group, page: st.page, per_page: 8 });
    ['q', 'status', 'period', 'urgent'].forEach((k) => st[k] && qs.set(k, st[k]));
    const list = document.getElementById('list');
    try {
      const r = await H.get('/api/pharmacy/orders?' + qs); last = r;
      tabs(r.counts);
      list.innerHTML = r.items.length ? r.items.map((o) => window.PH.card(o)).join('') : H.empty(st.q ? 'لا توجد نتائج مطابقة للبحث' : 'لا توجد طلبات هنا حالياً', 'inbox');
      H.pager(document.getElementById('pager'), r, (p) => { st.page = p; load(); window.scrollTo({ top: 0, behavior: 'smooth' }); });
      const b = document.getElementById('nb-new'); if (b) { b.textContent = r.counts.new; b.style.display = r.counts.new ? '' : 'none'; }
    } catch (e) { list.innerHTML = H.empty(e.message, 'error'); }
  }
  document.addEventListener('healup:ready', () => {
    shell(); load();
    document.addEventListener('ph:changed', load);
    if (cfg.group !== 'completed') setInterval(load, 30000);
  });
})();
