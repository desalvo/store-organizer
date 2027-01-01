(() => {
  function mountStockInputs(root) {
    for (const input of root.querySelectorAll('input[type=number][name=quantity], [data-stock-form] input[type=number]')) {
      if (input.closest('.stock-stepper')) continue;
      const group = document.createElement('span');
      group.className = 'stock-stepper';
      if (!input.max) input.max = '2147483647';
      const label = input.closest('label');
      if (label) {
        if (!input.id) input.id = 'stock-amount-' + document.querySelectorAll('.stock-stepper').length;
        label.htmlFor = input.id;
        const field = document.createElement('span');
        field.className = 'stock-amount';
        label.replaceWith(field);
        field.append(label, group);
      } else {
        input.before(group);
      }
      function arrow(up) {
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = up ? '▲' : '▼';
        button.title = (up ? tr('Aumenta') : tr('Diminuisci')) + tr(' di 1');
        button.setAttribute('aria-label', button.title + ' · ' + (input.getAttribute('aria-label') || label?.textContent.trim() || tr('Quantità')));
        button.addEventListener('click', () => {
          if (input.disabled || input.readOnly) return;
          if (up) input.stepUp(); else input.stepDown();
          input.dispatchEvent(new Event('input', {bubbles:true}));
        });
        return button;
      }
      group.append(arrow(false), input, arrow(true));
    }
  }
  window.mountStockInputs = mountStockInputs;
  mountStockInputs(document);
  const transfer = document.getElementById('transfer');
  if (transfer && location.hash === '#transfer') transfer.open = true;
  const search = document.getElementById('place-search');
  search?.addEventListener('input', () => {
    const fold = value => value.toLocaleLowerCase(document.documentElement.lang).normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    const filter = fold(search.value.trim());
    let count = 0;
    for (const card of document.querySelectorAll('[data-place]')) {
      card.hidden = !fold(card.dataset.place).includes(filter);
      if (!card.hidden) count++;
    }
    document.getElementById('place-count').textContent = count ? count + tr(' ubicazioni') : tr('Nessuna ubicazione trovata');
  });
  document.getElementById('print-place')?.addEventListener('click', () => window.print());
  const dialog = document.getElementById('new-location');
  if (!dialog) return;
  const form = dialog.querySelector('form');
  const error = form.querySelector('[role=alert]');
  let target;
  document.addEventListener('click', event => {
    const button = event.target.closest('[data-add-location]');
    if (!button) return;
    target = button.closest('.place-picker').querySelector('select');
    error.textContent = '';
    form.reset();
    dialog.showModal();
  });
  dialog.querySelector('[data-cancel-place]').addEventListener('click', () => dialog.close());
  form.addEventListener('submit', async event => {
    event.preventDefault();
    const origin = target;
    const submit = form.querySelector('[type=submit]');
    if (submit.disabled) return;
    submit.disabled = true;
    try {
      const response = await fetch(form.action, {method:'POST', body:new FormData(form),
        headers:{'X-CSRFToken':document.querySelector('meta[name=csrf-token]').content}});
      const place = await response.json();
      if (!response.ok) throw new Error(place.error || tr('Salvataggio non riuscito'));
      const selectors = Array.from(document.querySelectorAll('.place-picker select'));
      const template = document.getElementById('manual-place');
      if (template) selectors.push(template.content.querySelector('select'));
      for (const select of selectors) select.add(new Option(place.label, place.uid));
      if (origin !== target || !dialog.open) return;
      target.value = place.uid;
      target.dispatchEvent(new Event('change', {bubbles:true}));
      dialog.close();
      target.focus();
    } catch (e) {
      error.textContent = e.message;
    } finally { submit.disabled = false; }
  });
})();

(() => {
  const list = document.getElementById('purchase-suggestions');
  if (!list) return;
  let timer, revision = 0;
  function refresh(event) {
    const field = event.target;
    if (field.name !== 'purchase_url') return;
    const id = ++revision;
    clearTimeout(timer);
    list.replaceChildren();
    const q = field.value.trim();
    if (!q) return;
    timer = setTimeout(async () => {
      try {
        const response = await fetch(list.dataset.url, {method:'POST',
          headers:{'X-CSRFToken':document.querySelector('meta[name=csrf-token]').content},
          body:new URLSearchParams({q,exclude:field.dataset.exclude || ''})});
        if (!response.ok) return;
        const {urls} = await response.json();
        if (revision === id) list.replaceChildren(...urls.map(url => new Option(url,url)));
      } catch { /* The URL can always be entered manually. */ }
    },180);
  }
  document.addEventListener('input',refresh);
  document.addEventListener('focusin',refresh);
})();
