(() => {
  const meta = document.querySelector('meta[name=warehouse]');
  const scope = meta.dataset.user + '/' + meta.content;
  try {
    if (sessionStorage.getItem('inventory-scope') !== scope) {
      for (const key of Object.keys(sessionStorage)) {
        if (key.startsWith('storeOrganizer') || ['so-shelf', 'work-pick'].includes(key))
          sessionStorage.removeItem(key);
      }
      sessionStorage.setItem('inventory-scope', scope);
    }
  } catch { /* Storage may be disabled in private browsing. */ }
  window.addEventListener('pageshow', event => { if (event.persisted) location.reload(); });

  function selectCard(data) {
    return new Promise(resolve => {
      const dialog = document.createElement('dialog');
      dialog.id = 'catalog-choice';
      const add = (tag, text) => {
        const node = document.createElement(tag);
        node.textContent = text;
        dialog.append(node);
        return node;
      };
      add('h2', data.code);
      add('p', data.error);
      add('p', tr('Condividi nome, produttore, descrizione e foto. Lotti e documenti restano separati.'));
      const choice = (label, value) => {
        const btn = add('button', label);
        btn.type = 'button';
        btn.onclick = () => dialog.close(value);
      };
      for (const item of data.catalog_choice) {
        choice(tr('Usa articolo esistente') + ' · ' + [item.name, item.brand].filter(Boolean).join(' · '), item.token);
      }
      choice(tr('Crea articolo indipendente'), 'new');
      choice(tr('Annulla'), '');
      dialog.onclose = () => {
        dialog.remove();
        resolve(dialog.returnValue);
      };
      document.body.append(dialog);
      dialog.showModal();
    });
  }

  // Keep the original file, serials and editable fields during confirmation.
  const send = window.fetch.bind(window);
  window.fetch = async (input, options = {}) => {
    if (input instanceof Request) return send(input, options);
    const url = new URL(input, location.href);
    if (url.origin !== location.origin) return send(input, options);
    const headers = new Headers(options.headers);
    headers.set('X-Store-Warehouse', meta.content);
    const answers = {};
    while (true) {
      const response = await send(input, {...options, headers});
      if (response.status !== 409 || options.method?.toUpperCase() !== 'POST') return response;
      const data = await response.clone().json().catch(() => null);
      if (!data?.catalog_choice?.length || answers[data.choice_key]) return response;
      for (const item of [data, ...(data.additional_choices || [])]) {
        const answer = await selectCard({...item, error:data.error});
        if (!answer) return response;
        answers[item.choice_key] = answer;
      }
      if (options.body instanceof FormData || options.body instanceof URLSearchParams) {
        options.body.set('catalog_choices', JSON.stringify(answers));
      } else {
        headers.set('X-Catalog-Choices', JSON.stringify(answers));
      }
    }
  };
})();
