'use strict';
});
async function fetchRecs(){try{const r=await fetch('/api/recommendations',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({data:S.rawData.map(d=>({ts:d.ts instanceof Date?d.ts.toISOString():d.ts,value:d.value})),anomalies:S.anomalies.map(a=>({...a,ts:a.ts instanceof Date?a.ts.toISOString():a.ts})),stats:S.stats||{},profile:S.profile})});if(r.ok){const j=await r.json();renderRecs(j.recommendations)}}catch(e){console.error(e)}}
async function fetchCost(){try{const ai=S.anomalies.map(a=>a.index).filter(i=>i!=null);const r=await fetch('/api/cost',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({data:S.rawData.map(d=>({ts:d.ts instanceof Date?d.ts.toISOString():d.ts,value:d.value})),rate:S.costRate,anomalyIndices:ai})});if(r.ok){const j=await r.json();updateCost(j)}}catch(e){console.error(e)}}
async function fetchPatterns(){try{const r=await fetch('/api/patterns',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({data:S.rawData.map(d=>({ts:d.ts instanceof Date?d.ts.toISOString():d.ts,value:d.value}))})});if(r.ok){const j=await r.json();renderHourly(j.hourly);renderHeatmap(j.heatmap,j.dayNames)}}catch(e){console.error(e)}}

function apply(j){S.rawData=j.data.map(d=>({...d,ts:new Date(d.ts)}));S.anomalies=j.anomalies.map(d=>({...d,ts:new Date(d.ts)}));S.stats=j.stats;S.healthScore=j.healthScore||50;updateKPIs();renderMain();renderDist();updateTable();updateStats();renderHealth();renderSev()}

  }catch(e){console.error(e);toast(e.message||'Upload failed','error')}finally{$('upload-progress').style.display='none';$('progress-bar').style.width='0%'}}
    const j=await r.json();S.profile='uploaded';apply(j);$('upload-section').style.display='none';$('dashboard').style.display='';toast(`File analyzed — ${j.data.length} readings`,'success');fetchPatterns();fetchCost();fetchRecs()
    if(!r.ok){let msg='Upload failed';try{const e=await r.json();msg=e.detail||msg}catch{msg=await r.text()}throw new Error(msg)}
  try{const r=await fetch('/api/upload',{method:'POST',body:fd});
  const fd=new FormData();fd.append('file',file);fd.append('method',S.method);fd.append('sensitivity',String(S.sensitivity));fd.append('window',String(S.windowHours));
  $('upload-progress').style.display='block';$('progress-bar').style.width='40%';$('progress-label').textContent='Uploading…';
  if(!file||!file.name){toast('No file selected','error');return}
async function handleFile(file){

  try{const r=await fetch('/api/detect',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({data:S.rawData.map(d=>({ts:d.ts instanceof Date?d.ts.toISOString():d.ts,value:d.value,isInjected:d.isInjected||false})),method:S.method,sensitivity:S.sensitivity,window:S.windowHours,profile:S.profile})});if(!r.ok)throw new Error('fail');const j=await r.json();apply(j);fetchPatterns();fetchCost();fetchRecs()}catch(e){console.error(e);toast('Detection error','error')}}
  if(!S.rawData.length)return;
async function runDetection(){

  try{const r=await fetch(`/api/generate?profile=${S.profile}&windowHours=${S.windowHours}`);if(!r.ok)throw new Error('Server error');const j=await r.json();$('progress-bar').style.width='60%';$('progress-label').textContent='Running ML…';S.rawData=j.data.map(d=>({ts:new Date(d.ts),value:d.value,isInjected:d.isInjected||false}));await runDetection();$('upload-section').style.display='none';$('dashboard').style.display='';$('data-info-text').textContent=`${S.profile} — ${S.rawData.length} readings`;toast(`Loaded ${S.profile} (${S.rawData.length} pts)`,'success')}catch(e){console.error(e);toast('Load failed','error')}finally{$('upload-progress').style.display='none';$('progress-bar').style.width='0%'}}
  if(profile)S.profile=profile;$('upload-progress').style.display='block';$('progress-bar').style.width='30%';$('progress-label').textContent=`Loading ${S.profile}…`;
async function loadData(profile){

function anim(el,tgt,isF){if(!el)return;const s=parseFloat(el.dataset.v||0);el.dataset.v=tgt;const t0=performance.now();const f=now=>{const p=Math.min((now-t0)/700,1),e=1-Math.pow(1-p,3),c=s+(tgt-s)*e;el.textContent=isF?fmt(c):Math.round(c).toLocaleString('en-IN');if(p<1)requestAnimationFrame(f)};requestAnimationFrame(f)}
function toast(m,t='info'){const e=document.createElement('div');e.className=`toast toast--${t}`;e.innerHTML=`${TI[t]||TI.info}<span>${m}</span>`;$('toast-container').appendChild(e);setTimeout(()=>{e.classList.add('toast-fade-out');setTimeout(()=>e.remove(),400)},3500)}
const TI={success:'<svg class="toast-icon" viewBox="0 0 20 20" fill="currentColor"><path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clip-rule="evenodd"/></svg>',error:'<svg class="toast-icon" viewBox="0 0 20 20" fill="currentColor"><path fill-rule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clip-rule="evenodd"/></svg>',info:'<svg class="toast-icon" viewBox="0 0 20 20" fill="currentColor"><path fill-rule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a1 1 0 000 2v3a1 1 0 001 1h1a1 1 0 100-2v-3a1 1 0 00-1-1H9z" clip-rule="evenodd"/></svg>'};
const C={normal:'rgba(56,189,248,.85)',anomaly:'rgba(244,63,94,1)',line:'rgba(56,189,248,.6)',fill:'rgba(56,189,248,.05)',thresh:'rgba(245,158,11,.7)',grid:'rgba(99,132,255,.07)',tick:'#4a5a7a'};
let mainChart=null,distChart=null,hourlyChart=null,sevChart=null;
let S={rawData:[],anomalies:[],stats:null,method:'rolling_zscore',sensitivity:.05,windowHours:168,profile:'residential',costRate:8,isLive:false,liveTimer:null,liveCount:0,healthScore:50};
const $=id=>document.getElementById(id),fmt=(n,d=1)=>n.toLocaleString('en-IN',{minimumFractionDigits:d,maximumFractionDigits:d}),fmtDate=d=>{if(!(d instanceof Date)||isNaN(d))return'—';return d.toLocaleString('en-IN',{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'})};
'use strict';
});
