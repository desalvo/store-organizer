window.scanPhoto = async function(file) {
  const source = await createImageBitmap(file);
  try {
    const canvas = document.createElement('canvas');
    const scale = Math.min(1,2400/Math.max(source.width,source.height));
    canvas.width = source.width*scale;
    canvas.height = source.height*scale;
    canvas.getContext('2d').drawImage(source,0,0,canvas.width,canvas.height);
    return await new Promise(resolve => canvas.toBlob(resolve,'image/jpeg',.92));
  } finally { source.close(); }
};

(() => {
  const panel = document.getElementById('destination-reader');
  if (!panel) return;
  const form = panel.closest('form');
  const code = form.elements.destination_code;
  const select = form.elements.location_id;
  const status = panel.querySelector('[role=status]');
  const confirm = form.querySelector('button[type=submit]');
  const prompt = form.dataset.confirm;
  let generation = 0;
  function reset() {
    generation++;
    confirm.disabled = false;
    status.textContent = '';
    if (prompt) form.dataset.confirm = prompt;
  }
  select.addEventListener('change', () => {
    reset();
    code.value = '';
  });
  code.oninput = () => { reset(); select.value = ''; };
  async function resolve(file) {
    reset();
    select.value = '';
    if (file) code.value = '';
    if (!file && !code.value.trim()) return code.focus();
    const ticket = generation;
    confirm.disabled = true;
    status.textContent = tr('Lettura in corso…');
    try {
      const body = new FormData();
      body.set('mode','destination');
      body.set('origin',form.elements.origin.value);
      if (file) body.set('photo',await window.scanPhoto(file),'label.jpg');
      else body.set('code',code.value);
      const response = await fetch(panel.dataset.url, {method:'POST', body,
        headers:{'X-CSRFToken':form.elements.csrf_token.value}});
      const result = await response.json();
      if (generation !== ticket) return;
      if (result.choices) {
        const choose = value => { code.value = value; resolve(); };
        if (result.choices.length === 1) return choose(result.choices[0]);
        status.textContent = tr('Scegli il codice della destinazione.');
        for (const value of result.choices) {
          const button = document.createElement('button');
          button.type = 'button';
          button.className = 'reader-choice';
          button.textContent = value;
          button.onclick = () => choose(value);
          status.append(button);
        }
        return;
      }
      if (!response.ok || !result.uid) {
        status.textContent = result.error || tr('Codice non riconosciuto.');
        code.select();
        return;
      }
      let option = Array.from(select.options).find(item => item.value === result.uid);
      if (!option) select.add(new Option(result.label, result.uid));
      else option.textContent = result.label;
      select.value = result.uid;
      status.textContent = tr('Destinazione') + ' · ' + result.label;
      if (prompt) form.dataset.confirm = prompt + '\n' + status.textContent;
      if (!file && document.activeElement === code) code.select();
    } catch {
      if (generation === ticket) status.textContent = tr('Lettura non riuscita. Controlla immagine, sessione e connessione.');
    } finally { if (generation === ticket) confirm.disabled = false; }
  }
  code.addEventListener('keydown', event => {
    if (event.key === 'Enter' || (event.key === 'Tab' && !event.shiftKey && code.value.trim())) {
      event.preventDefault();
      if (!event.repeat) resolve();
    }
  });
  panel.querySelector('[data-read]').onclick = () => resolve();
  for (const input of panel.querySelectorAll('input[type=file]')) {
    input.onchange = () => { if (input.files.length) resolve(input.files[0]); input.value = ''; };
  }
})();
