(() => {
  async function prepare(file, turns = 0) {
    const image = new Image();
    const reader = new FileReader();
    image.src = await new Promise((resolve, reject) => {
      reader.onload = () => resolve(reader.result);
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });
    await image.decode();
    const scale = Math.min(1, 2200 / Math.max(image.naturalWidth, image.naturalHeight));
    const canvas = document.createElement('canvas');
    const width = Math.round(image.naturalWidth * scale);
    const height = Math.round(image.naturalHeight * scale);
    canvas.width = turns % 2 ? height : width;
    canvas.height = turns % 2 ? width : height;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = 'white';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.translate(canvas.width / 2, canvas.height / 2);
    ctx.rotate(turns * Math.PI / 2);
    ctx.drawImage(image, -width / 2, -height / 2, width, height);
    const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', 0.9));
    if (!blob || blob.size > 3800000) throw new Error('size');
    const preview = new Image();
    preview.alt = 'Anteprima etichetta';
    preview.src = canvas.toDataURL('image/jpeg', 0.5);
    return {blob, preview, original: file, turns};
  }

  const dialog = document.getElementById('product-studio');
  const get = name => dialog.querySelector('#studio-' + name);
  const original = get('original'), result = get('result'), use = get('use'), keep = get('keep');
  const cut = get('cut'), enhance = get('enhance'), replace = get('replace'), status = get('status');

  function urlFor(blob) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = reject;
      reader.readAsDataURL(blob);
    });
  }

  function review(file) {
    return new Promise(resolve => {
      let photo, proposed, point, serial = 0, pending;
      const message = text => { status.textContent = text; };

      async function render() {
        if (!photo) return;
        const current = ++serial;
        pending?.abort();
        use.disabled = true;
        proposed = null;
        result.setAttribute('aria-busy', 'true');
        result.src = original.src;
        message('Preparo l’anteprima sul server locale…');
        try {
          let blob = photo.blob, isolated = false;
          if (cut.checked || enhance.checked) {
            const body = new FormData();
            body.set('photo', photo.blob, 'photo.jpg');
            body.set('cut', cut.checked ? '1' : '0');
            body.set('enhance', enhance.checked ? '1' : '0');
            if (point && cut.checked) {
              body.set('x', point.x);
              body.set('y', point.y);
            }
            pending = new AbortController();
            const response = await fetch('/api/articles/photo-preview', {
              method: 'POST', body, signal: pending.signal,
              headers: {'X-CSRFToken': document.querySelector('meta[name=csrf-token]').content}
            });
            if (!response.ok || response.headers.get('Content-Type') !== 'image/jpeg') throw new Error();
            isolated = response.headers.get('X-Product-Isolated') === '1';
            blob = await response.blob();
          }
          const src = await urlFor(blob);
          if (current !== serial) return;
          result.src = src;
          await result.decode();
          if (current !== serial) return;
          proposed = blob;
          use.disabled = false;
          if (cut.checked && !isolated) {
            message('Contorno incerto. Ho mantenuto tutta la foto. Tocca il prodotto o prova su uno sfondo uniforme.');
          } else {
            message((isolated ? 'Prodotto isolato' : 'Inquadratura intera') +
              (enhance.checked ? ' · Contrasto e nitidezza migliorati.' : ' · Colori originali.'));
          }
        } catch {
          if (current === serial) message('Anteprima non disponibile. Puoi usare l’originale o sostituire la foto.');
        } finally {
          if (current === serial) result.setAttribute('aria-busy', 'false');
        }
      }

      async function load(source) {
        const current = ++serial;
        pending?.abort();
        photo = proposed = point = null;
        keep.disabled = use.disabled = cut.disabled = enhance.disabled = true;
        original.removeAttribute('src');
        result.removeAttribute('src');
        cut.checked = enhance.checked = true;
        message('Apro la foto…');
        try {
          const raw = await prepare(source);
          if (current !== serial) return;
          photo = raw;
          original.src = raw.preview.src;
          keep.disabled = cut.disabled = enhance.disabled = false;
          render();
        } catch {
          if (current === serial) message('Foto non leggibile. Scegli un’altra immagine JPEG, PNG o WebP.');
        }
      }
      function choose(cover) {
        if (!photo || !cover) return;
        finish({...photo, cover});
      }
      original.onclick = event => {
        if (!photo) return;
        const rect = original.getBoundingClientRect();
        point = {x: (event.clientX - rect.left)/rect.width, y: (event.clientY - rect.top)/rect.height};
        cut.checked = true;
        render();
      };
      cut.onchange = enhance.onchange = render;
      use.onclick = () => choose(proposed);
      keep.onclick = () => choose(photo?.blob);
      replace.onchange = () => {
        const next = replace.files[0];
        replace.value = '';
        if (next) load(next);
      };
      // A native close event is queued and can arrive after the next file is open.
      // Dispose this selection synchronously, including when Escape cancels the dialog.
      function finish(answer = null) {
        ++serial;
        pending?.abort();
        original.removeAttribute('src');
        result.removeAttribute('src');
        for (const control of dialog.querySelectorAll('input,button,img')) {
          control.onclick = control.onchange = null;
        }
        dialog.oncancel = null;
        dialog.close();
        resolve(answer);
      }
      get('cancel').onclick = () => finish();
      dialog.oncancel = event => {
        event.preventDefault();
        finish();
      };
      dialog.showModal();
      dialog.scrollTop = 0;
      load(file);
    });
  }

  function mount(container) {
    const picker = container.querySelector('[data-photo-picker]');
    if (!picker || picker.childElementCount) return;
    picker.append(document.getElementById('product-picker').content.cloneNode(true));
    const form = picker.closest('form'), thumb = picker.querySelector('img');
    const reset = picker.querySelector('button'), hint = picker.querySelector('small');
    let approved;
    for (const input of picker.querySelectorAll('input')) {
      input.onchange = async () => {
        const file = input.files[0];
        input.value = '';
        if (!file) return;
        const choice = await review(file);
        if (!choice) return;
        thumb.src = await urlFor(choice.cover);
        approved = choice.cover;
        thumb.hidden = reset.hidden = false;
        hint.textContent = 'Foto pronta. Salva l’articolo per confermare.';
      };
    }
    reset.onclick = () => {
      approved = null;
      thumb.removeAttribute('src');
      thumb.hidden = reset.hidden = true;
      hint.textContent = 'Nessuna nuova foto selezionata.';
    };
    form.addEventListener('formdata', event => {
      if (approved) event.formData.set('image_file', approved, 'product.jpg');
    });
    form.addEventListener('reset', reset.onclick);
  }
  window.ProductPhoto = {mount, prepare, review, urlFor};
  mount(document);
})();
