/* Enhance the published SVG without reloading figures or parish geometry. */
(() => {
  'use strict';
  const plot = document.getElementById('dm-shapes');
  if (!plot) return;
  const measure = document.getElementById('dm-measure');
  const legend = document.getElementById('dm-legend');
  const detail = document.getElementById('dm-detail');
  const shapes = Array.from(plot.querySelectorAll('a[data-code]'));
  const parishes = new Map(shapes.map(link => [link.dataset.code, link]));
  const number = new Intl.NumberFormat('en-US');
  let selected = '';
  let focusLink = null;

  function make(tag, text) {
    const element = document.createElement(tag);
    if (text !== undefined) element.textContent = text;
    return element;
  }
  function count(link, metric) {
    const field = link.getAttribute('data-' + metric.replace('_', '-'));
    return field === null ? null : Number(field);
  }
  function profileLink(shape, label) {
    const a = make('a', label);
    a.href = shape.getAttribute('href');
    a.dataset.openParish = shape.dataset.code;
    return a;
  }
  function setTabStop(shape) {
    if (focusLink) focusLink.setAttribute('tabindex', '-1');
    focusLink = shape;
    focusLink.setAttribute('tabindex', '0');
  }
  function showDetail() {
    const shape = parishes.get(selected);
    detail.replaceChildren();
    if (!shape) {
      const ranking = make('ol');
      ranking.className = 'dm-ranking';
      const top = shapes.filter(a => count(a, measure.value) !== null)
        .sort((a, b) => count(b, measure.value) - count(a, measure.value) || a.dataset.name.localeCompare(b.dataset.name)).slice(0, 3);
      for (const link of top) {
        const row = make('li');
        row.append(profileLink(link, link.dataset.name), make('strong', number.format(count(link, measure.value))));
        ranking.append(row);
      }
      detail.append(make('h4', 'Highest ballot counts'), ranking);
      return;
    }
    detail.append(make('h4', shape.dataset.name));
    if (count(shape, 'total') === null) {
      detail.append(make('p', 'No December election in this parish.'));
    } else {
      const list = make('dl');
      list.className = 'dm-readout';
      for (const option of measure.options) {
        const row = make('div');
        row.append(make('dt', option.label), make('dd', number.format(count(shape, option.value))));
        list.append(row);
      }
      detail.append(list);
    }
    detail.append(profileLink(shape, count(shape, 'total') === null ? 'Explore selected parish' : 'See parish breakdowns by party, race and sex'));
  }
  function select(code) {
    if (parishes.has(selected)) parishes.get(selected).removeAttribute('aria-current');
    selected = parishes.has(code) ? code : '';
    if (selected) {
      const link = parishes.get(selected);
      link.setAttribute('aria-current', 'true');
      setTabStop(link);
    }
    showDetail();
  }
  function paintMeasure() {
    const option = measure.selectedOptions[0];
    const cuts = option.dataset.cuts.split(',').map(Number);
    const fmt = n => number.format(n);
    const labels = [`Under ${fmt(cuts[0])}`,
      ...cuts.slice(1).map((end, i) => `${fmt(cuts[i])} to ${fmt(end - 1)}`),
      `${fmt(cuts[cuts.length - 1])} or more`];
    document.getElementById('dm-legend-title').textContent = option.label;
    labels.forEach((label, i) => { legend.children[i].querySelector('span').textContent = label; });
    for (const link of shapes) {
      const n = count(link, measure.value);
      if (n === null) continue;
      const label = link.dataset.name + ', ' + fmt(n) + ' ' + option.label.toLowerCase();
      link.querySelector('path').setAttribute('class', 'dm-band-' + cuts.filter(c => n >= c).length);
      link.querySelector('title').textContent = label;
      link.setAttribute('aria-label', label);
    }
    showDetail();
  }
  function pick(link) {
    if (window.CivicParish) window.CivicParish.select(link.dataset.code);
    else select(link.dataset.code);
  }
  plot.addEventListener('click', event => {
    const link = event.target.closest('a[data-code]');
    if (!link || event.button !== 0 || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
    event.preventDefault();
    pick(link);
  });
  plot.addEventListener('keydown', event => {
    const link = event.target.closest('a[data-code]');
    if (!link) return;
    if (event.key === ' ') {
      event.preventDefault();
      pick(link);
      return;
    }
    const i = shapes.indexOf(link);
    const last = shapes.length - 1;
    const next = {ArrowRight: Math.min(i + 1, last), ArrowDown: Math.min(i + 1, last),
      ArrowLeft: Math.max(0, i - 1), ArrowUp: Math.max(0, i - 1), Home: 0, End: last}[event.key];
    if (next === undefined) return;
    event.preventDefault();
    setTabStop(shapes[next]);
    shapes[next].focus();
  });
  document.addEventListener('civic:parish', event => select(event.detail));
  measure.addEventListener('change', paintMeasure);
  shapes.forEach(link => link.setAttribute('tabindex', '-1'));
  setTabStop(shapes[0]);
  select(window.CivicParish?.value || '');
  detail.setAttribute('aria-live', 'polite');
  document.getElementById('dm-controls').hidden = false;
  document.getElementById('dm-svg-desc').textContent += ' Use arrow keys to move through parishes alphabetically and Enter to select.';
})();
