(() => {
  const panel = document.getElementById('dispatch');
  if (!panel) return;
  const lines = panel.querySelector('[data-lines]');
  const total = panel.querySelector('output');
  const message = panel.querySelector('[role=status]');
  const confirm = panel.querySelector('[data-dispatch]');
  const form = document.getElementById('reader');
  const cart = new Map();
  const el = (type, text) => {
    const node = document.createElement(type);
    node.textContent = text;
    return node;
  };
  const title = lot => [lot.name,lot.barcode,tr('Lotto')+' #'+lot.id,lot.tag,
      lot.location || tr('Nessuna ubicazione'),lot.quantity+' '+tr('pz')].filter(Boolean).join(' · ');
  function selection(row) {
    const {id,barcode,revision} = row.lot;
    return {id,barcode,revision,loose:row.loose ? row.loose.valueAsNumber : 0,
            serials:row.checks.filter(c => c.checked).map(c => c.value)};
  }
  function update() {
    panel.hidden = !cart.size;
    let count = 0, valid = cart.size > 0;
    for (const row of cart.values()) {
      const entry = selection(row);
      const n = entry.loose + entry.serials.length;
      if (!n || (row.loose && !row.loose.validity.valid)) valid = false;
      row.result.textContent = tr('In uscita') + ' · ' + (n || 0);
      count += n || 0;
    }
    total.textContent = tr('Totale') + ' · ' + count;
    confirm.disabled = !valid;
    message.textContent = '';
  }
  lines.addEventListener('input', update);
  function add(lot, status) {
    let row = cart.get(lot.id);
    if (row && row.lot.revision !== lot.revision) {
      status.textContent = tr('Il lotto è cambiato. Rimuovilo dalla lista e ripeti la scansione.');
      return;
    }
    if (!row) {
      if (cart.size >= 200) {
        status.textContent = tr('Massimo 200 lotti per scarico.');
        return;
      }
      const field = el('fieldset','');
      row = {lot,checks:[],result:el('strong','')};
      field.append(el('legend',title(lot)));
      if (lot.serials.length) {
        field.append(el('p',tr('Seleziona i seriali da scaricare.')));
        const list = el('div','');
        list.className = 'serial-choices';
        for (const value of lot.serials) {
          const label = el('label','');
          const input = document.createElement('input');
          input.type = 'checkbox';
          input.value = value;
          label.append(input,el('code',value));
          list.append(label);
          row.checks.push(input);
        }
        field.append(list);
      }
      const free = lot.quantity - lot.serials.length;
      if (free > 0) {
        const label = el('label',lot.serials.length ? tr('Pezzi senza seriale') : tr('Quantità da scaricare'));
        row.loose = Object.assign(document.createElement('input'),{
          name:'quantity',type:'number',min:0,max:free,value:lot.serials.length ? 0 : 1,required:true
        });
        label.append(row.loose);
        field.append(label);
      }
      const bar = el('div','');
      bar.className = 'actions-row';
      const remove = el('button',tr('Rimuovi dalla lista'));
      remove.type = 'button';
      remove.className = 'secondary';
      remove.onclick = () => { cart.delete(lot.id); field.remove(); update(); };
      bar.append(row.result,remove);
      if (row.loose && !lot.serials.length && Number(form.dataset.suggest)>0) {
        row.loose.value=Number(form.dataset.suggest);
        delete form.dataset.suggest;
      }
      field.append(bar);
      lines.append(field);
      cart.set(lot.id,row);
      window.mountStockInputs(field);
    } else if (!lot.serials.length && row.loose.valueAsNumber < lot.quantity) {
      row.loose.stepUp();
    }
    if (lot.scanned) row.checks.find(c => c.value === lot.scanned).checked = true;
    update();
    status.textContent = title(lot) + ' · ' + row.result.textContent;
    form.elements.code.value = '';
    form.elements.code.focus();
  }
  window.pickDispatch = (status, choices) => {
    if (choices.length === 1) return add(choices[0],status);
    status.textContent = tr('Scegli articolo e lotto da scaricare.');
    for (const lot of choices) {
      const choice = el('button',title(lot));
      choice.type = 'button';
      choice.className = 'reader-choice';
      choice.onclick = () => add(lot,status);
      status.append(choice);
    }
  };
  window.leaveDispatch = () => {
    if (cart.size && !window.confirm(tr('Abbandonare lo scarico senza registrarlo?'))) return false;
    cart.clear();
    lines.replaceChildren();
    update();
    return true;
  };
  confirm.onclick = async () => {
    if (confirm.disabled) return;
    const items = [], summary = [tr('Confermi lo scarico delle unità indicate?')];
    for (const row of cart.values()) {
      const entry = selection(row);
      items.push(entry);
      summary.push(title(row.lot) + '\n' + row.result.textContent +
        (entry.serials.length ? ' · ' + entry.serials.join(', ') : ''));
    }
    if (!window.confirm(summary.join('\n\n'))) return;
    panel.inert = form.inert = true;
    confirm.disabled = true;
    message.textContent = tr('Operazione in corso…');
    try {
      const response = await fetch(panel.dataset.url, {method:'POST',
        headers:{'Content-Type':'application/json','X-CSRFToken':document.querySelector('meta[name=csrf-token]').content},
        body:JSON.stringify({confirm:true,items})});
      const result = await response.json();
      if (!response.ok) {
        message.textContent = result.error || tr('Verifica la giacenza prima di riprovare.');
        return;
      }
      cart.clear();
      lines.replaceChildren();
      update();
      document.getElementById('reader-result').textContent = result.message;
      form.elements.code.value = '';
    } catch {
      message.textContent = tr('Verifica la giacenza prima di riprovare.');
    } finally {
      panel.inert = form.inert = false;
      confirm.disabled = !cart.size;
      if (!cart.size) form.elements.code.focus();
    }
  };
})();
