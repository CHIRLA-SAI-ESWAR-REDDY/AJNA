import ExamMonitor from './ExamMonitor'
import {useEffect,useRef,useState} from 'react'

export function Bank({request}){
 const [items,setItems]=useState([])
 const [error,setError]=useState('')
 const [busy,setBusy]=useState(true)
 const [choices,setChoices]=useState('')
 const options=choices.split('\n').map(x=>x.trim()).filter(Boolean)
 useEffect(()=>{
   request('/bank').then(setItems).catch(e=>setError(e.message)).finally(()=>setBusy(false))
 },[request])
 async function add(e){
   const form=e.currentTarget.form
   setBusy(true)
   setError('')
   try{
     const prompt=form.elements.bankPrompt.value.trim()
     const correct=form.elements.correct?.value||null
     const item=await request('/bank','POST',{prompt,options,correct})
     setItems(old=>[item,...old])
     form.elements.bankPrompt.value=''
     setChoices('')
   }catch(err){setError(err.message)}
   finally{setBusy(false)}
 }
 return <section>
   <label>Exam length in minutes<input type="number" name="minutes" defaultValue="30" min="1" max="240" required/></label>
   <p>The deadline ends the exam even if time remains.</p>
   <h3>Question bank</h3>
   <details open={!items.length}>
     <summary>Add a reusable question</summary>
     <label>Question<textarea name="bankPrompt" maxLength="1500"/></label>
     <label>Choices, one per line. Leave blank for a descriptive answer.
       <textarea value={choices} onChange={e=>setChoices(e.target.value)}/></label>
     {!!options.length&&<label>Correct choice<select name="correct">
       <option value="">Choose a key</option>
       {options.map((v,i)=><option key={i} value={v}>{v}</option>)}
     </select></label>}
     <button type="button" disabled={busy} onClick={add}>Save to bank</button>
   </details>
   {error&&<p role="alert">{error}</p>}
   <p>Select 1 to 20 questions in the order shown.</p>
   {items.map(q=><label key={q.id}><input type="checkbox" name="bank" value={q.id}/>
     {q.prompt} · {q.correct?'Key: '+q.correct:'Descriptive'}</label>)}
 </section>
}

export function Exam({row,request,setItem,onDirty}){
 const [answers,setAnswers]=useState(row.answers)
 const [message,setMessage]=useState('Changes save automatically.')
 const [warning,setWarning]=useState('')
 const [locking,setLocking]=useState(false)
 const [sending,setSending]=useState(false)
 const [remaining,setRemaining]=useState(Math.max(0,Math.ceil(row.due-row.server_time)))
 const revision=useRef(row.revision)
 const latest=useRef(row.answers)
 const saved=useRef(row.answers)
 const pending=useRef(false)
 const path='/'+row.id
 async function persist(submit=false){
   if(pending.current)return
   const values=latest.current
   pending.current=true
   setSending(true)
   if(submit)setLocking(true)
   try{
     const result=await request(path+'/answers','PUT',{answers:values,revision:revision.current,submit})
     revision.current=result.revision
     saved.current=values
     if(values===latest.current){onDirty(false);setMessage('Saved')}
     if(submit)setItem(result)
   }catch(e){setLocking(false);setMessage('Save failed. '+e.message)}
   finally{pending.current=false;setSending(false)}
 }
 useEffect(()=>{
   const end=Date.now()+(row.due-row.server_time)*1000
   let active=true,checking=false
   async function tick(){
     const seconds=Math.max(0,Math.ceil((end-Date.now())/1000))
     setRemaining(seconds)
     if(seconds){
       if(saved.current!==latest.current&&!pending.current)persist()
     }else if(!checking){
       checking=true
       try{
         const result=await request(path)
         if(active&&result.status!=='started'){onDirty(false);setItem(result)}
       }catch{if(active)setMessage('Waiting for server confirmation. Retrying...')}
       finally{checking=false}
     }
   }
   function visibility(){
     if(Date.now()>=end)return
     if(document.hidden&&saved.current!==latest.current)persist()
     request(path+'/events','POST',{kind:document.hidden?'hidden':'visible'})
       .catch(()=>setWarning('Could not record a visibility change.'))
   }
   const timer=setInterval(tick,1000)
   document.addEventListener('visibilitychange',visibility)
   return ()=>{active=false;clearInterval(timer);document.removeEventListener('visibilitychange',visibility)}
 },[row])
 function edit(i,value){
   const next=answers.slice()
   next[i]=value
   latest.current=next
   setAnswers(next)
   onDirty(true)
   setMessage('Saving...')
 }
 return <article className="card"><h2>{row.title}</h2>
   <div className="notice" style={{position:'sticky',top:0,zIndex:1}}>
     <strong role="timer">{Math.floor(remaining/60)}:{String(remaining%60).padStart(2,'0')} remaining</strong>
     <span role="status"> · {remaining?message:'Time up. '+(saved.current!==latest.current?'Only saved answers count. ':'')+'Checking submission...'}</span>
   </div>
   {remaining>0&&<ExamMonitor id={row.id} request={request}/>}
   {warning&&<p>{warning}</p>}
   <form onSubmit={e=>{e.preventDefault();if(window.confirm('Submit and lock your answers?'))persist(true)}}>
     <fieldset disabled={!remaining||locking}>
       {row.questions.map((q,i)=><section key={i}>
         <h3>{i+1}. {q}</h3>
         {row.options[i].length?row.options[i].map(choice=><label key={choice}>
           <input type="radio" name={'q'+i} required checked={answers[i]===choice} onChange={()=>edit(i,choice)}/>{choice}
         </label>):<textarea aria-label={q} required rows="5" maxLength="10000" value={answers[i]} onChange={e=>edit(i,e.target.value)}/>}
       </section>)}
       <button className="primary" disabled={sending}>Submit exam</button>
     </fieldset>
   </form>
 </article>
}

export function Timeline({row,request}){
 const [events,setEvents]=useState(row.events)
 const [error,setError]=useState('')
 async function dismiss(e,id){
   e.preventDefault()
   const reason=new FormData(e.currentTarget).get('reason')
   try{
     await request('/'+row.id+'/events/'+id,'PUT',{reason})
     setEvents(old=>old.map(v=>v.id===id?{...v,dismissal:{reason}}:v))
     setError('')
   }catch(err){setError(err.message)}
 }
 const indices=row.keys.map((key,i)=>key?i:null).filter(i=>i!==null)
 return <section>
   {!!indices.length&&<p>Correct choices · {indices.filter(i=>row.answers[i]===row.keys[i]).length} of {indices.length}. Set the overall score after reviewing all answers.</p>}
   <details><summary>Exam timeline ({events.length} observations)</summary>
     <p>{row.monitor_sessions?row.monitor_frames>0&&row.monitor_samples>0?
       row.monitor_frames+' frames checked and '+(row.monitor_samples/16000).toFixed(1)+' seconds of audio analyzed across '+row.monitor_sessions+' connections.':
       'Incomplete media coverage.':'No media monitoring data.'}</p>
     {row.monitor_limited&&<p>Event limit reached. Coverage is incomplete.</p>}
     <p>Browser events can be incomplete and do not establish misconduct. They never affect the score automatically.</p>
     <ol><li>{new Date(row.started*1000).toLocaleString()} · Started</li>
       {events.map(v=><li key={v.id}>{new Date(v.at*1000).toLocaleString()} · {v.source||'Tab'} · {v.kind}
         {v.source&&<p>{v.duration} s observed across {v.observations} samples · {Object.entries(v.signals).map(([key,value])=>key+' '+value).join(' · ')}</p>}
         {v.dismissal?<p>Dismissed · {v.dismissal.reason}</p>:row.status==='submitted'&&
           <form onSubmit={e=>dismiss(e,v.id)}><label>Reason<input name="reason" required maxLength="1500"/></label><button>Dismiss event</button></form>}
       </li>)}
       <li>{new Date(row.submitted*1000).toLocaleString()} · {row.automatic?'Time expired':'Submitted'}</li>
     </ol>
     {error&&<p role="alert">{error}</p>}
   </details>
 </section>
}
