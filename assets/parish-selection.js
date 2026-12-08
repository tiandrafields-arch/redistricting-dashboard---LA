/* Parish is the only personal selection shared in a December profile URL. */
(() => {
  'use strict';
  const picker = document.getElementById('civic-parish-select');
  if (!picker) return;
  const profile = document.getElementById('december-parish-profile');
  const coverage = document.getElementById('dec-profile-ballot');
  const valid = new Set(Array.from(picker.options, item => item.value));
  const fromURL = () => {
    const code = new URL(location.href).searchParams.get('parish') || '';
    return valid.has(code) ? code : '';
  };
  let current = fromURL();
  const archive = document.getElementById('november-archive');
  function showLinkedSection() {
    const url = new URL(location.href);
    let id = url.hash.slice(1);
    if (id === 'parish-map' || id === 'parish-comparison') {
      const historical = id === 'parish-comparison' || ['view', 'group', 'measure'].some(key => url.searchParams.has(key));
      id = historical ? 'november-parish-map' : 'december-parish-map';
      url.hash = id;
      history.replaceState(null, '', url);
    }
    const target = document.getElementById(id);
    if (!target) return;
    if (archive && (target === archive || archive.contains(target))) archive.open = true;
    if (id === 'november-parish-map' || id === 'december-parish-map') {
      requestAnimationFrame(() => target.scrollIntoView({block: 'start', behavior: 'instant'}));
    }
  }
  showLinkedSection();
  window.addEventListener('hashchange', showLinkedSection);
  document.querySelector('a[href="#november-archive"]')?.addEventListener('click', () => {
    if (archive) archive.open = true;
  });

  function showCoverage(code) {
    coverage.replaceChildren();
    const source = code && document.querySelector('#dec-parish-list [data-code="' + code + '"] .dec-record-coverage');
    coverage.hidden = !source;
    if (!source) return;
    const title = document.createElement('h3');
    title.textContent = 'What is on the ballot here?';
    coverage.append(title, source.cloneNode(true));
  }

  function paint() {
    picker.value = current;
    showCoverage(current);
    return window.CivicDecemberProfile?.render(current);
  }

  function select(code) {
    if (!valid.has(code) || code === current) return;
    current = code;
    const url = new URL(location.href);
    if (code) url.searchParams.set('parish', code);
    else url.searchParams.delete('parish');
    if (/^#dec-parish-\d{2}$/.test(url.hash)) url.hash = 'december-parish-profile';
    history.replaceState(null, '', url);
    paint();
    document.dispatchEvent(new CustomEvent('civic:parish', {detail: code}));
  }
  window.CivicParish = Object.freeze({select, get value() { return current; }});
  picker.addEventListener('change', () => select(picker.value));

  document.addEventListener('click', event => {
    const open = event.target.closest('a[data-open-parish]');
    if (!open || event.button !== 0 || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
    event.preventDefault();
    select(open.dataset.openParish);
    location.hash = 'december-parish-profile';
    profile.focus({preventScroll: true});
    profile.scrollIntoView({block: 'start'});
  });
  window.addEventListener('popstate', () => {
    const code = fromURL();
    if (code !== current) select(code);
  });
  document.addEventListener('DOMContentLoaded', async () => {
    document.documentElement.dataset.civicReady = 'true';
    document.getElementById('civic-picker-control').hidden = false;
    const initialAddress = location.href;
    const initialProfile = paint();
    const shared = location.hash.match(/^#dec-parish-(\d{2})$/);
    if (shared && current === shared[1]) {
      history.replaceState(null, '', location.pathname + location.search + '#december-parish-profile');
      requestAnimationFrame(() => profile.scrollIntoView({block: 'start', behavior: 'instant'}));
    } else if (current && location.hash === '#november-parish-map') {
      // The shared parish profile above the archive grows when its data and fonts arrive.
      await Promise.all([initialProfile, document.fonts?.ready]);
      if (location.href === initialAddress) showLinkedSection();
    }
  });
})();
