import {apiOrigin} from '../services/origin.js'
import {useState,useRef,useEffect} from 'react'
import {Mic,Video,Download,RefreshCw} from 'lucide-react'
import useAuthStore,{staffFetch} from '../stores/authStore'
import {liveCapture} from '../services/liveCapture'
import {clock} from '../services/workspace'
import {validateEvidence} from '../services/evidence'

export function CapturePanel({session,close}){
 const video=useRef(),stop=useRef()
 const [seconds,time]=useState(0)
 const streaming=statusText=>statusText.startsWith('Streaming')
 const proctor=session.config.mode==='proctoring'
 const [status,set]=useState(''),[camera,show]=useState(false),[metrics,update]=useState({}),[text,append]=useState(''),[flag,mark]=useState('')
 useEffect(()=>()=>stop.current?.(),[])
 useEffect(()=>{
   if(!streaming(status))return
   const interval=setInterval(()=>time(t=>t+1),1000)
   return ()=>clearInterval(interval)
 },[status])
 function start(cam){
   if(stop.current)return
   show(cam);set('Requesting device access…')
   stop.current=liveCapture(session.id,video.current,useAuthStore.getState().getWsTicket,msg=>{
     if(msg.type==='telemetry_update')update(old=>({...old,[msg.modality]:msg.payload}))
     if(msg.type==='transcription')append(old=>[old,msg.payload?.text].filter(Boolean).join(' '))
     if(msg.type==='evidence_created')mark(msg.payload.indicator)
   },value=>set(proctor?value.replace(' Close capture to retry with microphone only.', ' Close capture to retry.'):value),cam)
 }
 return <><div className="between"><strong>Device setup</strong><span className="pill">Streaming time · {clock(seconds)}</span></div>
 {proctor&&<p className="notice">Camera required for face observations. This monitors the room only and does not deliver an exam.</p>}
 <p>Get consent first. Audio and camera frames go to the local service. Only transcripts, counts, timing and flags are saved.</p>
 <div className="row">{!status&&<><button className="primary" onClick={()=>start(true)}><Video/>Camera + microphone</button>
 {!proctor&&<button onClick={()=>start(false)}><Mic/>Microphone only</button>}</>}<button className="danger" onClick={close}>Close capture</button></div>
 <p className="notice" role="status">{status||'Choose a device option, then wait for Streaming before speaking.'}</p>
 {session.config.prompt&&<div className="notice"><strong>{proctor?'Instructions':'Prompt'}</strong><p>{session.config.prompt}</p></div>}
 <video hidden={!camera} ref={video} muted playsInline/>
 {status&&<p>Faces detected {metrics.vision?.face_count??'—'} · Audio level {metrics.audio_speech?.rms_energy??'—'}</p>}
 {flag&&<p>Latest review flag · {flag}</p>}{text&&<p>{text}</p>}</>
}

const scores=['technical','communication','versatility','integrity']
function download(report){
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}))
 a.download='review-'+report.session_id+'.json';a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}

function Report({data}){
 const o=data.observations
 return <>
 <div className="between"><h3>Captured observations</h3><button onClick={()=>download(data)}><Download/>Export JSON</button></div>
 {o.capture_pending&&<p role="alert">Capture is still open or was interrupted. Refresh after closing capture.</p>}
 {o.transcription_unavailable&&<p role="alert">Transcription was unavailable during part or all of this session.</p>}
 {!o.frames&&!o.audio_seconds&&<p className="notice">No media was captured.</p>}
 <div className="numbers">{[[o.audio_seconds+' s','Audio'],[o.frames,'Frames'],[o.word_count,'Words']].map(([value,label])=><div key={label}><strong>{value}</strong><small>{label}</small></div>)}</div>
 {data.mode==='communication'&&<p>Words per minute including pauses · {o.words_per_minute??'Unavailable'}</p>}
 {data.mode==='proctoring'&&<p>Frames without a face · {o.no_face??'Unavailable'}<br/>Multiple faces · {o.multiple??'Unavailable'}</p>}
 {data.mode==='interview'&&<><h3>Reference answer</h3><p>{data.reference_answer||'None provided'}</p>
 <p>Whole-answer similarity · {o.whole_answer_similarity??'Unavailable'}<br/>Mean segment similarity · {o.mean_segment_similarity??'Unavailable'}</p>
 <small>Similarity ranges from −1 to 1. Verify correctness separately. A closed capture, local model and inputs within the model limit are required for whole-answer comparison.</small></>}
 <h3>Transcript</h3>{!o.transcript.length&&<p>No transcript saved.</p>}
 {o.transcript.map((s,i)=><p key={i}><strong>{s.seconds}s </strong>{s.text} {s.similarity!=null&&<small>Similarity {s.similarity}</small>}</p>)}
 <h3>Evidence · {data.evidence.length}</h3><Evidence rows={data.evidence}/>
 <h3>Evaluator review</h3>{data.rubric?.human_scores?Object.entries(data.rubric.human_scores).map(([k,v])=><p className="rating" key={k}>{k} · {v}</p>):<p>No ratings saved.</p>}
 {data.notes.map(n=><p key={n.id}>{n.text}</p>)}</>
}
function Evidence({rows}){
 return <>{!rows.length?<p>No saved flags.</p>:<p>Check each observation in context before drawing conclusions.</p>}
 {rows.map(e=><details key={e.evidence_id}><summary>{e.timestamp_start}–{e.timestamp_end}s · {e.indicator}</summary>
 <p>{e.modality} · {e.severity}</p><pre>{JSON.stringify(e.supporting_signals,null,2)}</pre></details>)}</>
}

export function Review({session,initial}){
 const [tab,setTab]=useState(initial),[data,setData]=useState(null),[error,fail]=useState(''),[saved,tell]=useState(''),[busy,wait]=useState(false)
 const id=session.id,base=apiOrigin+'/api/sessions/'+encodeURIComponent(id)+'/'
 const [version,refresh]=useState(0)
 useEffect(()=>{
   let keep=true
   const endpoint=tab.toLowerCase()
   async function load(){
    try{
      const result=await (await staffFetch(base+endpoint)).json()
      if(tab==='Report'&&result.session_id!==id)throw Error()
      if(tab==='Report'||tab==='Evidence')validateEvidence(id,result.evidence)
      if(keep)setData(result)
    }catch{if(keep)fail('Unable to load this record. Check access and refresh.')}
   }
   load()
   return ()=>{keep=false}
 },[id,base,tab,version])
 function reset(next){setData(null);fail('');tell('');setTab(next);refresh(v=>v+1)}
 async function save(event){
   event.preventDefault()
   const values=Object.fromEntries(new FormData(event.currentTarget))
   if(tab==='Notes'){
     values.text=values.text.trim()
     if(!values.text){fail('Enter a note first.');return}
     values.tags=values.tag?[values.tag]:[];delete values.tag
     values.timestamp=Number(values.timestamp)
   }else for(const k of scores)values[k]=Number(values[k])
   wait(true);fail('');tell('')
   try{
     await staffFetch(base+tab.toLowerCase(),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(values)})
     reset(tab);tell(tab==='Notes'?'Note saved.':'Rubric saved.')
   }catch{fail('Save failed. Check your entries and connection before retrying.')}
   finally{wait(false)}
 }
 return <><p>{session.config.prompt||session.config.mode}</p><small>Session {id}</small>
 <div className="row tabs">{['Report','Evidence','Notes','Rubric'].map(t=><button key={t} disabled={busy} aria-pressed={t===tab} onClick={()=>{if(t!==tab)reset(t)}}>{t}</button>)}<button aria-label="Refresh panel" disabled={busy} onClick={()=>reset(tab)}><RefreshCw/></button></div>
 {error&&<p role="alert">{error}</p>}{saved&&<p className="success" role="status">{saved}</p>}
 {!data&&!error&&<p role="status">Loading {tab.toLowerCase()}…</p>}
 {data&&tab==='Report'&&<Report data={data}/>}
 {data&&tab==='Evidence'&&<Evidence rows={data.evidence}/>}
 {data&&tab==='Notes'&&<form onSubmit={save}>
 {data.notes.map(n=><div className="notice" key={n.id}><small>{n.timestamp}s · {n.tags?.join(', ')}</small><p>{n.text}</p></div>)}
 <label>New observation<textarea name="text" rows="3" required maxLength={10000}/></label>
 <div className="pair"><label>Time in seconds<input name="timestamp" type="number" min="0" step="any" defaultValue="0"/></label><label>Tag (optional)<input name="tag" maxLength="60"/></label></div>
 <button className="primary" disabled={busy}>Save note</button></form>}
 {data&&tab==='Rubric'&&<form onSubmit={save}><p>Enter each rating from 0 to 100 based on your own review. Camera flags alone cannot establish misconduct.</p>
 <div className="pair">{scores.map(k=><label className="rating" key={k}>{k}<input type="number" name={k} min="0" max="100" step="any" required defaultValue={data.human_scores?.[k]??''}/></label>)}</div>
 <label>Recommendation<select name="recommendation" required defaultValue={data.human_scores?.recommendation||''}><option value="">Choose a recommendation</option>{['Strong Hire','Hire','Neutral','Decline'].map(s=><option key={s}>{s}</option>)}</select></label>
 <label>Feedback<textarea name="feedback" rows="3" maxLength={10000} defaultValue={data.human_scores?.feedback}/></label>
 <button disabled={busy} className="primary">Save rubric</button></form>}</>
}
