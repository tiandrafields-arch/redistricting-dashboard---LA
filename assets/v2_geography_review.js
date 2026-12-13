/* Show optional validated geometry review; absence is a data status, not zero. */
(() => {
 const target=document.getElementById("v2-vtd-review");
 if(!target)return;
 fetch("data/processed/v2_vtd_validation.json",{cache:"no-store"}).then(r=>{if(!r.ok)throw Error("pending");return r.json();}).then(d=>{
 if(d.schema!==1||!d.counts||!Array.isArray(d.parish_summary))throw Error("unexpected schema");
 const p=document.createElement("p");p.textContent=d.method;
 const q=document.createElement("p");q.textContent="Workbook rows: "+d.counts.workbook_rows+"; matched historical VTD geometry: "+d.counts.matched+"; unambiguous 2026 assignment matches: "+d.counts.agree+"; split or unresolved: "+d.counts.uncertain+"; discordant: "+d.counts.disagree+".";
 const a=document.createElement("a");a.href="data/processed/v2_vtd_validation.csv";a.download="";a.textContent="Download VTD validation records (CSV)";
 const s=document.createElement("p");s.textContent="Current election precinct verification: "+d.current_precinct_status;
 const content=[p,q,a,s];
 if(d.current_precinct_status==="verified_geometry_screen"){const l=document.createElement("a");l.href="data/processed/v2_current_precinct_review.csv";l.download="";l.textContent="Download current precinct geometry review";content.push(l);}
 target.replaceChildren(...content);
 }).catch(()=>{target.textContent="Numeric VTD validation has not been loaded. Exact election precinct reassignment remains unverified; the parish overlay above is available.";});
})();