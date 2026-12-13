/* Shared resident context. Historical view/group/measure stay owned by the archive. */
(()=>{
"use strict";
const id=x=>document.getElementById(x),fmt=x=>Number(x).toLocaleString("en-US"),percent=x=>x.toFixed(2)+"%",rate=r=>r&&r.registered>0?100*r.voted/r.registered:null;
const el=(t,s,attrs={})=>{const n=document.createElement(t);if(s!=null)n.textContent=s;for(const [k,v] of Object.entries(attrs))n.setAttribute(k,v);return n;};
const selectors=()=>[...document.querySelectorAll("[data-resident-parish]")],elections=()=>[...document.querySelectorAll("[data-resident-election]")];
const read=()=>{const q=new URL(location.href).searchParams,c=q.get("parish"),e=q.get("election");return {parish:window.CivicBaseline?.parishes.some(p=>p.parish_code===c)?c:"state",election:e==="20261212"?"20261212":"20261103"};};
function change(key,v){const url=new URL(location.href);if(!url.searchParams.has("section")&&!url.hash)url.searchParams.set("section",document.documentElement.dataset.v2Section||"overview");if(key==="parish"){if(v==="state")url.searchParams.delete("parish");else url.searchParams.set("parish",v);history.replaceState(null,"",url);window.CivicParish?.select(v==="state"?"":v);}else{url.searchParams.set(key,v);history.replaceState(null,"",url);}notify();}
function record(code,election){const d=window.CivicBaseline;if(!d)return null;if(election==="20261212"){const a=window.CivicDecemberAudit;if(a?.status!=="audited")return null;return code==="state"?a.statewide:a.parishes.find(p=>p.parish_code===code)||null;}return code==="state"?d.statewide.post_election:d.parishes.find(p=>p.parish_code===code)?.post_election||null;}
const name=code=>code==="state"?"Louisiana statewide":window.CivicBaseline?.parishes.find(p=>p.parish_code===code)?.name||"Selected parish";
function chartRow(label,record){const box=el("div",null,{class:"resident-bar-row"}),line=el("div",null,{class:"resident-bar-label"}),v=rate(record);line.append(el("span",label),el("strong",v===null?"Not available":percent(v)));box.append(line);if(v!==null){const bar=el("div",null,{class:"resident-bar",role:"img","aria-label":label+": "+percent(v)+" voted"});const fill=el("span");fill.style.width=v+"%";bar.append(fill);box.append(bar);}return box;}
function render(){if(!window.CivicBaseline)return;const s=read(),p=record(s.parish,s.election),state=record("state",s.election),v=rate(p),sv=rate(state);for(const x of selectors())x.value=s.parish;for(const x of elections())x.value=s.election;
const available=v!==null,delta=available&&sv!==null?v-sv:null;
const put=(k,t)=>{if(id(k))id(k).textContent=t;};
put("resident-takeaway",!available?(s.election==="20261212"?"Official turnout figures for this selection are not available yet.":"Turnout is not available for this selection."):s.parish==="state"? "About "+Math.round(v)+" out of every 100 registered voters in Louisiana's report voted.":name(s.parish)+" turnout was "+percent(v)+(delta===null?".":Math.abs(delta)<0.005?", the same as the statewide rate of "+percent(sv)+".":", "+Math.abs(delta).toFixed(2)+" percentage points "+(delta>0?"above":"below")+" the statewide rate of "+percent(sv)+"."));
put("resident-rate",available?percent(v):"Pending");put("resident-voters",available?fmt(p.voted)+" of "+fmt(p.registered)+" registered voters":"No verified turnout for this selection");put("resident-comparison",sv===null?"Pending":s.parish==="state"?percent(sv):delta===null?"Not available":Math.abs(delta).toFixed(2)+" pp");put("resident-comparison-note",sv===null?"Statewide turnout not verified":s.parish==="state"?"Louisiana's turnout rate":delta===null?"Local comparison not available":Math.abs(delta)<0.005?"Same as the state rate":(delta>0?"Above":"Below")+" the state rate");
const a=window.CivicDecemberAudit;
const old=record(s.parish,"20261103"),recent=record(s.parish,"20261212");
// Require an explicitly reviewed comparable scope. Current December schema supplies no such assertion.
const comparable=a?.status==="audited"&&a.comparable_to_november===true&&rate(old)!==null&&rate(recent)!==null;
put("resident-shift",comparable?((rate(recent)-rate(old))>0?"+":"")+(rate(recent)-rate(old)).toFixed(2)+" pp":a?.status==="audited"?"Not comparable":"Pending");
put("resident-shift-note",comparable?"November to December turnout change":a?.status==="audited"?"Election coverage differs or is not verified as comparable":"Waiting for comparable December turnout");
const bars=id("resident-bars");if(bars){bars.replaceChildren(chartRow(name(s.parish),p));if(s.parish!=="state")bars.append(chartRow("Louisiana statewide",state));}
if(id("resident-chart-legend"))id("resident-chart-legend").hidden=!available;
put("resident-source",s.election==="20261103"?"Source: Secretary of State, November 14, 2026 participation report.":a?.status==="audited"?"Source: Secretary of State participation report, "+a.audit_date+". Election coverage may differ from November.":"December 12: official participation records have not been verified.");
}
function notify(){render();document.dispatchEvent(new Event("civic:resident-state"));}
for(const x of selectors())x.addEventListener("change",()=>change("parish",x.value));
for(const x of elections())x.addEventListener("change",()=>change("election",x.value));
window.CivicResident=Object.freeze({read,record,name,rate,fmt,percent,el,chartRow,change});
for(const ev of ["civic:baseline","civic:december-audit","civic:parish"])document.addEventListener(ev,notify);
window.addEventListener("popstate",notify);
document.addEventListener("civic:baseline-error",()=>{id("resident-takeaway").textContent="Participation data could not be loaded. See Sources & Methodology.";for(const x of ["resident-rate","resident-comparison","resident-shift"])id(x).textContent="Not available";id("resident-voters").textContent="No figures are inferred.";id("resident-comparison-note").textContent="Source unavailable.";id("resident-shift-note").textContent="Source unavailable.";id("resident-bars").replaceChildren(el("p","No verified chart available."));id("resident-chart-legend").hidden=true;});
if(window.CivicBaseline)notify();
})();
