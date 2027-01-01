(() => {
  const headers = {'X-CSRFToken':document.querySelector('meta[name=csrf-token]')?.content};
  window.showCodeMatches = (root, result) => {
    root.textContent = result.error || tr('Codice condiviso. Scegli una scheda.');
    for (const row of result.matches) {
      const link = document.createElement('a');
      link.href = '/articles/' + encodeURIComponent(row.barcode);
      link.className = 'stock-match';
      link.textContent = row.name + ' · ' + row.barcode + ' (' + row.fields.map(tr).join(', ') + ')';
      root.append(link);
    }
  };

  const dialog = document.querySelector('#new-category');
  if (!dialog) return;
  const form = dialog.querySelector('form');
  const alert = form.querySelector('[role=alert]');
  const choices = document.querySelector('#category-options');
  const editor = document.querySelector('#edit-categories');
  const filter = editor?.querySelector('input[type=search]');
  const rows = editor?.querySelector('.category-checks');
  filter?.addEventListener('input', () => {
    const term = filter.value.trim().toLocaleLowerCase(document.documentElement.lang);
    for (const label of rows.children) {
      label.hidden = !label.textContent.toLocaleLowerCase(document.documentElement.lang).includes(term);
    }
  });
  rows?.addEventListener('change', event => {
    const unassigned = rows.querySelector('[data-unassigned]');
    if (event.target.checked && unassigned && event.target !== unassigned) unassigned.checked = false;
  });
  let picker;
  document.addEventListener('input', event => {
    if (event.target.matches('.category-picker [name=category]')) {
      const match = [...(choices?.options || [])].filter(item => item.value === event.target.value);
      event.target.closest('.category-picker').querySelector('[name=category_id]').value =
        match.length === 1 ? match[0].dataset.categoryId : '';
    }
  });
  document.addEventListener('click', event => {
    const trigger = event.target.closest('[data-add-category]');
    if (!trigger) return;
    picker = trigger.closest('.category-picker');
    form.reset();
    form.elements.namedItem('name').value = picker === editor ? filter.value.trim() : picker.querySelector('[name=category]').value.trim();
    const parent = form.elements.namedItem('parent_id');
    parent.length = 1;
    for (const item of choices?.options || []) {
      const path = item.label || item.value;
      if (item.dataset.categoryId && path) parent.add(new Option(path, item.dataset.categoryId));
    }
    alert.textContent = '';
    dialog.showModal();
  });
  form.addEventListener('submit', async event => {
    event.preventDefault();
    const button = form.querySelector('[type=submit]');
    const origin = picker;
    button.disabled = true;
    try {
      const response = await fetch(form.action, {method:'POST', headers, body:new FormData(form)});
      const result = await response.json();
      if (!response.ok) throw Error(result.error || tr('Impossibile creare la categoria.'));
      const category = result.category;
      const option = new Option(category.path, category.path);
      option.dataset.categoryId = category.id;
      choices?.append(option);
      if (origin !== picker || !dialog.open) return;
      if (origin === editor) {
        const label = document.createElement('label');
        const box = document.createElement('input');
        box.type = 'checkbox';
        box.name = 'category_ids';
        box.value = category.id;
        box.checked = true;
        label.append(box, category.path);
        rows.prepend(label);
        box.dispatchEvent(new Event('change', {bubbles:true}));
        filter.value = '';
        filter.dispatchEvent(new Event('input'));
        dialog.close();
        box.focus();
        return;
      }
      const input = origin.querySelector('[name=category]');
      input.value = category.path;
      input.dispatchEvent(new Event('input',{bubbles:true}));
      origin.querySelector('[name=category_id]').value = category.id;
      dialog.close();
      input.focus();
    } catch (error) {
      alert.textContent = error.message;
    } finally { button.disabled = false; }
  });

  window.mountSerialInputs = root => {
    for (const field of root.querySelectorAll('textarea[name=serial_numbers]')) {
      if (field.dataset.mounted) continue;
      field.dataset.mounted = '1';
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'secondary compact';
      button.dataset.readCode = 'serial_numbers';
      button.textContent = tr('Leggi seriale da foto');
      const group = document.createElement('div');
      group.className = 'serial-tools';
      group.append(tr('Un seriale per riga. '),button);
      (field.closest('label') || field).after(group);
    }
  };
  window.mountSerialInputs(document);
  document.addEventListener('keydown', event => {
    if (event.key !== 'Enter' || !event.target.matches('[data-code-input]')) return;
    event.preventDefault();
    if (event.target.name === 'item_barcode') event.target.form.elements.namedItem('pn_barcode').focus();
    else event.target.blur();
  });
  document.addEventListener('click', event => {
    const button = event.target.closest('[data-read-code]');
    if (!button) return;
    const field = button.form.elements.namedItem(button.dataset.readCode);
    const file = document.createElement('input');
    file.type = 'file';
    file.accept = 'image/*';
    file.onchange = async () => {
      if (!file.files.length) return;
      const data = new FormData();
      data.set('photo',file.files[0]);
      const output = document.createElement('div');
      output.setAttribute('role','status');
      output.className = 'stock-read';
      button.parentElement.querySelector('.stock-read')?.remove();
      button.after(output);
      output.textContent = tr('Lettura in corso…');
      button.disabled = true;
      try {
        const response = await fetch('/api/reader',{method:'POST',headers,body:data});
        const result = await response.json();
        if (!result.choices?.length) throw Error(result.error || tr('Nessun codice leggibile.'));
        output.textContent = tr('Seleziona il codice da inserire');
        for (const value of result.choices) {
          const choice = document.createElement('button');
          choice.type = 'button';
          choice.textContent = value;
          choice.onclick = () => {
            field.value = field.name === 'serial_numbers' && field.value.trim()
              ? field.value.trimEnd() + '\n' + value : value;
            field.dispatchEvent(new Event('input',{bubbles:true}));
            field.focus();
            output.remove();
          };
          output.append(choice);
        }
      } catch (error) { output.textContent = error.message; }
      finally { button.disabled = false; }
    };
    file.click();
  });

  document.addEventListener('change', event => {
    if (!event.target.matches('.serial-out input[type=checkbox]')) return;
    const group = event.target.closest('.serial-out');
    const count = group.querySelectorAll('input:checked').length;
    const input = event.target.form.elements.namedItem(group.dataset.amount);
    input.value = Math.max(0,Number(group.dataset.original) - count);
    input.dispatchEvent(new Event('input',{bubbles:true}));
    group.querySelector('[data-count]').textContent = count ? ' · ' + count + tr(' in uscita') : '';
  });
})();
