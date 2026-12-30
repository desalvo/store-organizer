(() => {
  const sidebar = document.querySelector('#sidebar');
  const menu = document.querySelector('#nav-toggle');
  function toggle(open) {
    menu.setAttribute('aria-expanded', String(open));
    sidebar.classList.toggle('is-open', open);
  }
  menu?.addEventListener('click', () => toggle(!sidebar.classList.contains('is-open')));
  document.addEventListener('click', event => {
    const target = event.target;
    if (sidebar && !sidebar.contains(target) && !menu.contains(target)) toggle(false);
    const trigger = target.closest('[data-open]');
    if (trigger) document.getElementById(trigger.dataset.open).showModal();
    if (target.closest('[data-dismiss]')) target.closest('dialog').close();
    if (target.matches('dialog.sheet')) {
      const rect = target.getBoundingClientRect();
      if (event.clientX < rect.left || event.clientX > rect.right ||
          event.clientY < rect.top || event.clientY > rect.bottom) target.close();
    }
  });
  document.addEventListener('keydown', event => {
    if (document.querySelector('dialog[open]')) return;
    if (event.key === 'Escape' && sidebar?.classList.contains('is-open')) {
      toggle(false);
      menu.focus();
    }
    const query = document.getElementById('query');
    if (query && event.key === '/' && !event.target.matches('input,textarea,select,[contenteditable]')) {
      event.preventDefault();
      query.focus();
    }
  });
  document.getElementById('scan')?.addEventListener('close', () => {
    const consent = document.getElementById('use-vision');
    if (consent) consent.checked = false;
  });
  const filters = document.getElementById('filter-panel');
  filters?.querySelector('.qty-filter').addEventListener('input', event => {
    const threshold = event.target.value;
    const visible = [...document.querySelectorAll('.stock-item')].filter(item =>
      threshold === '' || Number(item.dataset.qty) > Number(threshold));
    document.getElementById('filter-preview').textContent =
      visible.length + ' articoli corrispondenti su questa pagina';
  });
  filters?.addEventListener('close', () => {
    filters.querySelectorAll('input').forEach(field => { field.value = field.defaultValue; });
    filters.querySelector('.qty-filter').dispatchEvent(new Event('input'));
  });
  document.querySelectorAll('.stock-photo img').forEach(img => {
    const failed = () => { img.hidden = true; };
    img.addEventListener('error', failed);
    if (img.complete && !img.naturalWidth) failed();
  });
})();
