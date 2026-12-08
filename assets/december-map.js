/* Enhance the published SVG without reloading figures or parish geometry. */
(() => {
  'use strict';
  const plot = document.getElementById('dm-shapes');
  if (!plot) return;
  const measure = document.getElementById('dm-measure');
  const units = document.getElementById('dm-units');
  const tableRows = Array.from(document.querySelectorAll('#dm-table-body tr'));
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
  function percent(link) {
    const total = count(link, 'total');
    return total ? 100 * count(link, measure.value) / total : null;
  }
  function value(link) {
    return units.value === 'share' ? percent(link) : count(link, measure.value);
  }
  function shareText(link) {
    const share = percent(link);
    return share === null ? 'Unavailable' : share.toFixed(2) + '%';
  }
  function displayValue(link) {
    return units.value === 'share' ? shareText(link) : number.format(count(link, measure.value));
  }
  function drawTable() {
    const overall = measure.value === 'total';
    document.getElementById('dm-table-title').textContent = measure.selectedOptions[0].label + ' by parish';
    document.getElementById('dm-table-measure').textContent = overall ? 'In person' : 'Ballots shown';
    document.getElementById('dm-table-share').textContent = overall ? 'Absentee' : 'Share';
    for (const row of tableRows) {
      const link = parishes.get(row.dataset.code);
      if (count(link, 'total') === null) continue;
      row.cells[1].textContent = number.format(count(link, overall ? 'in_person' : measure.value));
      row.cells[2].textContent = overall ? number.format(count(link, 'absentee')) : shareText(link);
    }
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
      const top = shapes.filter(a => value(a) !== null)
        .sort((a, b) => value(b) - value(a) || a.dataset.name.localeCompare(b.dataset.name)).slice(0, 3);
      for (const link of top) {
        const row = make('li');
        row.append(profileLink(link, link.dataset.name), make('strong', displayValue(link)));
        ranking.append(row);
      }
      detail.append(make('h4', units.value === 'share' ? 'Highest shares of parish ballots' : 'Highest ballot counts'), ranking);
      return;
    }
    detail.append(make('h4', shape.dataset.name));
    if (count(shape, 'total') === null) {
      detail.append(make('p', 'No December election in this parish.'));
    } else {
      const list = make('dl');
      list.className = 'dm-readout';
      const chosen = measure.selectedOptions[0];
      const options = Array.from(measure.options).filter(option => option.parentElement.label === 'Voting method' || option === chosen);
      for (const option of options) {
        const row = make('div');
        row.append(make('dt', option.label), make('dd', number.format(count(shape, option.value))));
        list.append(row);
      }
      detail.append(list);
      if (measure.value !== 'total') {
        detail.append(make('p', chosen.label + ' · ' + shareText(shape) + ' of the ' +
          number.format(count(shape, 'total')) + ' early and absentee ballots reported in this parish.'));
      }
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
    units.disabled = measure.value === 'total';
    if (units.disabled) units.value = 'count';
    const shares = units.value === 'share';
    let cuts = option.dataset.cuts.split(',').map(Number);
    if (shares) {
      if (['other_party', 'sex_unallocated'].includes(measure.value)) cuts = [0.1, 0.25, 0.5, 1];
      else if (measure.value === 'other_race') cuts = [1, 3, 5, 10];
      else cuts = [10, 25, 50, 75];
    }
    const fmt = n => number.format(n) + (shares ? '%' : '');
    const labels = ['Under ' + fmt(cuts[0]),
      ...cuts.slice(1).map((end, i) => shares ? fmt(cuts[i]) + ' to under ' + fmt(end) : fmt(cuts[i]) + ' to ' + fmt(end - 1)),
      fmt(cuts[cuts.length - 1]) + ' or more'];
    document.getElementById('dm-legend-title').textContent = option.label + (shares ? ' · share of parish ballots' : '');
    labels.forEach((label, i) => { legend.children[i].querySelector('span').textContent = label; });
    for (const link of shapes) {
      const n = value(link);
      if (n === null) continue;
      const label = link.dataset.name + ', ' + option.label + ', ' + displayValue(link) +
        (shares ? ' of parish ballots' : '');
      link.querySelector('path').setAttribute('class', 'dm-band-' + cuts.filter(c => n >= c).length);
      link.querySelector('title').textContent = label;
      link.setAttribute('aria-label', label);
    }
    drawTable();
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
  units.addEventListener('change', paintMeasure);
  units.disabled = measure.value === 'total';
  shapes.forEach(link => link.setAttribute('tabindex', '-1'));
  setTabStop(shapes[0]);
  select(window.CivicParish?.value || '');
  detail.setAttribute('aria-live', 'polite');
  document.getElementById('dm-controls').hidden = false;
  document.getElementById('dm-svg-desc').textContent += ' Use arrow keys to move through parishes alphabetically and Enter to select.';
})();
