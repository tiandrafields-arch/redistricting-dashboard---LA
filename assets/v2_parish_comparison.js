/* Shared boundary neighbors and additional comparison choices. */
(() => {
  "use strict";
  const C = window.CivicResident, host = document.getElementById("parish-compare-content");
  if (!C || !host) return;
  let neighbors = null, failed = false;
  const extras = new Set();
  const extra = document.getElementById("comparison-extra");

  function validateNeighbors(data) {
    if (data?.schema !== 1 || !data.neighbors || Object.keys(data.neighbors).length !== 64 || data.pair_count !== 161 || Object.values(data.neighbors).some(values => !Array.isArray(values)) || Object.values(data.neighbors).reduce((sum, values) => sum + values.length, 0) !== 322 || Object.entries(data.neighbors).some(([code, values]) => !values.length || values.includes(code) || new Set(values).size !== values.length || values.some(neighbor => !data.neighbors[neighbor]?.includes(code)))) throw Error("Invalid neighbor reference");
    return data;
  }
  try {
    if (window.CivicInitial?.neighbors) {
      neighbors = validateNeighbors(window.CivicInitial.neighbors);
      host.dataset.neighborsReady = "true";
    }
  } catch {
    failed = true;
  }

  function render() {
    const e = C.el;
    if (!window.CivicBaseline) {
      host.replaceChildren(e("p", "Participation data is unavailable. Open Sources & Methodology for the published records."));
      return;
    }
    const selection = C.read(), parish = selection.parish;
    const codes = parish === "state" ? ["state"] : [parish, "state", ...(neighbors?.neighbors[parish] || [])];
    for (const code of extras) if (!codes.includes(code)) codes.push(code);
    host.replaceChildren();
    if (parish === "state") host.append(e("p", "Choose a parish in the control bar to compare its neighbors, or add a comparison below."));
    else if (!neighbors) host.append(e("p", failed ? "Neighbor reference is unavailable; you can still add parishes manually." : "Use the published neighbor reference or add parishes manually."));
    const chart = e("div", null, {class: "resident-chart"});
    chart.append(e("h3", "Turnout comparison"));
    for (const code of codes) chart.append(C.chartRow(C.name(code), C.record(code, selection.election)));
    host.append(chart);
    const wrap = e("div", null, {class: "v2-table", role: "region", tabindex: "0", "aria-label": "Parish turnout comparison"});
    const table = e("table"), head = table.createTHead().insertRow(), body = table.createTBody();
    table.createCaption().textContent = "Registered and participating voters in the selected election";
    for (const column of ["Place", "Registered", "Voted", "Did not vote", "Turnout"]) head.append(e("th", column, {scope: "col"}));
    for (const code of codes) {
      const record = C.record(code, selection.election), turnout = C.rate(record), row = body.insertRow();
      row.append(e("th", C.name(code), {scope: "row"}));
      const values = record ? [C.fmt(record.registered), C.fmt(record.voted), C.fmt(record.registered - record.voted), turnout === null ? "Not available" : C.percent(turnout)] : ["Not available", "Not available", "Not available", "Not available"];
      for (const value of values) row.insertCell().textContent = value;
    }
    wrap.append(table);
    host.append(wrap);
    if (extras.size) host.append(e("p", "Added comparisons: " + [...extras].map(C.name).join(", "), {class: "fine"}));
    host.dataset.hydrated = "true";
  }

  function addComparison() {
    const value = extra.value.trim();
    const match = window.CivicBaseline?.parishes.find(parish => parish.parish_code === value || parish.name.toLocaleLowerCase("en-US") === value.toLocaleLowerCase("en-US"));
    extra.setCustomValidity(match ? "" : "Choose a full parish name from the suggestions or enter its two digit parish code.");
    if (!match) { extra.reportValidity(); return; }
    extras.add(match.parish_code);
    extra.value = "";
    render();
  }
  document.getElementById("comparison-add").addEventListener("click", addComparison);
  extra.addEventListener("input", () => extra.setCustomValidity(""));
  extra.addEventListener("keydown", event => { if (event.key === "Enter") { event.preventDefault(); addComparison(); } });
  document.getElementById("comparison-reset").addEventListener("click", () => {
    extras.clear();
    extra.value = "";
    extra.setCustomValidity("");
    render();
  });
  for (const event of ["civic:resident-state", "civic:baseline", "civic:december-audit"]) document.addEventListener(event, render);
  document.addEventListener("civic:baseline-error", render);
  render();
  fetch("data/processed/v2_parish_neighbors.json")
    .then(response => { if (!response.ok) throw Error("Unavailable"); return response.json(); })
    .then(validateNeighbors)
    .then(data => {
      neighbors = data;
      failed = false;
      host.dataset.neighborsReady = "true";
      render();
    })
    .catch(() => {
      failed = !neighbors;
      host.dataset.neighborsReady = neighbors ? "true" : "error";
      render();
    });
})();
