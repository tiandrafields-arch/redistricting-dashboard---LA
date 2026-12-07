/* Read validated public results records produced from the Louisiana election portal. */
(() => {
  "use strict";
  const ballots = {
    "5": [["63", "“Gabe” Firment"], ["66", "Patricia “Pat” Moore"]],
    "6": [["60", "Chauna Banks"], ["67", "Blake Miguez"]]
  };
  const districts = Object.keys(ballots);
  const panels = new Map(districts.map(id => [id, document.getElementById("runoff-status-" + id)]));
  if (districts.some(id => !panels.get(id))) return;
  const pollsClose = Date.parse("2026-12-13T02:00:00Z");
  const dates = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/Chicago", year: "numeric", month: "short", day: "numeric",
    hour: "numeric", minute: "2-digit", timeZoneName: "short"
  });
  const numbers = new Intl.NumberFormat("en-US");
  const percent = new Intl.NumberFormat("en-US", {style: "percent", maximumFractionDigits: 1});
  const nonnegative = n => Number.isSafeInteger(n) && n >= 0;
  const validPair = pair => Array.isArray(pair) && pair.length === 2 && pair.every(nonnegative) && pair[0] <= pair[1];
  const isoDate = date => typeof date === "string" && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(date) && Number.isFinite(Date.parse(date));
  function valid(snapshot) {
    if (!snapshot || snapshot.election !== "2026-12-12" || !isoDate(snapshot.checked) ||
        typeof snapshot.official !== "boolean" || (snapshot.updated !== null && !isoDate(snapshot.updated))) return false;
    if (Date.parse(snapshot.checked) > Date.now() + 300000) return false;
    return districts.every(id => {
      const race = snapshot.races?.[id];
      return race && validPair(race.precincts) && race.precincts[1] > 0 &&
        validPair(race.absentee) && race.votes && Object.keys(race.votes).length === ballots[id].length &&
        ballots[id].every(([n]) => nonnegative(race.votes[n])) &&
        (!snapshot.official || (race.precincts[0] === race.precincts[1] && race.absentee[0] === race.absentee[1]));
    });
  }

  function element(tag, content, className) {
    const node = document.createElement(tag);
    if (content !== undefined) node.textContent = content;
    if (className) node.className = className;
    return node;
  }

  function voteTable(id, votes, total) {
    const table = element("table", undefined, "runoff-vote-table");
    const caption = table.createCaption();
    caption.textContent = "District " + id + " candidate votes";
    caption.className = "sr-only";
    const head = table.createTHead().insertRow();
    for (const label of ["Candidate", "Votes", "Share"]) {
      const th = element("th", label);
      th.scope = "col";
      head.append(th);
    }
    const body = table.createTBody();
    for (const [number, name] of ballots[id]) {
      const row = body.insertRow();
      const th = element("th", name);
      th.scope = "row";
      row.append(th);
      row.insertCell().textContent = numbers.format(votes[number]);
      row.insertCell().textContent = total ? percent.format(votes[number] / total) : "Unavailable";
    }
    return table;
  }

  function isStale(snapshot) {
    const now = Date.now();
    if (snapshot.official || now < pollsClose) return false;
    const grace = now < pollsClose + 9 * 3600000 ? 45 * 60000 : 28 * 3600000;
    return now - Date.parse(snapshot.checked) > grace;
  }

  function render(current) {
    for (const id of districts) {
      const parent = panels.get(id);
      let body = parent.querySelector(".runoff-results-reading");
      if (!body) {
        const link = parent.querySelector("a");
        body = element("div", undefined, "runoff-results-reading");
        if (link) parent.replaceChildren(body, link);
        else parent.replaceChildren(body);
      }
      const race = current.races[id];
      const [reported, expected] = race.precincts;
      const [absentee, absenteeExpected] = race.absentee;
      const total = Object.values(race.votes).reduce((sum, n) => sum + n, 0);
      const started = Boolean(total || reported || absentee);
      const state = current.official ? "Official results" : started ? "Unofficial returns" : "Awaiting results";
      const content = [element("h4", state), element("p", numbers.format(reported) + " of " + numbers.format(expected) + " precincts reporting.")];
      if (started) {
        content.push(element("p", numbers.format(absentee) + " of " + numbers.format(absenteeExpected) + " absentee reporting units included."));
        content.push(voteTable(id, race.votes, total));
        if (reported === expected && !current.official) content.push(element("p", "All precincts reported. The state still lists these returns as unofficial."));
      }
      if (current.updated) content.push(element("p", "State results update " + dates.format(new Date(current.updated)) + ".", "runoff-stamp"));
      else if (started) content.push(element("p", "The state feed provides no results update time.", "runoff-stamp"));
      content.push(element("p", "State source checked " + dates.format(new Date(current.checked)) + ".", "runoff-stamp"));
      if (isStale(current)) {
        content.push(element("p", "Showing the last verified snapshot. Check the official portal for newer returns.", "runoff-stale"));
      }
      body.replaceChildren(...content);
    }
  }

  async function loadPublishedSnapshot() {
    try {
      const response = await fetch("data/processed/runoff_results_20261212.json", {credentials: "same-origin"});
      if (!response.ok) throw Error("Snapshot unavailable");
      const snapshot = await response.json();
      if (!valid(snapshot)) throw Error("Snapshot invalid");
      render(snapshot);
    } catch {
      for (const panel of panels.values()) {
        panel.append(element("p", "Showing the published snapshot. The official portal may have newer returns.", "runoff-stale"));
      }
    }
  }

  loadPublishedSnapshot();
})();
