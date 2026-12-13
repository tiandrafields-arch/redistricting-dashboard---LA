/* Descriptive aggregate analysis only. Geography planning remains a separate module. */
(()=>{
"use strict";const C=window.CivicResident,host=document.getElementById("explorer-result"),dim=document.getElementById("v2-equity-dimension"),button=document.getElementById("explorer-export");if(!C||!host)return;
let registration=null,rows=[],meta=null;
const labels={white:"White",black:"Black",other:"Other race",democratic:"Democratic",republican:"Republican",other_parties:"Other and no party (combined)",male:"Male",female:"Female",unallocated:"Unknown or unallocated",age_18_20:"18 to 20",age_21_34:"21 to 34",age_35_44:"35 to 44",age_45_54:"45 to 54",age_55_64:"55 to 64",age_65_plus:"65 and older",age_unknown:"Unknown"};
function readDim(){const x=new URL(location.href).searchParams.get("demographic");dim.value=[...dim.options].some(o=>o.value===x)?x:"all";}
function unavailable(message){rows=[];meta=null;button.disabled=true;host.replaceChildren(C.el("p",message));}
function render(){const d=window.CivicBaseline;if(!d)return;const s=C.read(),p=s.parish==="state"?d.statewide:d.parishes.find(x=>x.parish_code===s.parish),dec=s.election==="20261212",k=dim.value;
const record=C.record(s.parish,s.election);
meta={geography:C.name(s.parish),parish:s.parish,election:dec?"2026-12-12":"2026-11-03",dimension:k,date:dec?window.CivicDecemberAudit?.audit_date||"":"2026-11-14",scope:dec?window.CivicDecemberAudit?.denominator_scope||"":"Audited all election participation, active and inactive registration",source:dec?window.CivicDecemberAudit?.sources?.map(s=>s.url).join(" | ")||"":d.post_election_source.url};
let headers=["Category","Registered","Voted","Participation gap","Turnout"];let values=[];
function full(label,r){return {category:label,registered:r.registered,voted:r.voted,gap:r.registered-r.voted,rate:C.rate(r),count:null,share:null};}
if(k==="all"){if(!record)return unavailable("Official turnout for this election and place is not verified. No turnout is estimated.");values=[full("All registered voters",record)];}
else if(k==="age"){
 if(!registration)return unavailable("Registration age data are loading or unavailable.");
 const group=registration.filter(r=>s.parish==="state"||r.parish_code===s.parish),total=group.reduce((a,r)=>a+r.total,0);
 if(!group.length||!total)return unavailable("No verified age registration records for this selection.");
 headers=["Age","Registered (November 1)","Share of registration"];
 values=Object.keys(labels).filter(x=>x.startsWith("age_")).map(x=>{const count=group.reduce((a,r)=>a+r[x],0);return {category:labels[x],registered:count,voted:null,gap:null,rate:null,count,share:100*count/total};});
 meta.date="2026-11-01";meta.scope="Monthly registration only; not election turnout or voter eligibility";meta.source="data/processed/v2_registration_parish_district_2026.csv";
}else if(dec)return unavailable("Full election demographic data for December 12 have not been verified for this category. Use the separate historical early and absentee sources in the archive.");
else if(k==="sex"){
 const e=p.early;headers=["Recorded sex","Early and absentee ballots","Share of these ballots"];values=Object.entries(e.sex).map(([key,count])=>({category:labels[key]||key,registered:null,voted:null,gap:null,rate:null,count,share:e.total?100*count/e.total:null}));meta.date=d.early_source.date_created;meta.scope="Early and absentee ballots only; Election Day excluded; not full election turnout";meta.source=d.early_source.url;
}else if(k==="race"||k==="party"){values=Object.entries(p.post_election[k]).map(([key,r])=>full(labels[key]||key,r));}
else return unavailable("Select a valid demographic category.");
rows=values;
const e=C.el,wrap=e("div",null,{class:"v2-table",role:"region",tabindex:"0","aria-label":"Filtered participation data"}),t=e("table"),h=t.createTHead().insertRow(),b=t.createTBody();t.createCaption().textContent=meta.geography+" · "+meta.scope;for(const c of headers)h.append(e("th",c,{scope:"col"}));
for(const r of rows){const row=b.insertRow();row.append(e("th",r.category,{scope:"row"}));for(const val of k==="sex"||k==="age"?[C.fmt(r.count),r.share===null?"Not available":C.percent(r.share)]:[C.fmt(r.registered),C.fmt(r.voted),C.fmt(r.gap),r.rate===null?"Not available":C.percent(r.rate)])row.insertCell().textContent=val;}wrap.append(t);host.replaceChildren(e("p","Source date: "+meta.date+" · "+meta.scope,{class:"fine"}),wrap);button.disabled=!rows.length;
const trend=document.getElementById("runoff-trend-status");if(trend)trend.textContent=window.CivicDecemberAudit?.status==="audited"?"December audited participation is available; a comparable primary and runoff coverage definition is required before reporting a turnout drop off.":"Comparable audited December turnout is pending. No participation drop off is estimated.";
}
dim.addEventListener("change",()=>{const u=new URL(location.href);u.searchParams.set("demographic",dim.value);history.replaceState(null,"",u);document.dispatchEvent(new Event("civic:resident-state"));});
document.addEventListener("civic:resident-state",render);window.addEventListener("popstate",()=>{readDim();render()});readDim();
button.addEventListener("click",()=>{if(!meta||!rows.length)return;const quote=s=>'"'+String(s??"").replace(/"/g,'""')+'"';const cols=["geography","parish_code","selected_election","dimension","category","registered","participated","participation_gap","turnout_pct","reported_count","share_pct","source_date","scope","source"];const out=[cols,...rows.map(r=>[meta.geography,meta.parish,meta.election,meta.dimension,r.category,r.registered,r.voted,r.gap,r.rate===null?"":r.rate.toFixed(2),r.count,r.share===null?"":r.share.toFixed(2),meta.date,meta.scope,meta.source])].map(r=>r.map(quote).join(",")).join("\r\n")+"\r\n";const u=URL.createObjectURL(new Blob([out],{type:"text/csv;charset=utf-8"}));const a=C.el("a",null,{href:u,download:"civic_lens_filtered_"+meta.parish+"_"+meta.election+"_"+meta.dimension+".csv"});document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),1000);});
fetch("data/processed/v2_registration_parish_district_2026.csv").then(r=>{if(!r.ok)throw Error("Unavailable");return r.text()}).then(t=>{const lines=t.trim().split(/\r?\n/),cols=lines.shift().split(",");const data=lines.map(line=>Object.fromEntries(line.split(",").map((v,i)=>[cols[i],i<3?v:Number(v)]))).filter(r=>r.date==="2026-11-01");const keys=Object.keys(labels).filter(k=>k.startsWith("age_"));if(data.length!==79||data.reduce((s,r)=>s+r.total,0)!==2984520||data.some(r=>keys.some(k=>!Number.isSafeInteger(r[k])||r[k]<0)||keys.reduce((s,k)=>s+r[k],0)!==r.total))throw Error("Invalid registration rows");registration=data;render();}).catch(()=>{registration=null;if(dim.value==="age")render()});
if(window.CivicBaseline)render();
})();
