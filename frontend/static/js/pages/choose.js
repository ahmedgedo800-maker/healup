(function () {
  const H = window.Healup;
  document.addEventListener('healup:ready', () => {
    const u = H.user(); if (!H.token() || !u) return;
    const names = { customer: 'عميل', pharmacy: 'صيدلية', admin: 'مدير النظام' };
    const box = document.getElementById('resume');
    box.classList.remove('hidden'); box.style.display = 'flex';
    box.innerHTML = `<span class="font-bold">أنت مسجّل دخول كـ ${names[u.role]}: ${H.esc(u.name)}</span>
      <span class="flex gap-3"><a href="${H.HOME[u.role]}" class="bg-emerald-600 text-white font-bold px-5 py-2 rounded-lg">متابعة</a>
      <button type="button" id="out" class="bg-white border border-emerald-300 font-bold px-5 py-2 rounded-lg">تسجيل الخروج</button></span>`;
    document.getElementById('out').onclick = () => { H.clearSession(); location.reload(); };
  });
})();
