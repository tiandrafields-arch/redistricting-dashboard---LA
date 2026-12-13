/* Shared resident context. Historical view/group/measure stay owned by the archive. */
(() => {
  "use strict";
  const id = value => document.getElementById(value);
  const fmt = value => Number(value).toLocaleString("en-US");
  const percent = value => value.toFixed(2) + "%";
  const rate = record => record && record.registered > 0 ? 100 * record.voted / record.registered : null;
  const el = (tag, text, attributes = {}) => {
    const node = document.createElement(tag);
    if (text != null) node.textContent = text;
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
    return node;
  };
  const selectors = () => [...document.querySelectorAll("[data-resident-parish]")];
  const elections = () => [...document.querySelectorAll("[data-resident-election]")];
  const parishOptions = () => [...(id("resident-parish")?.options || [])];
  const validParish = code => code === "state" || parishOptions().some(option => option.value === code);

  function read() {
    const query = new URL(location.href).searchParams;
    const parish = query.get("parish");
    return {
      parish: parish && validParish(parish) ? parish : "state",
      election: query.get("election") === "20261212" ? "20261212" : "20261103"
    };
  }

  function change(key, value) {
    if (key === "parish" ? !validParish(value) : key !== "election" || !["20261103", "20261212"].includes(value)) return;
    const url = new URL(location.href);
    if (!url.searchParams.has("section") && !url.hash) url.searchParams.set("section", document.documentElement.dataset.v2Section || "overview");
    if (key === "parish" && value === "state") url.searchParams.delete("parish");
    else url.searchParams.set(key, value);
    history.replaceState(null, "", url);
    if (key === "parish") {
      const code = value === "state" ? "" : value;
      const shared = window.CivicParish;
      const emitsChange = shared && shared.value !== code;
      shared?.select(code);
      if (emitsChange) return;
    }
    notify();
  }

  function record(code, election) {
    if (election === "20261212") {
      const audit = window.CivicDecemberAudit;
      if (audit?.status !== "audited") return null;
      return code === "state" ? audit.statewide : audit.parishes.find(parish => parish.parish_code === code) || null;
    }
    const baseline = window.CivicBaseline;
    if (!baseline) return null;
    return code === "state" ? baseline.statewide.post_election : baseline.parishes.find(parish => parish.parish_code === code)?.post_election || null;
  }

  const name = code => code === "state" ? "Louisiana statewide" : window.CivicBaseline?.parishes.find(parish => parish.parish_code === code)?.name || parishOptions().find(option => option.value === code)?.textContent || "Selected parish";
  const put = (key, text) => { if (id(key)) id(key).textContent = text; };
  function auditNote(key, text) {
    const disclosure = id(key);
    if (!disclosure) return;
    if (disclosure.tagName !== "DETAILS") { disclosure.textContent = text; return; }
    let body = disclosure.querySelector("p");
    if (!body) { body = el("p"); disclosure.append(body); }
    body.textContent = text;
  }

  function chartRow(label, value) {
    const box = el("div", null, {class: "resident-bar-row"});
    const line = el("div", null, {class: "resident-bar-label"});
    const turnout = rate(value);
    line.append(el("span", label), el("strong", turnout === null ? "Not available" : percent(turnout)));
    box.append(line);
    if (turnout !== null) {
      const bar = el("div", null, {class: "resident-bar", role: "img", "aria-label": label + ": " + percent(turnout) + " voted"});
      const fill = el("span");
      fill.style.width = turnout + "%";
      bar.append(fill);
      box.append(bar);
    }
    return box;
  }

  function render() {
    const selection = read();
    for (const selector of selectors()) selector.value = selection.parish;
    for (const selector of elections()) selector.value = selection.election;
    const parish = record(selection.parish, selection.election);
    const state = record("state", selection.election);
    const turnout = rate(parish), statewide = rate(state);
    const available = turnout !== null;
    const delta = available && statewide !== null ? turnout - statewide : null;
    const isState = selection.parish === "state";
    const isDecember = selection.election === "20261212";
    const audit = window.CivicDecemberAudit;
    const electionLabel = isDecember ? "December 12" : "November 3";
    let takeaway;
    if (!available) {
      takeaway = isDecember && audit?.status !== "audited" && audit?.status !== "error"
        ? "December 12: audited turnout for " + name(selection.parish) + " is pending."
        : electionLabel + ": verified turnout for " + name(selection.parish) + " is not available.";
    } else if (isState) {
      takeaway = electionLabel + ": about " + Math.round(turnout) + " out of every 100 registered voters in Louisiana's report voted.";
    } else {
      takeaway = electionLabel + ": " + name(selection.parish) + " turnout was " + percent(turnout) + (delta === null ? "." : Math.abs(delta) < 0.005 ? ", the same as the statewide rate of " + percent(statewide) + "." : ", " + Math.abs(delta).toFixed(2) + " percentage points " + (delta > 0 ? "above" : "below") + " the statewide rate of " + percent(statewide) + ".");
    }
    put("resident-takeaway", takeaway);
    put("resident-rate", available ? percent(turnout) : "Pending");
    put("resident-voters", available ? fmt(parish.voted) + " of " + fmt(parish.registered) + " registered voters" : "No verified turnout for this selection");
    put("resident-comparison-label", isState ? "Participation gap" : "Statewide comparison");
    put("resident-comparison", isState ? state ? fmt(state.registered - state.voted) : "Pending" : statewide === null ? "Pending" : delta === null ? "Not available" : Math.abs(delta).toFixed(2) + " pp");
    put("resident-comparison-note", isState ? statewide === null ? "Participation gap not yet verified" : percent(100 - statewide) + " of registered voters did not vote" : statewide === null ? "Statewide turnout not verified" : delta === null ? "Local comparison not available" : Math.abs(delta) < 0.005 ? "Same as the state rate" : (delta > 0 ? "Above" : "Below") + " the state rate");

    const prior = record(selection.parish, "20261103");
    const recent = record(selection.parish, "20261212");
    // A reviewed comparable scope is required before calculating an election change.
    const comparable = audit?.status === "audited" && audit.comparable_to_november === true && rate(prior) !== null && rate(recent) !== null;
    const shift = comparable ? rate(recent) - rate(prior) : null;
    put("resident-shift", comparable ? (shift > 0 ? "+" : "") + shift.toFixed(2) + " pp" : audit?.status === "audited" ? "Not comparable" : "Pending");
    put("resident-shift-note", comparable ? "November to December turnout change" : audit?.status === "audited" ? "Comparable election coverage is not verified" : "Waiting for comparable December turnout");

    const source = isDecember ? audit?.status === "audited" ? "Secretary of State participation report dated " + audit.audit_date + "." : "Audited December 12 participation records have not been verified." : "Secretary of State participation report dated November 14, 2026, for the November 3 election.";
    auditNote("resident-turnout-audit", source + " Turnout divides participating voters by registered voters in that report. Candidate vote totals and monthly registration snapshots are separate measures.");
    auditNote("resident-comparison-audit", source + (isState ? " The participation gap is registered voters minus participating voters in the same audited report. The percentage uses that report's registration total." : " The difference is measured in percentage points. Louisiana's rate uses total participating and registered voters across the report's coverage, rather than an average of parish rates."));
    auditNote("resident-shift-audit", "An election change requires verified participation counts and a reviewed comparable electorate. November and December ballot coverage may differ. Contest vote changes alone do not establish a turnout change.");

    const bars = id("resident-bars");
    if (bars) {
      bars.replaceChildren(chartRow(name(selection.parish), parish));
      if (!isState) bars.append(chartRow("Louisiana statewide", state));
    }
    if (id("resident-chart-legend")) id("resident-chart-legend").hidden = !available;
    put("resident-source", "Source: " + source);
    if (id("v2-overview")) id("v2-overview").dataset.hydrated = "true";
  }

  function notify() {
    render();
    document.dispatchEvent(new Event("civic:resident-state"));
  }
  for (const selector of selectors()) selector.addEventListener("change", () => change("parish", selector.value));
  for (const selector of elections()) selector.addEventListener("change", () => change("election", selector.value));
  window.CivicResident = Object.freeze({read, record, name, rate, fmt, percent, el, chartRow, change});
  for (const event of ["civic:baseline", "civic:december-audit", "civic:parish"]) document.addEventListener(event, notify);
  window.addEventListener("popstate", notify);
  document.addEventListener("civic:baseline-error", () => {
    if (window.CivicBaseline) { notify(); return; }
    render();
    put("resident-takeaway", "Participation data could not be loaded. See Sources & Methodology.");
    for (const key of ["resident-rate", "resident-comparison", "resident-shift"]) put(key, "Not available");
    put("resident-voters", "No figures are inferred.");
    put("resident-comparison-note", "Source unavailable.");
    put("resident-shift-note", "Source unavailable.");
  });
  notify();
})();
