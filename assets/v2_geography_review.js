/* Verified spatial screening only. Do not label geometry overlap as a certified assignment. */
(() => {
  "use strict";
  const target=document.getElementById("v2-vtd-review");
  if(!target)return;
  const el=(tag,text)=>{const node=document.createElement(tag);if(text!=null)node.textContent=text;return node;};
  const link=(path,text)=>{const a=el("a",text);a.href=path;a.download="";return a;};
  const fmt=n=>Number(n).toLocaleString("en-US");
  fetch("data/processed/v2_vtd_validation.json",{cache:"no-store"}).then(r=>{if(!r.ok)throw Error("pending");return r.json();}).then(d=>{
    if(d.schema!==1||!d.counts||!Array.isArray(d.parish_summary))throw Error("unexpected schema");
    const c=d.counts;
    if(!["workbook_rows","matched","agree","uncertain","whole_area_changes"].every(k=>Number.isSafeInteger(c[k])&&c[k]>=0))throw Error("invalid counts");
    const content=[el("p",d.method),el("p","Historical Numbers workbook: "+fmt(c.workbook_rows)+" rows; "+fmt(c.matched)+" matched geometry; "+fmt(c.agree)+" unambiguous assignment agreements; "+fmt(c.uncertain)+" split or unresolved; "+fmt(c.disagree??0)+" discordant; "+fmt(c.whole_area_changes)+" screened whole VTD changes."),link("data/processed/v2_vtd_validation.csv","Download all historical VTD validation records (CSV)")];
    if(d.current_precinct_status==="verified_geometry_screen"){
      const m=d.current_precinct_review;
      if(!Number.isSafeInteger(m.precinct_rows)||!Number.isSafeInteger(m.whole_geometry_changes)||!m.by_parish)throw Error("invalid current review");
      content.push(el("h4","January 27, 2026 precinct geometry review"));
      content.push(el("p",fmt(m.precinct_rows)+" precinct geometries reviewed; "+fmt(m.whole_geometry_changes)+" whole geometry changes across "+Object.keys(m.by_parish).length+" parishes. "+m.caution));
      const list=el("p");list.append(link("data/processed/v2_current_precinct_review.csv","Download every precinct geometry record (CSV)"),document.createTextNode(" · "),link("data/processed/v2_current_precinct_changes.csv","Download changed precinct geometries only (CSV)"));
      content.push(list);
      const src=el("a","Legislature January 27, 2026 source shapefile");src.href=m.source;const source=el("p");source.append(src);content.push(source);
    }else content.push(el("p","Current election precinct verification remains unavailable."));
    target.replaceChildren(...content);
    target.dataset.reviewReady="true";
  }).catch(()=>{target.textContent="Numeric VTD validation has not been loaded. Exact election precinct reassignment remains unverified; the parish overlay above is available.";target.dataset.reviewReady="error";});
})();