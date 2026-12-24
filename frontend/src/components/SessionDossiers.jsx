import {apiOrigin} from '../services/origin.js'
import {useState,useEffect,useRef} from 'react'
import {Plus,RefreshCw,Search,X,Video,ClipboardList,FileText,Square,Play,ArrowRight} from 'lucide-react'
import {staffFetch} from '../stores/authStore'
import {visibleSessions} from '../services/workspace'
import {modes} from './modes'
import {Review,CapturePanel} from './SessionReview'

const base=apiOrigin+'/api/sessions'
const post=body=>({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
const labels={created:'Ready',active:'Active',completed:'Completed',paused:'Paused',error:'Error'}
const date=s=>new Date(s.created_at*1000).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'})

function Modal({title,close,locked,children}){
 const ref=useRef(null)
 useEffect(()=>{
   const dialog=ref.current
   dialog.showModal()
   return ()=>dialog.close()
 },[])
 return <dialog ref={ref} aria-labelledby="modal-title" onCancel={e=>{e.preventDefault();if(!locked)close()}}>
 <div className="between modalHead"><h2 id="modal-title">{title}</h2><button disabled={locked} aria-label="Close dialog" onClick={close}><X/></button></div>
 <div className="modalBody">{children}</div></dialog>
}

function Creator({create,busy}){
 const [mode,setMode]=useState('interview')
 return <form onSubmit={e=>{
   e.preventDefault()
   const form=new FormData(e.currentTarget)
   create({mode,prompt:form.get('prompt').trim(),reference_answer:form.get('reference')?.trim()||''})
 }}>
 <fieldset><legend>Choose a session type</legend>
 {modes.map(({icon:Icon,id,name,desc})=><label key={id} className={'choice '+(mode===id?'selected':'')}>
 <input type="radio" name="mode" value={id} checked={mode===id} onChange={()=>setMode(id)}/><Icon/><span>{name}<small>{desc}</small></span></label>)}</fieldset>
 <label>{mode==='interview'?'Interview question':mode==='communication'?'Speaking task':'Exam instructions'} <small>(optional)</small>
 <textarea name="prompt" rows="2" maxLength={2000} placeholder="What should the participant do?"/></label>
 {mode==='interview'&&<label>Reference answer <small>(optional)</small><textarea rows="2" name="reference" maxLength={4000} placeholder="Key ideas for the local similarity comparison"/></label>}
 <p>Creating a session does not turn on your devices.</p><button disabled={busy} className="primary">Create session <ArrowRight/></button>
 </form>
}

export default function SessionDossiers({reports,onCapture}){
 const [sessions,setSessions]=useState(null),[busy,setBusy]=useState(true)
 const [panel,show]=useState(null),[error,fail]=useState(''),[notice,tell]=useState('')
 const [filter,select]=useState(''),[text,search]=useState('')
 function close(){show(null);fail('');onCapture(false)}
 async function load(signal){
   try{
     const rows=await (await staffFetch(base,{signal})).json()
     if(!signal?.aborted)setSessions(rows)
   }catch{if(!signal?.aborted)fail('Could not load sessions. Check your connection or sign in again.')}
   finally{if(!signal?.aborted)setBusy(false)}
 }
 useEffect(()=>{
   const abort=new AbortController()
   queueMicrotask(()=>{if(!abort.signal.aborted)load(abort.signal)})
   return ()=>abort.abort()
 },[])
 async function change(action,s){
   setBusy(true);fail('');tell('')
   const create=action==='create'
   try{
     const path=create?'':'/'+encodeURIComponent(s.id)+'/'+action
     const result=await (await staffFetch(base+path,post(create?s:undefined))).json()
     close();select('');search('')
     if(create){
       setSessions(old=>[result,...(old||[])])
       tell('Session created. Select Start session to choose your devices.')
     }else{
       const updated={...s,status:action==='start'?'active':'completed'}
       setSessions(old=>old.map(row=>row.id===s.id?updated:row))
       if(action==='start'){onCapture(true);show({type:'capture',s:updated})}
       else tell('Session completed. Open the report to check the saved observations.')
     }
   }catch{fail('Request failed. Close this panel and refresh the list before trying again.')}
   finally{setBusy(false)}
 }
 const rows=visibleSessions(sessions||[],reports,filter,text)
 function open(type,s,tab){fail('');tell('');if(type==='capture')onCapture(true);show({type,s,tab})}
 const titles={create:'New session',capture:(modes.find(m=>m.id===panel?.s?.config?.mode)?.name||'Session')+' Â· Live capture',stop:'Finish session?',review:'Session review'}
 return <>
 <div className="between"><div><span className="eyebrow">{reports?'Completed sessions':'Local assessment'}</span><h1>{reports?'Reports':'Sessions'}</h1></div>
 <div className="row"><button onClick={()=>{tell('');fail('');setBusy(true);load()}} disabled={busy}><RefreshCw/>Refresh</button>
 {!reports&&<button className="primary" disabled={busy||!sessions||!!error} onClick={()=>open('create')}><Plus/>New session</button>}</div></div>
 <p>{reports?'Review completed sessions, save ratings and export JSON reports.':'Create a session, start live capture on this computer, then finish and review.'}</p>
 {!reports&&sessions&&<div className="tiles stats">{[['created','Ready to start'],['active','In progress'],['completed','Completed']].map(([id,name])=>
 <button className="card" key={id} aria-pressed={filter===id} onClick={()=>select(filter===id?'':id)}><small>{name}</small><strong>{sessions.filter(s=>s.status===id).length}</strong></button>)}</div>}
 {notice&&<p className="success" role="status">{notice}</p>}
 {!panel&&error&&<p role="alert">{error}</p>}
 <section className="card list"><div className="between toolbar">
 <div className="search"><Search/><input type="search" aria-label="Search sessions" placeholder="Search by prompt, type or ID" value={text} onChange={e=>search(e.target.value)}/></div>
 {!reports&&<select aria-label="Filter by status" value={filter} onChange={e=>select(e.target.value)}><option value="">All statuses</option>{Object.entries(labels).map(([id,name])=><option key={id} value={id}>{name}</option>)}</select>}</div>
 {busy&&!panel&&<p className="empty" role="status">Loading sessionsâ€¦</p>}
 {!busy&&!error&&!rows.length&&<div className="empty"><ClipboardList/><h2>{filter||text?'No matches':reports?'No reports yet':'Create your first session'}</h2>
 <p>{filter||text?'Change your search or clear the filters.':reports?'Completed sessions will appear here.':'Choose New session above to set up an interview, speaking task or proctoring session.'}</p>
 {(filter||text)&&<button onClick={()=>{select('');search('')}}>Clear filters</button>}</div>}
 {!busy&&rows.map(s=>{
 const mode=modes.find(m=>m.id===s.config.mode),Icon=mode?.icon||FileText
 return <article className="session" key={s.id}><div className="sessionInfo">
 <span className={'symbol '+s.config.mode}><Icon/></span><div><div className="row"><strong>{mode?.name||s.config.mode}</strong><span className={'pill '+s.status}>{labels[s.status]||s.status}</span></div>
 <p>{s.config.prompt||'No prompt provided'}</p><small>{date(s)} Â· {s.id.slice(0,8)}</small></div></div>
 <div className="row">
 {s.status==='created'&&<button className="primary" disabled={busy} onClick={()=>change('start',s)}><Play/>Start session</button>}
 {s.status==='active'&&<><button className="primary" onClick={()=>open('capture',s)}><Video/>Live capture</button><button className="danger" disabled={busy} onClick={()=>open('stop',s)}><Square/>Finish</button></>}
 <button onClick={()=>open('review',s,'Report')}><FileText/>{s.status==='completed'?'View report':'Review'}</button>
 <button onClick={()=>open('review',s,s.status==='completed'?'Rubric':'Notes')}>{s.status==='completed'?'Rubric':'Notes'}</button></div></article>})}
 {sessions&&<small className="foot">Showing {rows.length} of the latest {sessions.length} sessions Â· Up to 50 loaded</small>}</section>
 {panel&&<Modal title={titles[panel.type]} locked={busy} close={close}>
 {error&&<p role="alert">{error}</p>}
 {panel.type==='create'&&<Creator create={s=>change('create',s)} busy={busy}/>}
 {panel.type==='capture'&&<CapturePanel session={panel.s} close={()=>{close();tell('Devices closed. Select Finish when the session is over.')}}/>}
 {panel.type==='stop'&&<><p>{panel.s.config.prompt||panel.s.config.mode}</p><p>This ends the session even if no audio or video was captured. You can still add notes and ratings.</p><div className="row"><button disabled={busy} onClick={close}>Keep active</button><button className="primary" disabled={busy} onClick={()=>change('stop',panel.s)}>Finish session</button></div></>}
 {panel.type==='review'&&<Review session={panel.s} initial={panel.tab}/>}
 </Modal>}</>
}
