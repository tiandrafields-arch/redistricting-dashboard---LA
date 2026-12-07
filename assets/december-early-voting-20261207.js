/* Public aggregate SOS report, never a voter file. No tracking. */
'use strict';
(() => {
  const root=document.getElementById('december-early-voting');
  if(!root)return;
  const $=id=>document.getElementById(id);
  const fmt=n=>Number(n).toLocaleString('en-US');
  const pct=(n,d)=>d?(100*n/d).toFixed(1)+'%':'Not available';
  const source='data/processed/early_voting_2026-12-06.json';
  const columns=['total','white','black','otherRace','male','female','dem','rep','noParty','otherParty','inPerson','absentee'];
  const allNames=['Acadia','Allen','Ascension','Assumption','Avoyelles','Beauregard','Bienville','Bossier','Caddo','Calcasieu','Caldwell','Cameron','Catahoula','Claiborne','Concordia','De Soto','East Baton Rouge','East Carroll','East Feliciana','Evangeline','Franklin','Grant','Iberia','Iberville','Jackson','Jefferson','Jefferson Davis','Lafayette','Lafourche','LaSalle','Lincoln','Livingston','Madison','Morehouse','Natchitoches','Orleans','Ouachita','Plaquemines','Pointe Coupee','Rapides','Red River','Richland','Sabine','St. Bernard','St. Charles','St. Helena','St. James','St. John the Baptist','St. Landry','St. Martin','St. Mary','St. Tammany','Tangipahoa','Tensas','Terrebonne','Union','Vermilion','Vernon','Washington','Webster','West Baton Rouge','West Carroll','West Feliciana','Winn'];
  const node=(tag,parent,text,cls)=>{const x=document.createElement(tag);if(text!=null)x.textContent=text;if(cls)x.className=cls;parent.append(x);return x};
  const check=d=>{
    if(d.election_date!=='2026-12-12'||d.report_through!=='2026-12-06'||d.parishes.length!==60||d.statewide.total!==179353)throw Error('Source metadata mismatch');
    if(new Set(d.parishes.map(p=>p.code)).size!==60)throw Error('Duplicate parish codes');
    const missing=new Set(d.coverage.not_listed);
    if(missing.size!==4||d.parishes.some(p=>missing.has(p.code)))throw Error('Source coverage mismatch');
    for(const p of d.parishes){
      if(columns.some(k=>!Number.isSafeInteger(p[k])||p[k]<0))throw Error('Invalid parish numbers');
      if(p.white+p.black+p.otherRace!==p.total||p.dem+p.rep+p.noParty+p.otherParty!==p.total||p.inPerson+p.absentee!==p.total)throw Error('Parish controls mismatch');
      if(p.male+p.female>p.total)throw Error('Sex columns exceed ballots');
    }
    for(const k of columns)if(d.parishes.reduce((sum,p)=>sum+p[k],0)!==d.statewide[k])throw Error('Statewide controls mismatch');
    return d;
  };
  const facts=(parent,r)=>{
    const grid=node('div',parent,null,'dec-detail-grid');
    const items=[['All early and absentee ballots',fmt(r.total)],['Early voting in person',fmt(r.inPerson)+' ('+pct(r.inPerson,r.total)+')'],['Absentee ballots',fmt(r.absentee)+' ('+pct(r.absentee,r.total)+')'],['Black voters in SOS race field',fmt(r.black)+' ('+pct(r.black,r.total)+')'],['White voters in SOS race field',fmt(r.white)+' ('+pct(r.white,r.total)+')'],['Other race categories',fmt(r.otherRace)+' ('+pct(r.otherRace,r.total)+')'],['Democratic registration',fmt(r.dem)+' ('+pct(r.dem,r.total)+')'],['Republican registration',fmt(r.rep)+' ('+pct(r.rep,r.total)+')'],['No party registration',fmt(r.noParty)+' ('+pct(r.noParty,r.total)+')'],['Other party registration',fmt(r.otherParty)],['Recorded male',fmt(r.male)],['Recorded female',fmt(r.female)],['Not allocated to the listed sex columns',fmt(r.total-r.male-r.female)]];
    for(const [name,value] of items){const cell=node('div',grid);node('strong',cell,value);node('span',cell,name)}
  };
  const csv=(d)=>{
    const cols=['parish_code','parish','total','in_person','absentee','white','black','other_race','male','female','unallocated_sex','democratic','republican','no_party','other_party','report_through','status','source'];
    const q=v=>'"'+String(v).replace(/"/g,'""')+'"';
    const rows=[cols.join(',')];
    for(const p of d.parishes){const r=[p.code,p.name,p.total,p.inPerson,p.absentee,p.white,p.black,p.otherRace,p.male,p.female,p.total-p.male-p.female,p.dem,p.rep,p.noParty,p.otherParty,d.report_through,d.status,d.source_url];rows.push(r.map(q).join(','))}
    const blob=new Blob(['\ufeff'+rows.join('\r\n')],{type:'text/csv;charset=utf-8'});
    const url=URL.createObjectURL(blob),a=node('a',document.body);a.href=url;a.download='Louisiana_December_2026_early_voting_20261206.csv';a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),10000);
  };
  fetch(source+'?v=20261207',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error('Source unavailable');return r.json()}).then(check).then(d=>{
    const select=$('dec-parish');
    const option=(code,label)=>{const o=document.createElement('option');o.value=code;o.textContent=label;select.append(o)};
    option('state','Louisiana statewide');
    for(let i=0;i<64;i++){const code=String(i+1).padStart(2,'0');option(code,allNames[i]+(d.coverage.not_listed.includes(code)?' (not reported)':''))}
    const draw=()=>{
      const r=select.value==='state'?d.statewide:d.parishes.find(p=>p.code===select.value);
      const panel=$('dec-parish-detail');panel.replaceChildren();
      const title=select.options[select.selectedIndex].textContent;
      node('h3',panel,title);
      if(!r){node('p',panel,'The Secretary of State report does not list this parish for the December 12 election. This is not a zero turnout finding. Check your ballot in GeauxVote.','dec-unavailable');return}
      facts(panel,r);
      node('p',panel,'Percentages are shares of early and absentee ballots, not turnout rates among eligible or registered voters. Party registration and race do not establish candidate support.','dec-source');
    };
    select.disabled=false;select.addEventListener('change',draw);draw();
    const b=$('dec-export');b.disabled=false;b.addEventListener('click',()=>csv(d));
    $('dec-widget-status').textContent='Verified against all 60 reported parishes. Four parishes were not listed. Last reporting date: December 6, 2026.';
    root.dataset.ready='true';
  }).catch(()=>{
    $('dec-widget-status').textContent='The parish report could not be verified or loaded. Statewide figures above are a dated SOS source snapshot. Use the official source link for the current report.';
    root.dataset.ready='error';
  });
})();