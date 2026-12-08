/* Compare the Legislature's plans in a single map and coordinate shared parish selection. */
(() => {
  'use strict';
  const section = document.getElementById('district-boundaries');
  if (!section) return;
  const find = selector => section.querySelector(selector);
  const parishInput = find('#dx-parish');
  const status = find('#dx-status');
  const explorer = find('#dx-explorer');
  const choices = find('#dx-picks');
  const panel = find('#dx-selection');
  const rows = new Map(Array.from(section.querySelectorAll('#dx-table tbody tr'), r => [r.dataset.code, r]));
  const colors = ['#bad1db', '#c7bddd', '#e9c9ae', '#c1d5b1', '#dcc888', '#62a8ab'];
  const counts = new Intl.NumberFormat('en-US');
  // 2025 U.S. Census Gazetteer, Louisiana places, INTPTLAT and INTPTLONG for incorporated cities in East Baton Rouge.
  const cityPoints = [
    ['Baton Rouge', 30.442174, -91.130894], ['Zachary', 30.664377, -91.165778],
    ['Central', 30.559305, -91.035507], ['Baker', 30.583197, -91.158179],
    ['St. George', 30.363994, -91.026354]
  ];
  let code = window.CivicParish?.value || '17';
  let year = '2026';
  let district = null;
  let map, boundaries, labels, cities, plans;
  let loading = false;

  function node(tag, text, className) {
    const result = document.createElement(tag);
    if (text !== undefined) result.textContent = text;
    if (className) result.className = className;
    return result;
  }
  function link(label, href) {
    const a = node('a', label);
    a.href = href;
    return a;
  }
  function districtLabel(number) {
    return 'District ' + number;
  }
  function districtList(numbers) {
    return (numbers.length === 1 ? 'District ' : 'Districts ') +
      new Intl.ListFormat('en-US', {type: 'conjunction'}).format(numbers.map(String));
  }
  function notes() {
    const old = plans['2024'].get(code).map(f => f.properties.district).sort();
    const now = plans['2026'].get(code).map(f => f.properties.district).sort();
    const changes = [];
    for (const {properties} of plans['2026'].get(code)) {
      for (const prior of properties.received_from || []) {
        changes.push(districtLabel(prior) + ' to ' + districtLabel(properties.district));
      }
    }
    const changed = old.join(',') !== now.join(',');
    let text = changed ? '2024 included ' + districtList(old) + '. 2026 includes ' + districtList(now) + '. ' :
      'Both plans include ' + districtList(now) + '. ';
    if (changes.length) text += 'Mapped areas shifted from ' + changes.join(' and from ') + '.';
    else if (old.length === 1 && !changed) text += 'The parish is entirely in that district in both plans.';
    else text += 'Switch plans to inspect the local boundary.';
    find('#dx-change').textContent = text.trim();
  }
  function paintPanel() {
    const row = rows.get(code);
    const title = node('h5', districtLabel(district) + (year === '2024' ? ' in 2024' : ' in 2026'));
    panel.replaceChildren(title);
    if (year === '2024') {
      panel.append(node('p', 'This is the 2024 congressional plan. Select 2026 to see December participation and the runoff candidates.'));
      return;
    }
    const part = row.querySelector('[data-district="' + district + '"]');
    if (!row.dataset.total) {
      panel.append(node('p', 'The Secretary of State lists no December 12 election in this parish.'));
    } else if (part) {
      const readout = node('dl', undefined, 'dx-numbers');
      const number = (label, value) => {
        const group = node('div');
        group.append(node('dt', label), node('dd', counts.format(Number(value))));
        readout.append(group);
      };
      number('Ballots in this district’s portion of the parish', part.dataset.total);
      number('In person', part.dataset.inPerson);
      number('Absentee', part.dataset.absentee);
      panel.append(readout, node('p', 'Parishwide · ' + counts.format(Number(row.dataset.total)) +
        ' ballots. Figures through ' + section.dataset.through + ' cover every contest on those ballots.', 'dx-caption'));
    } else {
      panel.append(node('p', 'The December workbook has no separate count for this district portion.'));
    }
    if ([5, 6].includes(district) && row.dataset.total) {
      const roster = document.querySelector('#house-district-' + district + ' .runoff-roster');
      if (roster) {
        const people = node('ul', undefined, 'dx-roster');
        for (const person of roster.children) {
          const entry = node('li');
          const portrait = person.querySelector('img').cloneNode(false);
          portrait.removeAttribute('class');
          const identity = node('div');
          identity.append(person.querySelector('strong').cloneNode(true), person.querySelector('span').cloneNode(true));
          entry.append(portrait, identity);
          people.append(entry);
        }
        panel.append(node('h6', 'December 12 House runoff'), people);
      }
      panel.append(link('Open District ' + district + ' brief (PDF)', 'assets/briefs/congressional-district-' + district + '.pdf'));
    } else if (row.dataset.total) {
      panel.append(node('p', 'There is no December U.S. House runoff in this district.'));
    }
    panel.append(link('Check my official sample ballot', 'https://voterportal.sos.la.gov/sampleballot'));
  }
  function style(feature) {
    const n = feature.properties.district;
    return {color: '#284047', weight: n === district ? 2.6 : 1.2, opacity: 1,
      fillColor: colors[n - 1], fillOpacity: n === district ? .87 : .58};
  }
  function choose(n) {
    district = n;
    boundaries.setStyle(style);
    boundaries.eachLayer(layer => {
      if (layer.feature.properties.district === n) layer.bringToFront();
    });
    for (const button of choices.children) {
      button.setAttribute('aria-pressed', String(Number(button.dataset.district) === n));
    }
    paintPanel();
  }
  function paintMap(fit) {
    if (!plans || !map) return;
    parishInput.value = code;
    const records = plans[year].get(code);
    const numbers = records.map(f => f.properties.district).sort();
    if (!numbers.includes(district)) {
      district = year === '2026' ? numbers.find(n => n === 5 || n === 6) || numbers[0] : numbers[0];
    }
    const name = rows.get(code).cells[0].textContent;
    find('#dx-parish-title').textContent = name;
    find('#dx-map').setAttribute('aria-label', name + ' congressional boundaries under the ' + year + ' plan');
    notes();
    choices.replaceChildren();
    for (const n of numbers) {
      const button = node('button', districtLabel(n));
      button.type = 'button';
      button.dataset.district = n;
      button.style.setProperty('--dx-color', colors[n - 1]);
      button.addEventListener('click', () => choose(n));
      choices.append(button);
    }
    boundaries.clearLayers();
    labels.clearLayers();
    boundaries.addData({type: 'FeatureCollection', features: records});
    for (const {properties} of records) {
      const n = properties.district;
      const point = properties.label_pt;
      if (!point) continue;
      L.marker([point[1], point[0]], {icon: L.divIcon({className: 'dx-map-label',
        html: String(Number(n)), iconSize: [26, 26], iconAnchor: [13, 13]}),
        interactive: false, keyboard: false, zIndexOffset: 100}).addTo(labels);
    }
    choose(district);
    if (fit) resetView();
    placeNames();
  }
  function placeNames() {
    cities.clearLayers();
    find('#dx-place-source').hidden = code !== '17';
    if (code !== '17') return;
    const size = map.getSize();
    const occupied = [];
    for (const marker of labels.getLayers()) {
      const p = map.latLngToContainerPoint(marker.getLatLng());
      occupied.push([p.x - 15, p.y - 15, p.x + 15, p.y + 15]);
    }
    for (const [name, lat, lon] of cityPoints) {
      const p = map.latLngToContainerPoint([lat, lon]);
      const w = Math.ceil(name.length * 7.1) + 8;
      // Try labels on both sides of the reference dot; omit labels that would cover another.
      for (const left of [false, true]) {
        const x = left ? p.x - w : p.x, box = [x, p.y - 9, x + w, p.y + 9];
        if (x < 5 || box[2] > size.x - 5 || box[1] < 5 || box[3] > size.y - 24) continue;
        if (occupied.some(b => box[0] < b[2] && box[2] > b[0] && box[1] < b[3] && box[3] > b[1])) continue;
        const label = node('span', name);
        L.marker([lat, lon], {icon: L.divIcon({className: 'dx-place-label' + (left ? ' dx-place-left' : ''),
          html: label, iconSize: [w, 18], iconAnchor: [left ? w : 0, 9]}), keyboard: false, interactive: false}).addTo(cities);
        occupied.push(box);
        break;
      }
    }
  }
  function resetView() {
    // Both versions of the parish share this frame so a redraw never implies a change in scale.
    const bounds = L.latLngBounds([]);
    for (const version of ['2024', '2026']) {
      bounds.extend(L.geoJSON(plans[version].get(code)).getBounds());
    }
    map.fitBounds(bounds, {padding: [24, 24], maxZoom: 12, animate: false});
  }
  function loadLibrary() {
    if (window.L) return Promise.resolve();
    const css = document.createElement('link');
    css.rel = 'stylesheet';
    css.href = 'assets/vendor/leaflet/leaflet.css';
    const script = document.createElement('script');
    script.src = 'assets/vendor/leaflet/leaflet.js';
    const loads = [css, script].map(asset => new Promise((resolve, reject) => {
      asset.onload = resolve;
      asset.onerror = () => reject(new Error('Local map library unavailable'));
      document.head.append(asset);
    }));
    return Promise.all(loads);
  }
  async function loadPlan(version) {
    const result = await fetch('data/processed/parish_districts_' + version + '.geojson');
    if (!result.ok) throw new Error('District geometry unavailable');
    const collection = await result.json();
    const byParish = new Map();
    for (const f of collection.features) {
      const key = f.properties.parish_code;
      if (!byParish.has(key)) byParish.set(key, []);
      byParish.get(key).push(f);
    }
    if ([...rows.keys()].some(c => !byParish.has(c))) throw new Error('District geometry incomplete');
    return byParish;
  }
  async function start() {
    if (loading) return;
    loading = true;
    status.textContent = 'Loading congressional boundaries…';
    try {
      const [, earlier, current] = await Promise.all([loadLibrary(), loadPlan('2024'), loadPlan('2026')]);
      plans = {'2024': earlier, '2026': current};
      find('#dx-controls').hidden = false;
      explorer.hidden = false;
      map = L.map('dx-map', {scrollWheelZoom: false, minZoom: 6, maxZoom: 16,
        attributionControl: false, zoomSnap: .25, zoomDelta: .5});
      L.control.attribution({prefix: '<a href="https://leafletjs.com/">Leaflet</a>'}).addTo(map)
        .addAttribution('Louisiana Legislature');
      boundaries = L.geoJSON([], {style, onEachFeature: (f, layer) => {
        layer.on('click', () => choose(f.properties.district));
      }}).addTo(map);
      labels = L.layerGroup().addTo(map);
      cities = L.layerGroup().addTo(map);
      map.on('moveend', placeNames);
      paintMap(true);
      status.textContent = '';
      if (window.ResizeObserver) new ResizeObserver(() => map.invalidateSize({pan: false})).observe(find('#dx-map'));
    } catch {
      find('#dx-controls').hidden = true;
      explorer.hidden = true;
      status.textContent = 'Map unavailable. The parish comparison table and official map links are available below.';
    }
  }
  parishInput.addEventListener('change', () => {
    code = parishInput.value;
    district = null;
    window.CivicParish?.select(code);
    paintMap(true);
  });
  document.addEventListener('civic:parish', event => {
    const next = event.detail || '17';
    if (rows.has(next) && next !== code) {
      code = next;
      district = null;
      paintMap(true);
    }
  });
  for (const radio of section.querySelectorAll('[name="dx-year"]')) {
    radio.addEventListener('change', () => {
      year = radio.value;
      paintMap(false);
    });
  }
  find('#dx-reset').addEventListener('click', resetView);
  if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver(entries => {
      if (entries.some(e => e.isIntersecting)) { observer.disconnect(); start(); }
    }, {rootMargin: '280px'});
    observer.observe(section);
  } else start();
})();
