/* Map-scale neighbors, with manual additional comparisons. */
(()=>{
"use strict";const C=window.CivicResident,host=document.getElementById("parish-compare-content");if(!C||!host)return;
let neighbors=null,failed=false,extras=new Set();
const extra=document.getElementById("comparison-extra");
function render(){if(!window.CivicBaseline)return;const s=C.read(),p=s.parish,ids=p==="state"?["state"]:[p,"state",...(neighbors?.neighbors[p]||[])];for(const x of extras)if(!ids.includes(x))ids.push(x);
const e=C.el;host.replaceChildren();if(p==="state")host.append(e("p","Choose a parish to compare neighboring communities, or add any parish below."));
else if(failed)host.append(e("p","Neighbor reference is unavailable; you can still add parishes manually."));
else if(!neighbors)host.append(e("p","Loading shared boundary reference."));
const chart=e("div",null,{class:"resident-chart"});chart.append(e("h3","Turnout comparison"));for(const code of ids)chart.append(C.chartRow(C.name(code),C.record(code,s.election)));host.append(chart);
const wrap=e("div",null,{class:"v2-table",role:"region",tabindex:"0","aria-label":"Parish turnout comparison"}),t=e("table"),h=t.createTHead().insertRow(),body=t.createTBody();t.createCaption().textContent="Registered and participating voters in the selected election";
for(const col of ["Place","Registered","Voted","Did not vote","Turnout"])h.append(e("th",col,{scope:"col"}));
for(const code of ids){const r=C.record(code,s.election),v=C.rate(r),row=body.insertRow();row.append(e("th",C.name(code),{scope:"row"}));for(const val of r?[C.fmt(r.registered),C.fmt(r.voted),C.fmt(r.registered-r.voted),v===null?"Not available":C.percent(v)]:["Not available","Not available","Not available","Not available"])row.insertCell().textContent=val;}wrap.append(t);host.append(wrap);
if(extras.size)host.append(e("p","Added comparisons: "+[...extras].map(C.name).join(", "),{class:"fine"}));
}
document.getElementById("comparison-add").addEventListener("click",()=>{if(extra.value)extras.add(extra.value);render()});document.getElementById("comparison-reset").addEventListener("click",()=>{extras.clear();render()});
document.addEventListener("civic:resident-state",render);document.addEventListener("civic:baseline-error",()=>{host.textContent="Participation data could not be loaded.";});
fetch("data/processed/v2_parish_neighbors.json").then(r=>{if(!r.ok)throw Error("Unavailable");return r.json()}).then(d=>{if(d.schema!==1||Object.keys(d.neighbors).length!==64||d.pair_count!==161||Object.values(d.neighbors).reduce((s,a)=>s+a.length,0)!==322||Object.entries(d.neighbors).some(([p,ns])=>!ns.length||ns.includes(p)||new Set(ns).size!==ns.length||ns.some(n=>!d.neighbors[n]?.includes(p))))throw Error("Invalid neighbor reference");neighbors=d;render();host.dataset.neighborsReady="true";}).catch(()=>{failed=true;render();host.dataset.neighborsReady="error";});if(window.CivicBaseline)render();
})();
