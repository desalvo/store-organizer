(() => {
  const toolbar = document.querySelector('#bulk-selection');
  const form = document.querySelector('#bulk-edit');
  const root = toolbar || form;
  if (!root) return;
  const transfer = form?.dataset.action === 'transfer';
  const checks = [...document.querySelectorAll(toolbar ? '[form=bulk-selection][name=selected]' : '[data-include]')];
  const all = root.querySelector('[data-select-page]');
  const rows = [...root.querySelectorAll('.bulk-row')];

  function sync() {
    const count = checks.filter(c => c.checked).length;
    root.querySelector('output b').textContent = count;
    if (all) {
      all.checked = count > 0 && count === checks.length;
      all.indeterminate = count > 0 && count < checks.length;
    }
    if (toolbar) {
      toolbar.hidden = !checks.length;
      for (const button of toolbar.querySelectorAll('button')) button.disabled = !count;
    }
    if (!transfer) return;
    for (const row of rows) {
      const active = row.querySelector('[data-include]').checked;
      const input = row.querySelector('[name=quantity]');
      const amount = input.valueAsNumber;
      const full = amount === Number(input.max);
      input.disabled = !active;
      for (const b of row.querySelectorAll('.stock-stepper button')) b.disabled = !active;
      row.querySelector('.bulk-amount output').value = active && Number.isInteger(amount) && amount >= 1 && amount <= Number(input.max) ? input.max - amount : '—';
      const numbers = row.querySelector('fieldset');
      if (!numbers) continue;
      numbers.hidden = !active || full;
      row.querySelector('.bulk-whole').hidden = !active || !full;
      const selected = numbers.querySelectorAll(':checked').length;
      const loose = input.max - numbers.querySelectorAll('input').length;
      numbers.querySelector('output').value = selected;
      input.setCustomValidity(!full && active && (selected > amount || amount - selected > loose) ?
          tr('Verifica i seriali selezionati e le quantità nelle due ubicazioni.') : '');
    }
  }
  all?.addEventListener('change', () => {
    for (const box of checks) box.checked = all.checked;
    sync();
  });
  for (const box of checks) box.addEventListener('change', sync);
  window.addEventListener('pageshow', sync);
  sync();
  if (!form) return;
  const dialog = document.getElementById('bulk-review');
  const apply = dialog.querySelector('[data-apply]');
  const submit = form.querySelector('button[type=submit]');
  const error = form.querySelector('[role=alert]');
  const failure = dialog.querySelector('[role=alert]');
  const csrf = form.elements.csrf_token.value;
  let reviewed = null;
  let pending = false;
  form.addEventListener('input', () => { error.hidden = true; sync(); });

  function selection() {
    const items = rows.filter(row => row.querySelector('[data-include]').checked).map(row => {
      const item = {barcode: row.dataset.barcode, revision: row.dataset.revision};
      if (transfer) {
        const input = row.querySelector('[name=quantity]');
        item.id = Number(row.dataset.id);
        item.amount = input.valueAsNumber;
        item.serials = item.amount === Number(input.max) ? [] :
            [...row.querySelectorAll('[name=serial]:checked')].map(box => box.value);
      }
      return item;
    });
    if (transfer) return {action:'transfer', items, destination:form.elements.location_id.value,
                          scan:form.elements.destination_code.value.trim()};
    const categories = [...form.querySelectorAll('[name=category_ids]:checked')].map(box => Number(box.value));
    return {action:'categories', items, categories, mode:form.elements.mode.value};
  }

  async function send(url, data) {
    const response = await fetch(url, {method:'POST', headers:{'X-CSRFToken':csrf, 'Content-Type':'application/json'},
                                      body:JSON.stringify(data)});
    const result = await response.json().catch(() => null);
    if (!response.ok || !result) throw new Error(result?.error || tr('Operazione non riuscita. Ricarica la pagina e verifica i dati.'));
    return result;
  }

  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (pending) return;
    error.hidden = failure.hidden = true;
    const data = selection();
    pending = submit.disabled = true;
    try {
      const result = await send(form.action, data);
      reviewed = {...data, receipt:result.receipt, confirm:true};
      // The server renders this fragment with Jinja autoescaping, just like the editor.
      dialog.querySelector('[data-summary]').innerHTML = result.summary;
      dialog.showModal();
      dialog.scrollTop = 0;
    } catch (e) {
      error.textContent = e.message;
      error.hidden = false;
    } finally { pending = submit.disabled = false; }
  });
  dialog.addEventListener('cancel', event => { if (pending) event.preventDefault(); });
  apply.addEventListener('click', async () => {
    if (!reviewed || pending) return;
    pending = apply.disabled = true;
    dialog.querySelector('[data-dismiss]').disabled = true;
    try {
      await send(form.dataset.apply, reviewed);
      location.replace(document.getElementById('bulk-back').href);
    } catch (e) {
      failure.textContent = e.message;
      failure.hidden = false;
      pending = apply.disabled = false;
      dialog.querySelector('[data-dismiss]').disabled = false;
    }
  });
})();
