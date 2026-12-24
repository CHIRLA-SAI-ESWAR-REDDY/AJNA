import {LiveExpression} from './VisionReview'
import {apiOrigin} from '../services/origin.js'
import {History,ReportTools} from './Reports'
import {Communication,SpeechTasks,taskLabel} from './Communication'
import {Bank,Exam,Timeline} from './Exam'
import {useEffect,useState} from 'react'
import {Overview,QuestionReview,PublishedReport} from './InterviewReport'
import {Consent,Coaching} from './Coaching'
import AnswerReview from './AnswerReview'
import Interview,{Evidence} from './Interview'
import {staffFetch} from '../stores/authStore'

const date=value=>new Date(value*1000).toLocaleString()
const epoch=value=>new Date(value).getTime()/1000
async function request(path='',method='GET',body){
 const r=await staffFetch(apiOrigin+'/api/assignments'+path,{
   method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)
 })
 return r.json()
}

export function stage(row,now){
 if(row.status==='published')return 'Results available'
 if(row.status==='submitted')return 'Submitted'
 if(row.mode==='live'&&row.status==='started'&&now>=row.due)return 'Time up'
 if(now>=row.due)return 'Closed'
 if(now<row.opens)return 'Scheduled'
 return row.status==='started'?'In progress':'Ready'
}

export function assignmentPayload(data){
 const fields=Object.fromEntries(data)
 const exam=fields.mode==='exam'
 return {
   ...(fields.mode==='communication'?{mode:'live',native_language:fields.native_language}:{mode:fields.mode}),title:fields.title,emails:fields.emails.split(/[,;\s]+/).filter(Boolean),
   ...(exam?{minutes:Number(fields.minutes),bank_ids:data.getAll('bank')}:
     {seconds:Number(fields.seconds),questions:fields.mode==='communication'?data.getAll('task'):fields.questions.split('\n').map(s=>s.trim()).filter(Boolean)}),
   opens:fields.opens?epoch(fields.opens):null,due:epoch(fields.due)
 }
}

export function CreateAssignment({save}){
 const [format,setFormat]=useState('written')
 const exam=format==='exam'
 function submit(event){
   event.preventDefault()
   save(assignmentPayload(new FormData(event.currentTarget)))
 }
 return <form className="card" onSubmit={submit}>
   <h2>New assessment</h2>
   <label>Format<select name="mode" onChange={e=>setFormat(e.target.value)}><option value="written">Written</option><option value="exam">Timed exam</option><option value="communication">Communication assessment</option><option value="live">Live interview · camera and microphone</option></select></label>
   {!exam&&<label>Seconds per live question<input type="number" name="seconds" defaultValue="120" min="30" max="600"/></label>}
   <label>Title<input name="title" required maxLength="120" placeholder="Backend engineering interview"/></label>
   <label>Candidate emails<textarea name="emails" required rows="2" placeholder="Separate registered emails with commas"/></label>
   <p>Up to 30 candidates. Invitations appear in their Assessments tab.</p>
   {format==="communication"?<SpeechTasks/>:exam?<Bank request={request}/>:<label>Questions<textarea name="questions" required rows="6" placeholder="One question per line, up to 20 questions"/></label>}
   <div className="pair">
     <label>Opens (optional)<input name="opens" type="datetime-local"/></label>
     <label>Deadline<input name="due" type="datetime-local" required/></label>
   </div>
   <p>Times use this device’s time zone. Leave opening time blank to start immediately.</p>
   <button className="primary">Assign assessment</button>
 </form>
}

export function Attempt({row,candidate,now,change,markDirty}){
 const [feedback,setFeedback]=useState(row.review?.feedback||'')
 function append(text){
   const updated=[feedback,text].filter(Boolean).join('\n')
   if(updated.length>5000)return 'Feedback would exceed 5,000 characters.'
   setFeedback(updated)
   markDirty(true)
   return 'Added below. Save your draft or publish after reviewing.'
 }
 const state=stage(row,now)
 const exam=row.mode==='exam'
 const live=row.mode==='live'
 const writing=!live&&candidate&&state==='In progress'
 const showEditor=!live&&candidate&&row.status==='started'
 const reviewing=!candidate&&row.status==='submitted'
 function submit(event){
   event.preventDefault()
   const final=event.nativeEvent.submitter?.value==='final'
   const form=new FormData(event.currentTarget)
   const items=live&&reviewing?row.questions.map((_,i)=>({pronunciation:form.get('pronunciation'+i)||null,rating:form.get('rating'+i)||null,comment:form.get('comment'+i)||''})):undefined
   if(final&&items){
     const missing=items.findIndex(q=>!q.rating||!q.comment.trim()||(row.native_language&&!q.pronunciation))
     if(missing>=0){
       window.alert('Complete all ratings and feedback for question '+(missing+1)+'.')
       event.currentTarget.elements.namedItem((items[missing].rating?'comment':'rating')+missing)?.focus()
       return
     }
   }
   if(final&&!window.confirm(writing?'Submit all answers? You cannot edit them afterwards.':'Publish this result? The candidate will see it immediately and only audited score corrections are allowed.'))return
   if(writing)change('answers',{answers:form.getAll('answer'),submit:final})
   else change('review',{items,feedback:form.get('feedback'),score:Number(form.get('score')),publish:final})
 }
 return <article className="card">
   <span className="pill">{state}</span><h2>{row.title}</h2>
   <p>{candidate?'Evaluator · '+row.evaluator:row.email}</p>
   <p>Opens {date(row.opens)} · Due {date(row.due)}</p>
   {candidate&&state==='Ready'&&<><p>{exam?row.minutes+' minutes maximum. The deadline may shorten this time. Saved answers submit automatically when time expires. Tab visibility changes are recorded. Optional camera and microphone monitoring is available during the exam.':live?'Camera and microphone required. Each timed question saves audio, face counts and available transcripts.':'Write your answers and save drafts as you go. Only submitted answers are shared with your evaluator.'}</p>
     <button className="primary" onClick={()=>change('start',{})}>Start assessment</button></>}
   {state==='Closed'&&<p>The submission window has closed.</p>}
   {candidate&&row.status==='submitted'&&<p>Submitted {date(row.submitted)}. Your evaluator has yet to publish feedback.</p>}
   {row.status==='published'&&<section className="notice"><h2>Score · {row.review.score}/100</h2>
     <p className="response">{row.review.feedback}</p><small>Published {date(row.published)}</small></section>}
   {row.status==='published'&&<ReportTools {...{row,candidate,request,change}}/>}
   {exam&&row.automatic&&<p>Time expired. Saved answers were submitted automatically.</p>}
   {exam&&!candidate&&['submitted','published'].includes(row.status)&&<Timeline row={row} request={request}/>}
   {row.native_language&&(row.status==='published'||reviewing)&&<Communication row={row} request={request} candidate={candidate}/>}
   {live&&!candidate&&row.status==='started'&&<LiveExpression key={row.id} id={row.id} request={request}/>}
   {live&&!candidate&&['submitted','published'].includes(row.status)&&<Overview id={row.id}/>}
   {live&&row.status==='published'&&<PublishedReport row={row}/>}
   {candidate&&row.status!=='published'&&<Consent row={row}/>}
   <form onSubmit={submit}>
     {row.questions?.map((question,i)=><section key={i}>
       <h3 tabIndex={-1} id={'answer-'+(i+1)}>{i+1}. {question}</h3>
       {exam&&!candidate&&row.keys[i]&&<p>Correct choice - {row.keys[i]}</p>}
       {row.native_language&&<strong>{taskLabel(row,i)}</strong>}
       {live?<Evidence row={row} index={i} candidate={candidate}/>:showEditor?<label>Answer {i+1}<textarea readOnly={!writing} rows="5" name="answer" maxLength="10000" defaultValue={row.answers?.[i]||''}/></label>:
        <p className="response">{row.answers?.[i]||'No submitted answer yet.'}</p>}
       {reviewing&&<Coaching row={row} index={i} append={append}/>}
       {!candidate&&['submitted','published'].includes(row.status)&&<AnswerReview id={row.id} index={i} live={live}/>}
       {live&&reviewing&&<QuestionReview row={row} index={i}/>}
     </section>)}
     {writing&&<p>{row.saved?'Last saved '+date(row.saved):'Save a draft before leaving. Drafts are not submitted automatically.'}</p>}
     {reviewing&&<>
       <h2>Evaluate submission</h2>
       <label>Score out of 100<input type="number" min="0" max="100" name="score" required defaultValue={row.review?.score}/></label>
       <label>Feedback<textarea name="feedback" required maxLength="5000" rows="5" value={feedback} onChange={e=>setFeedback(e.target.value)}/></label>
       <p>The candidate sees published ratings, score and feedback. {live&&'Published results also include camera counts, timed observations and available audio and speech measurements.'} Private notes stay with staff.</p>
     </>}
     {(writing||reviewing)&&<div className="row">
       <button value="draft">Save draft</button>
       <button value="final" className="primary">{writing?'Submit answers':'Publish feedback'}</button>
     </div>}
   </form>
 </article>
}

export default function Assignments({candidate,dirty,onDirty,onCapture}){
 const [history,setHistory]=useState(false)
 const [capturing,setCapturing]=useState(false)
 const [rows,setRows]=useState([])
 const [offset,setOffset]=useState(0)
 const [item,setItem]=useState(null)
 const [busy,setBusy]=useState(true)
 const [error,setError]=useState('')
 const [message,setMessage]=useState('')
 const [now,setNow]=useState(()=>Date.now()/1000)
 useEffect(()=>{
   const timer=setInterval(()=>setNow(Date.now()/1000),1000)
   return ()=>clearInterval(timer)
 },[])
 useEffect(()=>{
   let live=true
   request('?offset=0').then(data=>{if(live)setRows(data)})
    .catch(ex=>{if(live)setError(ex.message)}).finally(()=>{if(live)setBusy(false)})
   return ()=>{live=false}
 },[])
 async function run(task){
   setBusy(true)
   setError('')
   setMessage('')
   try{await task();onDirty(false)}
   catch(ex){setError(ex.message)}
   finally{setBusy(false)}
 }
 async function list(page){
   setRows(await request('?offset='+page))
   setOffset(page)
   setItem(null)
 }
 function back(){
   if(!dirty||window.confirm('Discard unsaved changes?'))run(()=>list(offset))
 }
 function change(action,data){
   run(async()=>{
     const result=await request('/'+item.id+'/'+action,action==='start'?'POST':'PUT',{...data,revision:item.revision})
     setItem(result)
     setMessage(action==='correction'?'Corrected score published.':data.publish?'Feedback published.':data.submit?'Answers submitted.':action==='start'?'':'Draft saved.')
   })
 }
 function create(data){
   run(async()=>{
     const result=await request('','POST',data)
     setItem(null)
     setRows([])
     onDirty(false)
     setMessage('Assigned to '+result.count+' candidate(s).')
     await list(0)
   })
 }
 return <section className="assessments">
   <div className="between"><h1>Assessments</h1><div className="row">
     {item?<button disabled={busy||capturing} onClick={back}>Back to list</button>:<>
       <button disabled={busy} onClick={()=>{setError('');setMessage('');setHistory(!history)}}>{history?'All assessments':'Reports'}</button>
       {!history&&<button disabled={busy} onClick={back}>Refresh</button>}
       {!candidate&&<button disabled={busy} className="primary" onClick={()=>{setMessage('');setError('');setItem('new')}}>New assessment</button>}
     </>}
   </div></div>
   {!item&&!history&&<p>{candidate?'Open an invitation, resume a draft or view your results.':'Assign written assessments, exams or live interviews and review each candidate’s submission.'}</p>}
   <fieldset disabled={busy} onChange={()=>onDirty(true)}>
     {!item&&history?<History request={request} open={id=>run(async()=>setItem(await request('/'+id)))}/>:item==='new'?<CreateAssignment save={create}/>:item?
       candidate&&item.mode==='exam'&&item.status==='started'?
       <Exam key={item.id} row={item} request={request} setItem={setItem} onDirty={onDirty}/>:
       candidate&&item.mode==='live'&&item.status==='started'?
       <Interview key={item.id+':'+item.revision} row={item} now={now} request={request} setItem={setItem} onCapture={value=>{setCapturing(value);onCapture(value)}}/>:
       <Attempt markDirty={onDirty} key={item.id+':'+item.revision} row={item} candidate={candidate} now={now} change={change}/>:
       <>
         {!busy&&!error&&!rows.length&&<div className="card">{offset?'No more assessments.':candidate?'No invitations yet. Ask your evaluator to assign an assessment to your registered email.':'Create your first assessment to invite candidates.'}</div>}
         {rows.map(row=><article key={row.id} className="card between">
           <div><span className="pill">{stage(row,now)} · {row.native_language?'Communication':row.mode==='live'?'Live interview':row.mode==='exam'?'Timed exam':'Written'}</span><h2>{row.title}</h2>
           <p>{candidate?row.evaluator:row.email} · Due {date(row.due)}</p></div>
           <button onClick={()=>run(async()=>setItem(await request('/'+row.id)))}>Open</button>
         </article>)}
         {(offset>0||rows.length===25)&&<div className="row">
           <button disabled={!offset} onClick={()=>run(()=>list(offset-25))}>Previous</button>
           <button disabled={rows.length!==25} onClick={()=>run(()=>list(offset+25))}>Next</button>
         </div>}
       </>}
   </fieldset>
   {error&&<p role="alert">{error}</p>}
   <p role="status">{busy?'Working…':message}</p>
 </section>
}
