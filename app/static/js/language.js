(() => {
  const ui = JSON.parse(document.getElementById('ui-language').textContent);
  window.tr = key => {
    const name = key.trim();
    return Object.hasOwn(ui, name) ? key.replace(name, () => ui[name]) : key;
  };
  document.addEventListener('change', event => {
    if (event.target.id !== 'ui-choice') return;
    const form = event.target.form;
    form.elements.next.value = location.pathname + location.search + location.hash;
    form.requestSubmit();
  });
})();
