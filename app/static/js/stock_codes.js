(() => {
  const headers = {'X-CSRFToken':document.querySelector('meta[name=csrf-token]')?.content};
  window.showCodeMatches = (root, result) => {
    root.textContent = result.error || 'Codice condiviso. Scegli una scheda.';
    for (const row of result.matches) {
      const link = document.createElement('a');
      link.href = '/articles/' + encodeURIComponent(row.barcode);
      link.className = 'stock-match';
      link.textContent = row.name + ' · ' + row.barcode + ' (' + row.fields.join(', ') + ')';
      root.append(link);
    }
  };

  const dialog = document.querySelector('#new-category');
  if (!dialog) return;
  const form = dialog.querySelector('form');
  const alert = form.querySelector('[role=alert]');
  const choices = document.querySelector('#category-options');
  let picker;
  document.addEventListener('input', event => {
    if (event.target.matches('.category-picker [name=category]')) {
      event.target.closest('.category-picker').querySelector('[name=category_id]').value = '';
    }
  });
  document.addEventListener('click', event => {
    const trigger = event.target.closest('[data-add-category]');
    if (!trigger) return;
    picker = trigger.closest('.category-picker');
    form.reset();
    form.elements.namedItem('name').value = picker.querySelector('[name=category]').value.trim();
    const parent = form.elements.namedItem('parent_id');
    parent.length = 1;
    for (const item of choices?.options || []) {
      if (item.dataset.categoryId) parent.add(new Option(item.label, item.dataset.categoryId));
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
      if (!response.ok) throw Error(result.error || 'Impossibile creare la categoria.');
      const category = result.category;
      const option = new Option(category.path || category.name, category.name);
      option.dataset.categoryId = category.id;
      choices?.append(option);
      if (origin !== picker || !dialog.open) return;
      const input = origin.querySelector('[name=category]');
      input.value = category.name;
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
      button.textContent = 'Leggi seriale da foto';
      const group = document.createElement('div');
      group.className = 'serial-tools';
      group.append('Un seriale per riga. ',button);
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
      output.textContent = 'Lettura in corso…';
      button.disabled = true;
      try {
        const response = await fetch('/api/reader',{method:'POST',headers,body:data});
        const result = await response.json();
        if (!result.choices?.length) throw Error(result.error || 'Nessun codice leggibile.');
        output.textContent = 'Seleziona il codice da inserire';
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
    group.querySelector('[data-count]').textContent = count ? ' · ' + count + ' in uscita' : '';
  });
})();
