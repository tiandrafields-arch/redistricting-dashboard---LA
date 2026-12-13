/* Phase 3: public election calendar, geographic reference, audited participation. */
(()=>{
 "use strict";
 const byId=id=>document.getElementById(id),fmt=x=>Number(x).toLocaleString("en-US"),pct=(v,r)=>r?((100*v/r).toFixed(2)+"%"):"Not applicable";
 const el=(tag,text,attrs={})=>{const n=document.createElement(tag);if(text!=null)n.textContent=text;for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);return n;};
 function table(head,rows,caption){const w=el("div",null,{class:"v2-table",role:"region",tabindex:"0","aria-label":caption}),t=el("table"),h=t.createTHead().insertRow(),b=t.createTBody();t.createCaption().textContent=caption;for(const x of head){const c=el("th",x,{scope:"col"});h.append(c)}for(const row of rows){const r=b.insertRow();row.forEach((x,i)=>r.append(el(i?"td":"th",x,i?{}:{scope:"row"})));}w.append(t);return w;}
 function calendar(){const cycle=new URL(location.href).searchParams.get("cycle")==="2028"?"2028":"2027";for(const n of document.querySelectorAll("[data-calendar-cycle]"))n.hidden=n.dataset.calendarCycle!==cycle;}
 document.addEventListener("change",e=>{if(e.target.id==="v2-cycle")calendar()});window.addEventListener("popstate",calendar);calendar();
 function field(parent,label,child){const l=el("label",label);l.append(child);parent.append(l);return child;}
 function choices(s,rows){s.replaceChildren(...rows.map(([v,l])=>el("option",l,{value:v})));}
 const geoHost=byId("v2-precinct-controls");
 if(geoHost)fetch("data/processed/v2_boundary_education.json",{cache:"no-store"}).then(r=>{if(!r.ok)throw Error("Unavailable");return r.json()}).then(d=>{
  if(d.schema!==1||d.status!=="geometry_screen_not_certified_assignment"||d.precincts.length!==3574||new Set(d.precincts.map(x=>x.id)).size!==3574||d.precincts.filter(x=>x.status==="changed").length!==1064)throw Error("Invalid geography");
  geoHost.replaceChildren();const controls=el("div",null,{class:"v2-controls v2-no-print"}),parish=byId("resident-parish"),parishLabel=el("p",null,{id:"v2-precinct-parish",class:"resident-selection-readout"}),status=field(controls,"Geometry status",el("select",null,{id:"v2-precinct-status"})),query=field(controls,"Precinct ID or name",el("input",null,{type:"search",id:"v2-precinct-query"})),output=el("div",null,{id:"v2-precinct-table"}),pager=el("div",null,{class:"v2-controls v2-no-print"}),prev=el("button","Previous",{type:"button",class:"button secondary",id:"v2-precinct-prev"}),next=el("button","Next",{type:"button",class:"button secondary",id:"v2-precinct-next"}),pageLabel=el("span",null,{role:"status"});
  choices(status,[["changed","Whole geometry changed"],["all","All screened records"],["unchanged","Whole geometry unchanged"],["unresolved","Split or edge unresolved"]]);
  const code=new URL(location.href).searchParams.get("parish");if(d.parishes[code])parish.value=code;
  let page=0,currentParish=parish.value;const size=25;pager.append(prev,pageLabel,next);geoHost.append(parishLabel,controls,output,pager);
  function draw(){parishLabel.textContent="Precinct geography: "+(parish.value==="state"?"Louisiana statewide":d.parishes[parish.value]?.name||"Louisiana statewide");const term=query.value.trim().toLowerCase();const rows=d.precincts.filter(x=>(parish.value==="state"||parish.value===x.parish)&&(status.value==="all"||status.value===x.status)&&(!term||x.id.toLowerCase().includes(term)||x.name.toLowerCase().includes(term)));const max=Math.max(0,Math.ceil(rows.length/size)-1);page=Math.min(page,max);output.replaceChildren(table(["Parish","Precinct","2024 geometry","2026 geometry","Screen status"],rows.slice(page*size,(page+1)*size).map(x=>[d.parishes[x.parish].name,x.name+" ("+x.id+")",x.old||"Unresolved",x.new||"Unresolved",x.status==="changed"?"Whole geometry changed":x.status==="unchanged"?"Whole geometry unchanged":"Split or edge unresolved"]),fmt(rows.length)+" matching precinct geometry records"));prev.disabled=page===0;next.disabled=page===max;pageLabel.textContent="Page "+(page+1)+" of "+(max+1);}
  status.addEventListener("change",()=>{page=0;draw()});
  document.addEventListener("civic:resident-state",()=>{if(parish.value!==currentParish){currentParish=parish.value;page=0;draw()}});query.addEventListener("input",()=>{page=0;draw()});prev.addEventListener("click",()=>{page--;draw()});next.addEventListener("click",()=>{page++;draw()});draw();
 }).catch(()=>{geoHost.textContent="Geometry reference unavailable. Use the published CSV and official voter lookup; no counts are inferred."});
 const slots=[...document.querySelectorAll("[data-v2-december-turnout]")];
 function publishAudit(d){window.CivicDecemberAudit=d;document.dispatchEvent(new Event("civic:december-audit"));}
 function count(x){return Number.isSafeInteger(x)&&x>=0;}
 function valid(r){return r&&count(r.registered)&&count(r.voted)&&r.voted<=r.registered;}
 function acceptAudit(d){
  if(d.schema!==1||d.election!=="2026-12-12")throw Error("Wrong election");
  if(d.status==="pending"){publishAudit(d);return;}
  if(d.status!=="audited"||d.reviewed!==true||!Array.isArray(d.sources)||d.sources.length!==2||!d.sources.every(s=>/^https:\/\/electionstatistics\.sos\.la\.gov\/Data\/Post_Election_Statistics\//.test(s.url)&&/^[a-f0-9]{64}$/.test(s.sha256))||!/^202[67]-\d\d-\d\d$/.test(d.audit_date)||d.audit_date<d.election||typeof d.denominator_scope!=="string"||!d.denominator_scope.trim()||!valid(d.statewide)||!Array.isArray(d.parishes)||d.parishes.length<1||d.parishes.length>64||new Set(d.parishes.map(p=>p.parish_code)).size!==d.parishes.length||!d.parishes.every(p=>/^(0[1-9]|[1-5][0-9]|6[0-4])$/.test(p.parish_code)&&valid(p))||d.parishes.reduce((s,p)=>s+p.registered,0)!==d.statewide.registered||d.parishes.reduce((s,p)=>s+p.voted,0)!==d.statewide.voted)throw Error("Invalid audited release");
  publishAudit(d);
  for(const slot of slots){const a=d.statewide;slot.replaceChildren(el("span","Audited SOS · "+d.audit_date,{class:"v2-status"}),el("p","Registered "+fmt(a.registered)+" · Participated "+fmt(a.voted)+" · Turnout "+pct(a.voted,a.registered)+" · Participation gap "+fmt(a.registered-a.voted)),el("p",d.denominator_scope),table(["Parish","Registered","Participated","Turnout"],d.parishes.map(p=>[p.name||p.parish_code,fmt(p.registered),fmt(p.voted),pct(p.voted,p.registered)]),"Audited December participation · "+d.parishes.length+" source parish records"));const link=el("a","Download reviewed release (JSON)",{href:"data/processed/v2_december_turnout_20261212.json",download:""});slot.append(link);}
 }
 if(slots.length){
  try{acceptAudit(window.CivicInitial?.december)}catch{ /* Fetch and validate the canonical release below. */ }
  fetch("data/processed/v2_december_turnout_20261212.json",{cache:"no-store"}).then(r=>{if(!r.ok)throw Error("Unavailable");return r.json()}).then(acceptAudit).catch(()=>{publishAudit({status:"error"});for(const slot of slots)slot.replaceChildren(el("p","Audited December turnout unavailable or failed validation. No turnout rate is estimated."));});
 }
})();
