import { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';

type Event = {id:number; kind:string; stage:string; message:string; commit_id?:string};
const stages=['Intake','Plan','Approve plan','Build','Review & test','Approve merge','Merge','Deploy','Verify'];
const api=(p:string,o?:RequestInit)=>fetch(`http://localhost:8000${p}`,o).then(r=>r.json());
function App(){const [run,setRun]=useState<{run_id:string;events:Event[]}|null>(null); const [busy,setBusy]=useState(false);
 const refresh=()=>api('/api/runs/RUN-LOCAL-001').then(setRun).catch(()=>{}); useEffect(()=>{refresh()},[]);
 const act=(path:string)=>{setBusy(true); api(path,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify({approver:'Local operator'})}).then(setRun).finally(()=>setBusy(false))};
 const current=run?.events.at(-1)?.stage||'Intake'; const idx=stages.indexOf(current); return <main><header><div><span className="eyebrow">SWFACTORY / LIVE CONTROL ROOM</span><h1>Software delivery, with a visible chain of custody.</h1><p className="sub">Real persisted events · synthetic requirement · nonproduction only</p></div><div className="badge">LIVE LOCAL</div></header>
 <section className="portfolio"><div><span className="eyebrow">PORTFOLIO</span><h2>Calculator</h2><p>LOCAL-101 · Compound interest calculator</p></div><div className="meta"><span>Target repo</span><strong>swfactory-demo-calculator</strong><span>Deploy target</span><strong>local-preview</strong></div><button onClick={()=>api('/api/runs',{method:'POST'}).then(refresh)} disabled={busy||!!run}>Run selected issue</button></section>
 <section className="tracker">{stages.map((s,i)=><div className={i<=idx?'done':''} key={s}><i>{i<idx?'✓':i===idx?'●':'○'}</i><span>{s}</span></div>)}</section>
 <section className="grid"><div className="panel"><span className="eyebrow">WHAT’S HAPPENING NOW</span><h2>{current}</h2><p>{run?.events.at(-1)?.message||'Choose the configured issue to create a live run.'}</p>{current==='Approve plan'&&<button onClick={()=>act('/api/runs/RUN-LOCAL-001/approve-plan')}>Approve plan</button>}{current==='Approve merge'&&<button onClick={()=>act('/api/runs/RUN-LOCAL-001/approve-merge')}>Approve merge</button>}</div><div className="panel"><span className="eyebrow">ACTIVITY</span>{(run?.events||[]).slice().reverse().map(e=><article key={e.id}><b>{e.stage}</b><p>{e.message}</p><small>{e.kind}{e.commit_id?` · ${e.commit_id}`:''}</small></article>)}</div></section></main>}
createRoot(document.getElementById('root')!).render(<App/>);

