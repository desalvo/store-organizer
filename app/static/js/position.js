// A submitted form may redirect back to the same page. Keep the point in the
// document, including expanded sections, without persisting form values.
(() => {
  const key = 'storeOrganizerActionPosition';
  const main = document.getElementById('main');
  const sections = () => [...main.querySelectorAll('details')];
  const sectionKey = (el, index) => el.dataset.plugin || el.id || index;
  const forms = () => [...main.querySelectorAll('form')];

  window.addEventListener('submit', event => {
    const form = event.target;
    if (event.defaultPrevented || form.target || event.submitter?.formTarget ||
        form.matches('#work-search, #bulk-selection, #bulk-edit, #print-options') ||
        !(main.contains(form) || form.matches('.language-switch')) ||
        !(form.method === 'post' || form.matches('.vision-picker'))) return;

    const plugin = form.closest('[data-plugin]');
    const list = forms();
    const state = {
      path: location.pathname, time: Date.now(), y: scrollY,
      plugin: plugin?.dataset.plugin, form: list.indexOf(form), count: list.length,
      top: (plugin || form).getBoundingClientRect().top,
      inline: form.matches('.preserve-open-category'),
      open: sections().flatMap((el, i) => el.open ? [sectionKey(el, i)] : [])
    };
    try {
      sessionStorage.setItem(key, JSON.stringify(state));
    } catch { /* Storage can be unavailable in private browsing. */ }
  });

  let state;
  try {
    const raw = sessionStorage.getItem(key);
    if (!raw) return;
    sessionStorage.removeItem(key);
    state = JSON.parse(raw);
  } catch { return; }
  if (!main || !state || !Array.isArray(state.open) || state.path !== location.pathname || Date.now() - state.time > 120000 ||
      (location.hash && !(state.inline && location.hash === '#inventory-list')) ||
      ['reload', 'back_forward'].includes(performance.getEntriesByType('navigation')[0]?.type)) return;

  sections().forEach((el, i) => {
    if (state.open.includes(sectionKey(el, i))) el.open = true;
  });
  const list = forms();
  const plugin = state.plugin && [...main.querySelectorAll('[data-plugin]')]
    .find(el => el.dataset.plugin === state.plugin);
  const anchor = state.plugin ? plugin : list.length === state.count && list[state.form];
  // Show the server's response alongside the plugin instead of above the fold.
  const notices = main.querySelectorAll(':scope > .flash');
  if (plugin) plugin.append(...notices);
  else if (state.y && anchor && anchor.matches('.provider-config, .config-form, [data-feedback]')) {
    anchor.after(...notices);
  }
  if (!state.y) return;

  function restore() {
    const y = anchor && anchor.getClientRects().length
      ? scrollY + anchor.getBoundingClientRect().top - state.top : state.y;
    window.scrollTo(0, Math.max(0, y));
  }
  restore();
  // Fonts and browser fragment navigation can shift content at load time.
  window.addEventListener('pageshow', event => {
    if (!event.persisted) restore();
  }, {once:true});
})();
