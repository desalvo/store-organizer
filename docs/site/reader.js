(() => {
  const box = document.querySelector('.find');
  const input = document.getElementById('query');
  const chapters = [...document.querySelectorAll('article section')];
  const links = [...document.querySelectorAll('aside nav a')];
  const result = document.getElementById('results');
  const toc = document.querySelector('aside details');
  const mobile = matchMedia('(max-width: 800px)');
  const normalize = value => value.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLocaleLowerCase('it').replace(/\s+/g, ' ').trim();
  const content = chapters.map(section => normalize(section.innerText));
  box.hidden = false;
  function refresh() {
    const term = normalize(input.value);
    let count = 0;
    chapters.forEach((section, index) => {
      const match = content[index].includes(term);
      section.hidden = links[index].hidden = !match;
      if (match) count++;
    });
    result.textContent = term ? (count === 1 ? '1 capitolo trovato' : count + ' capitoli trovati') : '';
    document.getElementById('empty').hidden = count !== 0;
    if (mobile.matches && term) toc.open = count > 0;
  }
  input.addEventListener('input', refresh);
  function layout() { toc.open = !mobile.matches; }
  layout();
  mobile.addEventListener('change', layout);
  links.forEach(link => link.addEventListener('click', () => { if (mobile.matches) toc.open = false; }));
  function highlight() {
    const index = links.findIndex(a => a.hash === location.hash);
    if (index >= 0 && chapters[index].hidden) {
      input.value = '';
      refresh();
      chapters[index].scrollIntoView();
    }
    links.forEach((link, i) => {
      if (i === index) link.setAttribute('aria-current', 'location');
      else link.removeAttribute('aria-current');
    });
  }
  window.addEventListener('hashchange', highlight);
  highlight();
})();
