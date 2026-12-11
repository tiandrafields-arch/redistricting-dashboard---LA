document.addEventListener("DOMContentLoaded", async () => {
  const status = document.getElementById("absentee-update-status");
  const values = document.getElementById("absentee-update-values");
  if (!status || !values) return;
  try {
    const response = await fetch("data/processed/absentee_updates_20261212.json", {cache:"no-store"});
    if (!response.ok) return;
    const data = await response.json();
    const s = data.snapshots.at(-1);
    if (!s || data.election_date !== "2026-12-12") return;
    const n = new Intl.NumberFormat("en-US");
    const d = new Intl.NumberFormat("en-US", {signDisplay:"always"});
    status.textContent = "Through " + s.reporting_period_end + " | Report printed " + s.report_printed_at + " | Retrieved " + s.retrieved_at + " (Central time). Not certified.";
    for (const [label, value] of [
      ["Cumulative ballots", n.format(s.statewide.total)],
      ["In person", n.format(s.statewide.in_person)],
      ["Absentee", n.format(s.statewide.absentee)],
      ["Net absentee change since December 6", d.format(s.absentee_change_since_dec6)],
      ["In person revisions since December 6", d.format(s.in_person_change_since_dec6)]]) {
      const p = document.createElement("p"); p.textContent = label + ": " + value; values.append(p);
    }
  } catch (_) { /* Preserve the dated baseline on failure. */ }
});
