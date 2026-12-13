(() => {
  const select = document.getElementById('case-filter');
  if (!select) return;
  const report = document.querySelector('main.report');
  const owned = [...report.querySelectorAll('[data-owner]')];
  function filter() {
    for (const node of owned) node.hidden = !!select.value && !select.value.split(' ').includes(node.dataset.owner);
  }
  function reveal(hash) {
    const target = document.getElementById(hash.slice(1));
    if (!target) return;
    if (target.closest('[data-owner][hidden]')) {
      select.value = '';
      filter();
    }
    for (let el = target.parentElement; el; el = el.parentElement) {
      if (el.tagName === 'DETAILS') el.open = true;
    }
  }
  select.addEventListener('change', filter);
  report.addEventListener('click', event => {
    const link = event.target.closest('a[href^="#"]');
    if (link) reveal(link.hash);
  });
  window.addEventListener('hashchange', () => reveal(location.hash));
  reveal(location.hash);
})();
