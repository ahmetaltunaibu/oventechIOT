(() => {
  let t = null;
  try { t = localStorage.getItem('tema'); } catch {}
  if (t === 'acik' || t === 'koyu') document.documentElement.dataset.tema = t;
})();
