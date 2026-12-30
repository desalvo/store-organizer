(() => {
  const panel = document.querySelector('[data-status-url]');
  const state = document.getElementById('state');
  const bar = document.getElementById('progress');
  const test = document.querySelector('button[value="test"]');
  const picker = document.getElementById('vision-profile');
  picker.addEventListener('change', () => picker.form.requestSubmit());
  async function refresh() {
    if (!document.hidden) {
      try {
        const response = await fetch(panel.dataset.statusUrl, {cache: 'no-store'});
        if (response.ok && !response.redirected) {
          const info = await response.json();
          state.dataset.phase = info.phase;
          state.textContent = info.detail || 'Supervisore non disponibile';
          document.getElementById('space').textContent = info.free + ' GiB liberi · ' +
            (info.installed.join(', ').toUpperCase() || 'Nessun modello');
          bar.hidden = info.phase !== 'download';
          bar.value = info.progress;
          test.disabled = !info.enabled;
        }
      } catch { state.textContent = 'Stato non disponibile. Riprovo tra poco.'; }
    }
    window.setTimeout(refresh, 3000);
  }
  window.setTimeout(refresh, 1500);
})();
