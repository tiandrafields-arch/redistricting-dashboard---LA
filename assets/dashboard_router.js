/* Civic Lens Version 2. Preserve original query parameters and archived views. */
(() => {
  "use strict";
  const sections = ["overview","congressional","planner","library"];
  const byId = id => document.getElementById(id);
  const archive = byId("v2-legacy");
  if (!archive) return;
  const nav = [...document.querySelectorAll("[data-v2-route]")];
  const views = [...document.querySelectorAll("[data-v2-view]")];
  const historicalKeys = ["view","group","measure"];
  const num = new Intl.NumberFormat("en-US");
  const fmt = v => num.format(v);
  const rate = (v,r) => r>0 ? 100*v/r : null;
  const percent = v => v==null ? "Not available" : v.toFixed(2)+"%";
  const validCount = v => Number.isSafeInteger(v)&&v>=0;
  const el = (tag, value, props={}) => { const x=document.createElement(tag);if(value!=null)x.textContent=value;for(const [k,v] of Object.entries(props))x.setAttribute(k,String(v));return x; };
  let active = "overview";
  function legacyTarget(url) {
    let id;
    try {id=decodeURIComponent(url.hash.slice(1));} catch {return null;}
    if (id==="parish-comparison"||id==="parish-map") id=(id==="parish-comparison"||historicalKeys.some(k=>url.searchParams.has(k)))?"november-parish-map":"december-parish-map";
    if (id&&byId(id)&&archive.contains(byId(id))) return byId(id);
    if (!url.searchParams.has("section")&&!url.hash) {
      if (historicalKeys.some(k=>url.searchParams.has(k))) return byId("november-parish-map");
      if (url.searchParams.has("parish")) return byId("december-parish-profile");
    }
    return null;
  }
  function sectionFor(url,target) {
    const requested=url.searchParams.get("section");
    if(sections.includes(requested))return requested;
    if(target?.closest("#district-boundaries"))return "congressional";
    if(target?.closest("#voting-plan"))return "planner";
    if(target?.closest("#methodology"))return "library";
    return "overview";
  }
  function makeVisible(target,scroll) {
    if(!target)return;
    for(let p=target;p;p=p.parentElement)if(p.tagName==="DETAILS")p.open=true;
    archive.open=true;
    if(scroll)requestAnimationFrame(()=>requestAnimationFrame(()=>target.scrollIntoView({block:"start",behavior:"instant"})));
  }
  function render({scroll=false,focus=false}={}) {
    const url=new URL(location.href),target=legacyTarget(url);
    active=sectionFor(url,target);
    for(const v of views)v.hidden=v.dataset.v2View!==active;
    for(const a of nav){const link=new URL(url);link.searchParams.set("section",a.dataset.v2Route);link.hash="";a.href=link.pathname+link.search;if(a.dataset.v2Route===active)a.setAttribute("aria-current","page");else a.removeAttribute("aria-current");}
    archive.open=Boolean(target);
    if(target)makeVisible(target,scroll);
    else if(focus){const heading=byId("v2-"+active+"-title");heading?.focus({preventScroll:true});heading?.scrollIntoView({block:"start"});}
    document.documentElement.dataset.v2Section=active;
    window.dispatchEvent(new Event("resize"));
  }
  for(const a of nav)a.addEventListener("click",e=>{if(e.button!==0||e.metaKey||e.ctrlKey||e.altKey||e.shiftKey)return;e.preventDefault();const url=new URL(location.href);url.searchParams.set("section",a.dataset.v2Route);url.hash="";history.pushState(null,"",url);render({focus:true});});
  document.addEventListener("click",e=>{const a=e.target.closest("a[href^='#']");if(!a||e.defaultPrevented||e.button!==0||e.metaKey||e.ctrlKey||e.altKey||e.shiftKey)return;let url=new URL(location.href);url.hash=a.getAttribute("href");const target=legacyTarget(url);if(target){makeVisible(target,false);if(url.hash===location.hash)makeVisible(target,true);}});
  window.addEventListener("popstate",()=>render({scroll:true}));window.addEventListener("hashchange",()=>render({scroll:true}));
  render({scroll:true});
  if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",()=>render({scroll:true}),{once:true});
  window.addEventListener("load",()=>{const target=legacyTarget(new URL(location.href));if(target)makeVisible(target,true);},{once:true});
  function validate(d){
    if(d.election_date!=="2026-11-03"||!d.availability?.audited_participation_available||d.parishes?.length!==64||new Set(d.parishes.map(p=>p.parish_code)).size!==64)throw Error("Unexpected audited baseline");
    for(const p of [d.statewide,...d.parishes]){const a=p.post_election;if(!a||!validCount(a.registered)||!validCount(a.voted)||a.voted>a.registered)throw Error("Invalid turnout totals");}
    for(const k of ["registered","voted"])if(d.parishes.reduce((s,p)=>s+p.post_election[k],0)!==d.statewide.post_election[k])throw Error("Parish controls disagree");
    return d;
  }
  function table(headers,rows,caption){const wrap=el("div",null,{class:"v2-table"}),t=el("table"),c=el("caption",caption),head=el("thead"),tr=el("tr"),body=el("tbody");for(const h of headers)tr.append(el("th",h,{scope:"col"}));head.append(tr);for(const row of rows){const r=el("tr");row.forEach((v,i)=>r.append(el(i?"td":"th",v,i?{}:{scope:"row"})));body.append(r);}t.append(c,head,body);wrap.append(t);return wrap;}
  function field(parent,label,node){const l=el("label",label);l.append(node);parent.append(l);return node;}
  function options(select,choices){select.replaceChildren(...choices.map(([v,l])=>el("option",l,{value:v})));}
  function equity(d){
    const host=byId("v2-equity");if(!host)return;
    host.replaceChildren();const controls=el("div",null,{class:"v2-controls"}),geo=field(controls,"Research geography",el("select",null,{id:"v2-equity-geo"})),dim=field(controls,"Demographic dimension",el("select",null,{id:"v2-equity-dimension"})),out=el("div");
    options(geo,[["state","Louisiana statewide"],...d.parishes.map(p=>[p.parish_code,p.name])]);options(dim,[["race","Race (audited turnout)"],["party","Registered party (audited turnout)"],["sex","Recorded sex (early and absentee only)"]]);host.append(controls,out);
    const labels={white:"White",black:"Black",other:"Other race",democratic:"Democratic",republican:"Republican",other_parties:"Other and no party (combined)",male:"Male",female:"Female",unallocated:"Unknown or unallocated"};
    function draw(){const p=geo.value==="state"?d.statewide:d.parishes.find(p=>p.parish_code===geo.value);if(!p)return;if(dim.value==="sex"){const e=p.early;out.replaceChildren(el("p","Separate November early and absentee report only. Full election participation by recorded sex is unavailable."),table(["Category","Reported early and absentee ballots","Share of those ballots"],Object.entries(e.sex).map(([k,v])=>[labels[k]||k,fmt(v),percent(rate(v,e.total))]),"Descriptive aggregate counts"));}else{const records=p.post_election[dim.value];out.replaceChildren(table(["Category","Registered","Participated","Turnout"],Object.entries(records).map(([k,v])=>[labels[k]||k,fmt(v.registered),fmt(v.voted),percent(rate(v.voted,v.registered))]),"Audited November 3 participation by category"));}}
    const chosen=new URL(location.href).searchParams.get("parish");if(d.parishes.some(p=>p.parish_code===chosen))geo.value=chosen;geo.addEventListener("change",draw);dim.addEventListener("change",draw);draw();
  }
  function download(rows,filename){const q=s=>'"'+String(s).replace(/"/g,'""')+'"';const csv=rows.map(r=>r.map(q).join(",")).join("\r\n")+"\r\n";const url=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"}));const a=el("a",null,{href:url,download:filename});document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}
  function planner(d,geometry){
    const host=byId("v2-planner-controls");if(!host)return;host.replaceChildren();
    const filters=el("div",null,{class:"v2-controls v2-no-print"}),cycle=field(filters,"Election cycle",el("select",null,{id:"v2-cycle"})),search=field(filters,"Search parish",el("input",null,{type:"search",id:"v2-parish-search",placeholder:"Parish name"})),sort=field(filters,"Sort geography by",el("select",null,{id:"v2-sort"}));
    const boundary=field(filters,"Boundary education reference",el("select",null,{id:"v2-boundary-filter"}));
    options(boundary,[["all","All parishes"],["changed","Any whole geometry changes"],["25","25 or more changed geometries"],["50","50 or more changed geometries"],["unchanged","No whole geometry changes"]]);boundary.disabled=!geometry;
    options(cycle,[["2027","2027"],["2028","2028"]]);options(sort,[["gap","Largest participation gap"],["turnout","Lowest turnout rate"],["name","Parish name"]]);
    const context=el("p",null,{id:"v2-cycle-context"}),out=el("div",null,{id:"v2-priority-table"}),actions=el("div",null,{class:"v2-controls v2-no-print"}),csv=el("button","Export parish summary (CSV)",{type:"button",class:"button",id:"v2-export"}),print=el("button","Print view",{type:"button",class:"button secondary"});actions.append(csv,print);
    const card=el("article",null,{class:"v2-card"}),goalHeader=el("h3","Participation and public education goals"),form=el("div",null,{class:"v2-controls"}),geo=field(form,"Planning geography",el("select",null,{id:"v2-goal-parish"})),goal=field(form,"Participation goal (%)",el("input",null,{type:"number",min:0,max:100,step:1,value:60,id:"v2-goal"})),activity=field(form,"Public education activity goal",el("input",null,{type:"number",min:0,step:1,value:0,id:"v2-activity-goal"})),complete=field(form,"Activities completed",el("input",null,{type:"number",min:0,step:1,value:0,id:"v2-activity-done"})),readout=el("p",null,{id:"v2-goal-readout",role:"status",class:"v2-plan-readout"}),saveNote=el("p","Goals are stored on this browser only, if storage is available. No shared accounts or voter records.",{class:"fine"});
    options(geo,[["state","Louisiana statewide"],...d.parishes.map(p=>[p.parish_code,p.name])]);card.append(goalHeader,form,readout,saveNote);host.append(filters,context,card,actions,out);
    const q=new URL(location.href).searchParams;if(["2027","2028"].includes(q.get("cycle")))cycle.value=q.get("cycle");if(d.parishes.some(p=>p.parish_code===q.get("parish")))geo.value=q.get("parish");
    const rows=d.parishes.map(p=>({code:p.parish_code,name:p.name,r:p.post_election.registered,v:p.post_election.voted,gap:p.post_election.registered-p.post_election.voted,rate:rate(p.post_election.voted,p.post_election.registered),geometry:geometry?.parishes?.[p.parish_code]??null}));
    let current=[];
    const headers=["Rank","Parish","Registered","Participated","Participation gap","Turnout","Boundary geometry review"];
    function draw(){const cmp=sort.value==="turnout"?(a,b)=>(a.rate??Infinity)-(b.rate??Infinity)||a.name.localeCompare(b.name):sort.value==="name"?(a,b)=>a.name.localeCompare(b.name):(a,b)=>b.gap-a.gap||a.name.localeCompare(b.name);current=rows.slice().sort(cmp).map((p,i)=>({...p,rank:i+1})) .filter(p=>p.name.toLowerCase().includes(search.value.trim().toLowerCase())&&(boundary.value==="all"||(p.geometry&&(boundary.value==="changed"?p.geometry.changed>0:boundary.value==="unchanged"?p.geometry.changed===0:p.geometry.changed>=Number(boundary.value)))));out.replaceChildren(table(headers,current.map(p=>[p.rank,p.name,fmt(p.r),fmt(p.v),fmt(p.gap),percent(p.rate),p.geometry?(p.geometry.changed?fmt(p.geometry.changed)+" whole changes":"No whole changes")+(p.geometry.unresolved?" · "+p.geometry.unresolved+" unresolved":""):"Not verified"]),current.length+" of 64 parishes · November 14 audit, November 3 election"));context.textContent=cycle.value==="2027"?"2027: governor, statewide, legislative and applicable local elections. Confirm dates in the official calendar.":"2028: presidential, U.S. House and other applicable elections. Confirm dates in the official calendar.";}
    function storageKey(){return "civic-v2-aggregate:"+cycle.value+":"+geo.value;}
    function calculate(save=true){const p=geo.value==="state"?d.statewide:d.parishes.find(x=>x.parish_code===geo.value),a=p.post_election,g=goal.valueAsNumber,ag=activity.valueAsNumber,ac=complete.valueAsNumber;if(!Number.isFinite(g)||g<0||g>100||!validCount(ag)||!validCount(ac)){readout.textContent="Enter a goal from 0 to 100 and nonnegative whole activity counts.";return;}const t=Math.ceil(a.registered*g/100);readout.textContent="Baseline turnout "+percent(rate(a.voted,a.registered))+" · Goal participants "+fmt(t)+" · Additional participants needed "+fmt(Math.max(0,t-a.voted))+" · Public education activities "+fmt(ac)+" of "+fmt(ag)+". Historical baseline, not a forecast.";if(save)try{localStorage.setItem(storageKey(),JSON.stringify({goal:g,activity:ag,done:ac}));}catch{saveNote.textContent="Browser storage is unavailable. Goals are retained only during this visit.";}}
    function loadGoal(){goal.value=60;activity.value=0;complete.value=0;try{const x=JSON.parse(localStorage.getItem(storageKey())||"null");if(x&&Number.isFinite(x.goal)&&x.goal>=0&&x.goal<=100&&validCount(x.activity)&&validCount(x.done)){goal.value=x.goal;activity.value=x.activity;complete.value=x.done;}}catch{}calculate(false);}
    function setCycleURL(){const url=new URL(location.href);url.searchParams.set("cycle",cycle.value);history.replaceState(null,"",url);}
    search.addEventListener("input",draw);sort.addEventListener("change",draw);boundary.addEventListener("change",draw);cycle.addEventListener("change",()=>{setCycleURL();draw();loadGoal();});geo.addEventListener("change",()=>{if(window.CivicParish)window.CivicParish.select(geo.value==="state"?"":geo.value);else{const url=new URL(location.href);if(geo.value==="state")url.searchParams.delete("parish");else url.searchParams.set("parish",geo.value);history.replaceState(null,"",url);}loadGoal();});for(const x of [goal,activity,complete])x.addEventListener("input",()=>calculate());
    document.addEventListener("civic:parish",e=>{const code=e.detail||"state";if([...geo.options].some(o=>o.value===code)&&geo.value!==code){geo.value=code;loadGoal();}});
    window.addEventListener("popstate",()=>{const p=new URL(location.href).searchParams;cycle.value=["2027","2028"].includes(p.get("cycle"))?p.get("cycle"):"2027";geo.value=d.parishes.some(x=>x.parish_code===p.get("parish"))?p.get("parish"):"state";draw();loadGoal();});
    csv.addEventListener("click",()=>download([["rank","parish_code","parish","registered","participated","participation_gap","turnout_pct","baseline_election","audit_date","planning_cycle","sort","whole_geometry_changes","geometry_vintage","geometry_status"],...current.map(p=>[p.rank,p.code,p.name,p.r,p.v,p.gap,p.rate==null?"":p.rate.toFixed(2),"2026-11-03","2026-11-14",cycle.value,sort.value,p.geometry?.changed??"",p.geometry?"2026-01-27":"",p.geometry?"geometry screen, not certified assignment":"unavailable"])],"civic_lens_parish_participation_"+cycle.value+".csv"));print.addEventListener("click",()=>window.print());draw();loadGoal();
  }
  fetch("data/processed/parish_participation_2026-11-03_revised.json",{cache:"no-store"}).then(r=>{if(!r.ok)throw Error("Baseline unavailable");return r.json();}).then(validate).then(async d=>{let geometry=null;try{const r=await fetch("data/processed/v2_boundary_education.json",{cache:"no-store"});if(!r.ok)throw Error("Geometry unavailable");const g=await r.json();if(g.schema!==1||g.status!=="geometry_screen_not_certified_assignment"||Object.keys(g.parishes).length!==64||Object.values(g.parishes).reduce((s,p)=>s+p.changed,0)!==1064)throw Error("Invalid geometry controls");geometry=g;}catch{}equity(d);planner(d,geometry);document.documentElement.dataset.v2Data="ready";}).catch(()=>{for(const id of ["v2-equity","v2-planner-controls"]){const p=byId(id);if(p)p.textContent="Audited November data unavailable. Open the data library to download the source; no missing counts are inferred.";}document.documentElement.dataset.v2Data="error";});
})();