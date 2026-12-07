/* Shared December parish profiles use the same selection as the voter guide. */
(() => {
  'use strict';
  const reportPath = 'data/processed/early_voting_2026-12-12.json';
  const geometryPath = 'data/louisiana_parishes_2026.geojson';
  const guideURL = 'https://www.sos.la.gov/media/x2jfrc1e/louisiana-election-quick-facts.pdf';
  const cache = new Map();
  const format = new Intl.NumberFormat('en-US');
  const dateFormat = new Intl.DateTimeFormat('en-US', {month: 'long', day: 'numeric', year: 'numeric', timeZone: 'UTC'});
  const colors = {
    ink: '#101b22', paper: '#ffffff', muted: '#455762', rule: '#c8d1d5',
    teal: '#006974', map: '#d4ebec', hatch: '#637680'
  };
  let revision = 0;

  function load(url) {
    if (!cache.has(url)) {
      const promise = fetch(url).then(response => {
        if (!response.ok) throw new Error('Unable to retrieve parish data');
        return response.json();
      }).catch(error => {
        cache.delete(url);
        throw error;
      });
      cache.set(url, promise);
    }
    return cache.get(url);
  }

  function node(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
  }

  function action(text, run) {
    const btn = node('button', 'dp-action', text);
    btn.type = 'button';
    btn.addEventListener('click', run);
    return btn;
  }

  function displayDate(iso) {
    return dateFormat.format(new Date(iso.slice(0, 10) + 'T12:00:00Z'));
  }

  function profileLink(code) {
    const url = new URL(location.pathname, location.origin);
    url.searchParams.set('parish', code);
    url.hash = 'dec-parish-' + code;
    return url.href;
  }

  // Fit the official polygon and its islands to a common frame; correct width for latitude.
  function outline(geometry) {
    if (!geometry || !['Polygon', 'MultiPolygon'].includes(geometry.type)) return '';
    const rings = geometry.type === 'Polygon' ? geometry.coordinates : geometry.coordinates.flat();
    const points = rings.flat();
    if (!points.length) return '';
    let west = Infinity, east = -Infinity, south = Infinity, north = -Infinity;
    for (const [lon, lat] of points) {
      west = Math.min(west, lon);
      east = Math.max(east, lon);
      south = Math.min(south, lat);
      north = Math.max(north, lat);
    }
    const longitudeScale = Math.cos((north + south) * Math.PI / 360);
    const width = (east - west) * longitudeScale;
    const height = north - south;
    if (!(width > 0 && height > 0)) return '';
    const scale = Math.min(226 / width, 166 / height);
    const left = (240 - width * scale) / 2, top = (180 - height * scale) / 2;
    return rings.map(ring => ring.map(([lon, lat], index) => {
      const x = left + (lon - west) * longitudeScale * scale;
      const y = top + (north - lat) * scale;
      return (index ? 'L' : 'M') + x.toFixed(2) + ' ' + y.toFixed(2);
    }).join('') + 'Z').join('');
  }

  function mapElement(path) {
    const ns = 'http://www.w3.org/2000/svg';
    const svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 240 180');
    svg.setAttribute('class', 'dp-map');
    svg.setAttribute('aria-hidden', 'true');
    const shape = document.createElementNS(ns, 'path');
    shape.setAttribute('d', path);
    shape.setAttribute('fill-rule', 'evenodd');
    svg.append(shape);
    return svg;
  }

  function makeSheet(model) {
    const {row, hasElection, path, through, reportDate, electionDate, source} = model;
    const sheet = node('article', 'dp-sheet');
    const brand = node('div', 'dp-brand');
    brand.append(node('strong', '', 'Civic Lens Data'), node('span', '', 'A product of Provisional Consulting LLC'));
    const heading = node('div', 'dp-heading');
    heading.append(node('p', 'dp-date', electionDate + ' election'), node('h3', '', row.parish));
    const display = node('div', 'dp-display');
    const figure = node('div', 'dp-figure');
    if (hasElection) {
      figure.append(node('p', '', 'Early and absentee ballots'), node('strong', 'dp-number', format.format(row.total)),
        node('p', 'dp-through', 'Through ' + through));
    } else {
      figure.append(node('strong', 'dp-no-election', 'No December election'), node('p', '', 'The state lists no contests in this parish for ' + electionDate + '.'));
    }
    display.append(figure);
    if (path) display.append(mapElement(path));
    sheet.append(brand, heading, display);
    if (hasElection) {
      const chart = node('div', 'dp-chart');
      chart.setAttribute('aria-hidden', 'true');
      const early = node('span', 'dp-chart-in-person');
      early.style.width = (row.total ? 100 * row.in_person / row.total : 0) + '%';
      chart.append(early);
      const methods = node('dl', 'dp-methods');
      for (const [label, value] of [['In person', row.in_person], ['Absentee', row.absentee]]) {
        const pair = node('div');
        pair.append(node('dt', '', label), node('dd', '', format.format(value)));
        methods.append(pair);
      }
      sheet.append(chart, methods);
      const demographicHeading = node('h4', 'dp-demographic-heading', 'Who voted early in this parish?');
      sheet.append(demographicHeading, model.demographics.cloneNode(true),
        node('p', 'dp-observation', 'Each share uses all early and absentee ballots in this parish. Party is voter registration. The state reports male and female. Unclassified is the difference between their sum and the parish total.'));
    }
    const foot = node('footer', 'dp-source');
    const credit = node('a', '', 'Louisiana Secretary of State');
    credit.href = source;
    const sourceLine = node('p');
    sourceLine.append('Source: ', credit, hasElection ? ' · Report printed ' + reportDate : ' · December election guide');
    foot.append(sourceLine, node('p', '', (path ? 'Boundary from U.S. Census Bureau · ' : '') + 'Analysis by Tia Fields'));
    sheet.append(foot);
    return sheet;
  }

  function printSheet(sheet) {
    document.getElementById('dec-profile-printout')?.remove();
    const copy = sheet.cloneNode(true);
    copy.id = 'dec-profile-printout';
    copy.removeAttribute('aria-live');
    document.body.append(copy);
    document.body.classList.add('dp-printing');
    window.print();
  }
  window.addEventListener('afterprint', () => {
    document.body.classList.remove('dp-printing');
    document.getElementById('dec-profile-printout')?.remove();
  });

  async function copyLink(code, input, status) {
    input.value = profileLink(code);
    try {
      await navigator.clipboard.writeText(input.value);
      input.hidden = true;
      status.textContent = 'Parish link copied.';
    } catch {
      input.hidden = false;
      input.focus();
      input.select();
      status.textContent = 'Copy the selected parish link.';
    }
  }

  // The exported graphic is self contained and uses only this selected parish's data.
  async function downloadImage(model) {
    const {row, hasElection, path, through, reportDate, electionDate} = model;
    if (document.fonts) await Promise.allSettled([
      document.fonts.load('400 67px "Noto Serif Display"'),
      document.fonts.load('650 40px "Space Grotesk"'),
      document.fonts.load('400 26px Inter')
    ]);
    const canvas = document.createElement('canvas');
    canvas.width = 1200;
    canvas.height = 840;
    const c = canvas.getContext('2d');
    if (!c) throw new Error('Image export unavailable');
    const rect = (x, y, width, height, fill) => { c.fillStyle = fill; c.fillRect(x, y, width, height); };
    const type = (text, x, y, size, weight, color, face = 'Inter, Arial, sans-serif', maxWidth = 1092) => {
      c.font = weight + ' ' + size + 'px ' + face;
      while (c.measureText(text).width > maxWidth && size > 18) c.font = weight + ' ' + (--size) + 'px ' + face;
      c.fillStyle = color;
      c.fillText(text, x, y);
    };
    rect(0, 0, 1200, 840, colors.paper);
    rect(0, 0, 1200, 7, colors.ink);
    type('Civic Lens Data', 54, 65, 38, 650, colors.ink, '"Space Grotesk", Arial, sans-serif');
    c.textAlign = 'right';
    type('A product of Provisional Consulting LLC', 1146, 64, 22, 400, colors.muted);
    c.textAlign = 'left';
    rect(54, 90, 1092, 2, colors.rule);
    type(electionDate + ' election', 54, 132, 24, 550, colors.teal);
    type(row.parish, 54, 197, 60, 400, colors.ink, '"Noto Serif Display", Georgia, serif', 850);
    if (path) {
      c.save();
      c.translate(900, 155);
      const shape = new Path2D(path);
      c.fillStyle = colors.map;
      c.strokeStyle = colors.teal;
      c.lineWidth = 1.8;
      c.fill(shape, 'evenodd');
      c.stroke(shape);
      c.restore();
    }
    if (hasElection) {
      type('Early and absentee ballots through ' + through, 54, 244, 26, 400, colors.muted);
      type(format.format(row.total), 54, 323, 85, 650, colors.ink);
      const split = Math.round(1092 * (row.total ? row.in_person / row.total : 0));
      rect(54, 348, split, 17, colors.teal);
      c.save();
      c.beginPath(); c.rect(54 + split, 348, 1092 - split, 17); c.clip();
      rect(54 + split, 348, 1092 - split, 17, colors.rule);
      c.beginPath();
      for (let x = 54 + split - 17; x < 1146; x += 12) { c.moveTo(x, 365); c.lineTo(x + 17, 348); }
      c.strokeStyle = colors.hatch; c.lineWidth = 3; c.stroke();
      c.restore();
      type(format.format(row.in_person) + ' in person', 54, 399, 25, 550, colors.ink);
      c.textAlign = 'right';
      type(format.format(row.absentee) + ' absentee', 1146, 399, 25, 550, colors.ink);
      c.textAlign = 'left';

      // Read the published parish table so labels, counts and rounding match the page.
      const columns = model.demographics.querySelectorAll('table');
      columns.forEach((table, index) => {
        const left = 54 + index * 373;
        type(table.caption.textContent, left, 455, 29, 600, colors.ink, 'Inter, Arial, sans-serif', 346);
        rect(left, 469, 346, 2, colors.rule);
        const positions = [left, left + 250, left + 346];
        for (const [i, label] of ['Category', 'Ballots', 'Share'].entries()) {
          c.textAlign = i === 0 ? 'left' : 'right';
          type(label, positions[i], 498, 19, 550, colors.muted);
        }
        Array.from(table.tBodies[0].rows).forEach((tr, rowIndex) => {
          const y = 535 + rowIndex * 35;
          Array.from(tr.cells).forEach((cell, column) => {
            c.textAlign = column === 0 ? 'left' : 'right';
            type(cell.textContent.trim(), positions[column], y, 22, column === 0 ? 400 : 550,
              colors.ink, 'Inter, Arial, sans-serif', column === 0 ? 168 : 88);
          });
        });
        c.textAlign = 'left';
      });
      type('Shares use all early and absentee ballots in this parish. Party is voter registration.', 54, 693, 22, 400, colors.muted);
      type('Unclassified is the difference between the parish total and the two reported sex counts.', 54, 725, 22, 400, colors.muted);
    } else {
      type('No December election', 54, 420, 60, 550, colors.ink, 'Inter, Arial, sans-serif', 715);
      type('The state lists no contests in this parish', 54, 473, 29, 400, colors.muted);
      type('for ' + electionDate + '.', 54, 514, 29, 400, colors.muted);
    }
    rect(54, 748, 1092, 2, colors.rule);
    type('Louisiana Secretary of State · ' + (hasElection ? 'Report printed ' + reportDate : 'December election guide'), 54, 785, 23, 400, colors.ink);
    type((path ? 'Boundary from U.S. Census Bureau · ' : '') + 'Analysis by Tia Fields', 54, 818, 22, 400, colors.muted);
    const blob = await new Promise((resolve, reject) => canvas.toBlob(result => result ? resolve(result) : reject(new Error('No image')), 'image/png'));
    const link = node('a');
    link.download = 'Civic_Lens_Data_' + row.parish.replace(/[^a-z0-9]+/gi, '_') + '_' + model.electionISO + '.png';
    link.href = URL.createObjectURL(blob);
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  }

  async function render(rawCode) {
    const version = ++revision;
    const content = document.getElementById('dec-profile-content');
    if (!content) return;
    const intro = document.getElementById('dec-profile-intro');
    const code = String(rawCode || '').padStart(2, '0');
    const selected = /^\d{2}$/.test(code) && +code >= 1 && +code <= 64;
    if (intro) intro.hidden = selected;
    content.hidden = !selected;
    content.replaceChildren();
    if (!selected) { content.removeAttribute('aria-busy'); return; }
    content.setAttribute('aria-busy', 'true');
    content.append(node('p', 'dp-progress', 'Loading parish profile…'));
    try {
      const [report, geography] = await Promise.all([load(reportPath), load(geometryPath).catch(() => null)]);
      if (version !== revision) return;
      const row = [...report.parishes, ...report.no_election].find(entry => entry.parish_code === code);
      if (!row) throw new Error('No parish entry');
      const feature = geography?.features.find(f => f.properties.GEOID === row.geoid);
      const hasElection = row.status === 'reported';
      const demographics = document.querySelector('#dec-parish-' + code + ' .dec-demographic-tables');
      const model = {
        row, hasElection, demographics, path: outline(feature?.geometry), through: displayDate(report.reporting_period_end),
        reportDate: displayDate(report.report_printed_at), electionDate: displayDate(report.election_date),
        electionISO: report.election_date, source: hasElection ? report.source_url : guideURL
      };
      const sheet = makeSheet(model);
      const controls = node('div', 'dp-actions');
      const linkInput = node('input', 'dp-link-field');
      linkInput.setAttribute('aria-label', 'Link to the selected December parish profile');
      linkInput.type = 'url';
      linkInput.readOnly = true;
      linkInput.hidden = true;
      const status = node('p', 'dp-status');
      status.setAttribute('role', 'status');
      if (typeof navigator.share === 'function') {
        controls.append(action('Share profile', async () => {
          try {
            await navigator.share({title: row.parish + ' | Civic Lens Data', url: profileLink(code)});
          } catch (error) {
            if (error.name !== 'AbortError') await copyLink(code, linkInput, status);
          }
        }));
      }
      controls.append(action('Copy parish link', () => copyLink(code, linkInput, status)),
        action('Print profile', () => printSheet(sheet)),
        action('Download image (PNG)', async () => {
          try { await downloadImage(model); status.textContent = 'Parish image ready.'; }
          catch { status.textContent = 'The image could not be saved. Use Print profile to save a PDF.'; }
        }));
      content.replaceChildren(sheet, controls, linkInput, status);
    } catch {
      if (version !== revision) return;
      content.replaceChildren(node('p', 'dp-progress', 'This profile could not load. The full parish list is available under early voting counts.'),
        action('Try again', () => render(code)));
    } finally {
      if (version === revision) content.removeAttribute('aria-busy');
    }
  }

  window.CivicDecemberProfile = {render};
})();
