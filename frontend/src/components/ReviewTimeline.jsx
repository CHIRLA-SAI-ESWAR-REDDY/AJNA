import {apiOrigin} from '../services/origin.js'
import {useState} from 'react'
import {staffFetch} from '../stores/authStore'
import {clock} from '../services/workspace'

export function Windows({data,seek}){
 const [flagged,setFlagged]=useState(false)
 const count=data.windows.filter(w=>w.flags.length).length
 const rows=data.windows.filter(w=>!flagged||w.flags.length)
 return <section className="fusion">
   <p>{data.duration} seconds · {data.windows.length} intervals · {count} with checks</p>
   <p>Each row covers up to two seconds. Select its time to listen. Checks concern recording quality and never change a score.</p>
   {data.quality_model==='experimental'&&<p>Experimental recording quality index. Higher values prioritize manual review. This is uncalibrated and does not affect candidate ratings.</p>}
   {data.quality_model==='invalid'&&<p>Quality model unavailable. Showing measured evidence only.</p>}
   {!!data.transitions?.length&&<details open><summary>Activity gaps and recovery</summary>
     <p>Approximate boundaries from two-second windows. Background sound can also resume.</p>
     {data.transitions.map(t=><article key={t.start}>
       <button type="button" onClick={()=>seek(Math.max(0,t.start-2))}>Listen from {clock(Math.max(0,t.start-2))}</button>
       <p>{t.duration} s quiet, then activity at {clock(t.end)}. Camera frames during gap: {t.frames}.
         {t.before_words!=null&&' Aligned words before / after: '+t.before_words+' / '+t.after_words}</p>
     </article>)}
   </details>}
   {!data.camera_available&&<p>Camera timing unavailable for this clip.</p>}
   {!data.transcript_available&&<p>Transcribe this clip in the selected mode above, then refresh to include words.</p>}
   {data.unaligned>0&&<p>Untimed words or segments omitted · {data.unaligned}</p>}
   <div className="row">
     <button type="button" aria-pressed={!flagged} onClick={()=>setFlagged(false)}>All intervals</button>
     <button type="button" aria-pressed={flagged} onClick={()=>setFlagged(true)}>Checks only</button>
   </div>
   <p>{data.detector} · Activity is estimated from sound. Higher uncertainty means the quiet or active state is less clear. Smoothed levels use a −96 dBFS floor for silence.</p>
   {!rows.length&&<p>No intervals match this filter.</p>}
   <div className="fusion-list">
     {rows.map(w=><article key={w.start}>
       <div className="row">
         <button className="link" type="button" onClick={()=>seek(w.start)}>Play {clock(w.start)}</button>
         {w.review_index!=null&&<span>Review index {w.review_index}</span>}
         {w.flags.map(f=><span className="pill" key={f}>{f}</span>)}
       </div>
       <p><strong>Audio</strong> · {w.activity_state} · {Math.round(100*w.activity)}% activity · {w.smoothed_dbfs} dBFS smoothed · uncertainty {w.activity_uncertainty} / 1</p>
       <p><strong>Camera</strong> · {w.frames?Object.entries(w.camera).map(([name,n])=>name+' × '+n).join(', '):'No timed frames'}</p>
       <p><strong>Words</strong> · {w.text||'No aligned words'}</p>
       {w.text&&<small>Mean confidence {w.confidence==null?'unavailable':Math.round(w.confidence*100)+'%'} · {w.fillers} possible fillers · {w.repetitions} repetitions</small>}
     </article>)}
   </div>
 </section>
}

export default function ReviewTimeline({id,code,seek}){
 const [language,setLanguage]=useState('auto')
 const [data,setData]=useState(null)
 const [error,setError]=useState('')
 const [busy,setBusy]=useState(false)
 async function load(){
   setBusy(true)
   setError('')
   try{
     const r=await staffFetch(apiOrigin+'/api/assignments/'+id+'/audio/'+code+'/timeline?language='+language)
     setData(await r.json())
   }catch(ex){setError(ex.message);setData(null)}
   finally{setBusy(false)}
 }
 return <details className="vision-review">
   <summary>Combined evidence timeline</summary>
   <label>Saved transcript mode<select disabled={busy} value={language} onChange={e=>{setLanguage(e.target.value);setData(null);setError('')}}>
     <option value="auto">Detect language</option><option value="en">English</option><option value="te">Telugu</option>
     <option value="hi">Hindi</option><option value="mixed">Mixed languages</option>
   </select></label>
   <button type="button" disabled={busy} onClick={load}>{busy?'Aligning…':data?'Refresh timeline':'Build timeline'}</button>
   {error&&<p role="alert">{error}</p>}
   {data&&<Windows data={data} seek={seek}/>}
 </details>
}
