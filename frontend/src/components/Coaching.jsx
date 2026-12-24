import {apiOrigin} from '../services/origin.js'
import {useState} from 'react'
import {staffFetch} from '../stores/authStore'

async function send(path,method,data){
 const result=await staffFetch(apiOrigin+'/api/assignments/'+path,{
   method,headers:{'Content-Type':'application/json'},body:JSON.stringify(data)
 })
 return result.json()
}

export function Consent({row}){
 const [observations,include]=useState(Boolean(row.coaching_consent?.observations))
 const [allowed,setAllowed]=useState(Boolean(row.coaching_consent?.allowed))
 const [busy,setBusy]=useState(false)
 const [error,setError]=useState('')
 async function toggle(){
   setBusy(true)
   setError('')
   try{
     const saved=await send(row.id+'/coaching-consent','PUT',{allowed:!allowed,observations:!allowed&&observations})
     setAllowed(saved.allowed)
   }catch(ex){setError(ex.message)}
   finally{setBusy(false)}
 }
 return <section className="notice">
   <h3>Optional AI feedback</h3>
   <p>Allow your evaluator to send questions and your submitted answers or transcripts to the local AI model for coaching suggestions. Recordings and account details stay out of the request. Avoid personal information in your answers.</p>
   <p>You can decline without affecting your assessment. Withdrawal stops future requests. It cannot erase suggestions already seen or copied by a reviewer.</p>
   {row.mode==='live'&&<label><input type="checkbox" checked={observations} disabled={allowed||busy} onChange={e=>{e.stopPropagation();include(e.target.checked)}}/> Also share timed camera observations, audio measurements and speech statistics with the local model. Withdraw first to change this choice.</label>}
   <button type="button" disabled={busy} onClick={toggle}>{allowed?'Withdraw permission':'Allow local AI feedback'}</button>
   <p role="status">{allowed?'Permission granted.':'AI feedback is off.'}</p>
   {error&&<p role="alert">{error}</p>}
 </section>
}

export function Suggestions({result,append}){
 const groups=[['strengths','Strengths'],['improvements','Improvements'],['follow_ups','Follow-up questions']]
 return <section>
   <p>Draft · {result.model} · {result.language}. Check each suggestion against the original answer. Matching a quote does not guarantee the interpretation is correct.</p>
   {groups.map(([key,label])=>result.draft[key].length>0&&<section key={key}>
     <h4>{label}</h4>
     {result.draft[key].map((item,i)=><article className="card" key={i}>
       <p>{item.text}</p><blockquote>“{item.quote}”</blockquote>
       <details><summary>Evidence · {item.evidence_id}</summary>
         <p className="response">{result.evidence.find(e=>e.id===item.evidence_id)?.text}</p>
       </details>
       <button type="button" onClick={()=>append(item.text)}>Add to editable feedback</button>
     </article>)}
   </section>)}
 </section>
}

export function Coaching({row,index,append}){
 const [language,setLanguage]=useState('English')
 const [source,setSource]=useState('draft')
 const [result,setResult]=useState(null)
 const [busy,setBusy]=useState(false)
 const [error,setError]=useState('')
 const [notice,setNotice]=useState('')
 if(!row.coaching_consent?.allowed)return <p>Optional AI feedback is off. Only the candidate can grant permission.</p>
 async function generate(){
   setBusy(true)
   setResult(null)
   setNotice('')
   setError('')
   try{setResult(await send(row.id+'/answers/'+index+'/coaching','POST',{language,source}))}
   catch(ex){setError(ex.message)}
   finally{setBusy(false)}
 }
 return <details className="vision-review">
   <summary>Draft AI feedback</summary>
   <p>Candidate permission recorded. {row.coaching_consent.observations?'Saved capture summaries may accompany the answer.':'Only question and answer text are shared.'} Suggestions are temporary. Review and edit before publication.</p>
   <fieldset disabled={busy} onChange={e=>{e.stopPropagation();setResult(null);setError('');setNotice('')}}>
     <label>Feedback language<select value={language} onChange={e=>setLanguage(e.target.value)}>
       {['English','Hindi','Telugu'].map(v=><option key={v}>{v}</option>)}
     </select></label>
     {row.mode==='live'&&<label>Saved transcript source<select value={source} onChange={e=>setSource(e.target.value)}>
       <option value="draft">Live draft</option><option value="auto">Detect language</option>
       <option value="en">English</option><option value="te">Telugu</option><option value="hi">Hindi</option><option value="mixed">Mixed languages</option>
     </select></label>}
     <button type="button" onClick={generate}>{busy?'Generating…':'Generate suggestions'}</button>
   </fieldset>
   {error&&<p role="alert">{error}</p>}
   {result&&<Suggestions result={result} append={text=>setNotice(append(text))}/>}
   {notice&&<p role="status">{notice}</p>}
 </details>
}
