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
  const cutoff = Date.parse("2027-01-09T06:00:00Z");
  const api = "https://api.github.com/repos/tiandrafields-arch/redistricting-dashboard---LA/actions";
  const runQuery = new URLSearchParams({branch: "main", status: "success", created: "2026-12-07..2027-01-08", per_page: "1"});
  const storageKey = "civic-results-20261212-v2";
  const v2Panels = [...document.querySelectorAll("[data-v2-runoff]")];
  const publishedWebsite = location.hostname === "tiandrafields-arch.github.io" || (v2Panels.length > 0 && ["localhost","127.0.0.1"].includes(location.hostname) && new URLSearchParams(location.search).get("live") === "1");
  let current;
  let lastRun;
  let nextCheck = 0;
  let checking = false;
  let timer;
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

  function renderV2(snapshot, unavailable) {
    if (!v2Panels.length) return;
    const short = new Intl.DateTimeFormat("en-US",{month:"short",day:"numeric",timeZone:"America/Chicago"});
    const share = new Intl.NumberFormat("en-US",{style:"percent",minimumFractionDigits:2,maximumFractionDigits:2});
    const status = snapshot.official ? "Official" : "Unofficial";
    const started = districts.every(id=>Object.values(snapshot.races[id].votes).some(v=>v>0));
    if (!started) return;
    for (const panel of v2Panels) {
      const badge = element("span", status+" ("+short.format(new Date(snapshot.checked))+" SOS)", "v2-status");
      const wrap = element("div",undefined,"v2-table"),table=element("table");
      table.createCaption().textContent="December 12 reported House candidate votes and shares";
      const header=table.createTHead().insertRow();
      for(const name of ["CD","Candidate","Votes","Share","Precincts","Absentee units"]){const th=element("th",name);th.scope="col";header.append(th);}
      const body=table.createTBody(),margins=[];
      for (const id of districts) {
        const race=snapshot.races[id],total=Object.values(race.votes).reduce((a,b)=>a+b,0);
        for(const [number,name] of ballots[id]) {
          const row=body.insertRow(),th=element("th",id);th.scope="row";row.append(th);
          for(const v of [name,numbers.format(race.votes[number]),total?share.format(race.votes[number]/total):"Not available",race.precincts.join("/"),race.absentee.join("/")])row.insertCell().textContent=v;
        }
        const v=Object.values(race.votes);margins.push("CD "+id+": "+numbers.format(Math.abs(v[0]-v[1]))+" vote margin"+(total?" ("+(100*Math.abs(v[0]-v[1])/total).toFixed(2)+" percentage points)":""));
      }
      wrap.append(table);
      const stamp=element("p","State source checked "+dates.format(new Date(snapshot.checked))+". "+(snapshot.updated?"Results timestamp "+dates.format(new Date(snapshot.updated))+".":"State results update timestamp unavailable."),"runoff-stamp");
      const link=element("a","Verified GitHub workflow record");link.href=api.replace("api.github.com/repos/","github.com/")+"/runs/"+(snapshot.run_id||lastRun||"");
      const note=element("p",snapshot.official?"Official result status is distinct from audited voter participation.":"Reporting completeness does not establish certification or audited turnout.");
      const content=[badge,wrap,element("p",margins.join(" · ")),stamp,note];
      if(snapshot.run_id||lastRun)content.push(link);
      if(unavailable||isStale(snapshot))content.push(element("p","Showing the last verified snapshot; live source may be unavailable or older.","runoff-stale"));
      panel.replaceChildren(...content);
    }
  }

  function render(current, unavailable = false) {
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
      if (unavailable || isStale(current)) {
        content.push(element("p", "Showing the last verified snapshot. Check the official portal for newer returns.", "runoff-stale"));
      }
      body.replaceChildren(...content);
    }
    renderV2(current, unavailable);
  }

  function accept(snapshot) {
    if (!valid(snapshot)) throw Error("Unverified results snapshot");
    const started = s => districts.every(id => Object.values(s.races[id].votes).some(v=>v>0));
    if (!current || (!current.official && snapshot.official) || (current.official===snapshot.official && snapshot.checked >= current.checked && (!started(current)||started(snapshot)))) current = snapshot;
    render(current);
  }

  function fromJobs(jobs) {
    const pattern = /^Civic Lens \| 20261212 \| ([56]) \| ([\dTZ:-]+) \| (na|[\dTZ:-]+) \| (official|unofficial) \| (\d+)\/(\d+) \| (\d+)\/(\d+) \| (\d+)=(\d+) \| (\d+)=(\d+)$/;
    const races = {};
    let snapshot;
    for (const job of jobs) {
      const match = pattern.exec(job.name);
      if (!match || job.conclusion !== "success") continue;
      const [, id, checked, updated, state, reported, expected, absentee, units, first, v1, second, v2] = match;
      const timestamp = updated === "na" ? null : updated;
      const official = state === "official";
      if (races[id] || (snapshot && (checked !== snapshot.checked || official !== snapshot.official || timestamp !== snapshot.updated)))
        throw Error("Conflicting district snapshots");
      if (!snapshot) snapshot = {election: "2026-12-12", checked, updated: timestamp, official, races};
      races[id] = {precincts: [+reported, +expected], absentee: [+absentee, +units], votes: {[first]: +v1, [second]: +v2}};
    }
    if (!valid(snapshot)) throw Error("Incomplete district results");
    return snapshot;
  }

  async function json(url) {
    const response = await fetch(url, {credentials: "omit", cache: "no-cache", signal: AbortSignal.timeout(12000)});
    if (!response.ok) throw Error("Results source unavailable");
    return response.json();
  }

  function fallback() {
    if (current) render(current, true);
    else for (const panel of panels.values()) {
      if (!panel.querySelector(".runoff-stale")) panel.append(element("p", "Showing the published snapshot. The official portal may have newer returns.", "runoff-stale"));
    }
  }

  async function checkPublishedReturns() {
    const now = Date.now();
    if (!publishedWebsite || checking || document.hidden || now < pollsClose || now < nextCheck) return;
    const interval = now < pollsClose + 9 * 3600000 ? 15 * 60000 : 6 * 3600000;
    nextCheck = now < cutoff ? now + interval : Infinity;
    checking = true;
    try {
      const index = await json(api + "/workflows/runoff-results.yml/runs?" + runQuery);
      const run = index.workflow_runs?.[0];
      if (run?.conclusion !== "success" || run?.head_branch !== "main" || !Number.isSafeInteger(run?.id) ||
          !["push", "schedule", "workflow_dispatch"].includes(run.event)) throw Error("No completed state check");
      if (run.id !== lastRun) {
        const jobs = await json(api + "/runs/" + run.id + "/jobs?per_page=10");
        const snapshot = fromJobs(jobs.jobs);
        snapshot.run_id = run.id;
        accept(snapshot);
        lastRun = run.id;
        try { localStorage.setItem(storageKey, JSON.stringify({id: run.id, snapshot})); } catch { /* Optional offline cache. */ }
      } else if (current) render(current);
    } catch {
      fallback();
    } finally {
      checking = false;
    }
  }

  async function checkWhileOpen() {
    clearTimeout(timer);
    await checkPublishedReturns();
    const now = Date.now();
    if (publishedWebsite && now < cutoff && !document.hidden) {
      // Only visible guides check; nothing continues after the January 8 closeout.
      const when = Math.min(cutoff, Math.max(pollsClose, nextCheck, now + 1000));
      clearTimeout(timer);
      timer = setTimeout(checkWhileOpen, Math.min(when - now, 2147483647));
    }
  }

  async function initialize() {
    if (publishedWebsite) {
      try {
        const cached = JSON.parse(localStorage.getItem(storageKey));
        if (cached && valid(cached.snapshot) && Number.isSafeInteger(cached.id)) {
          accept(cached.snapshot);
          lastRun = cached.id;
        }
      } catch { /* The verified published file is always available without storage. */ }
    }
    try { accept(await json("data/processed/runoff_results_20261212.json")); } catch { fallback(); }
    if(v2Panels.length) { try { accept(await json("data/processed/v2_runoff_reference_20261212.json")); } catch { /* Do not invent counts. */ } }
    if (publishedWebsite) {
      if (Date.now() < cutoff) document.addEventListener("visibilitychange", checkWhileOpen);
      // Later visits do one lookup against the fixed historical window. The dated
      // local closeout remains authoritative when newer than the workflow's last run.
      await checkWhileOpen();
    }
  }

  initialize();
})();
