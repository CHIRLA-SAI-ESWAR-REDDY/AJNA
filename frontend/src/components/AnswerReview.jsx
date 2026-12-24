import {apiOrigin} from '../services/origin.js'
import {useState} from 'react'
import {staffFetch} from '../stores/authStore'

export function Findings({data}){
 const r=data.result
 return <section className="findings">
   <h4>Concept review</h4>
   {r.transcription_check&&<p role="note">{r.transcription_check}</p>}
   {r.model?<><p>{r.model} · Cosine similarity from −1 to 1. Higher values indicate closer meaning. They do not establish correctness.</p>
   <div className="row">
     <span>Reference · <b>{r.similarity}</b></span>
     <span>Question · <b>{r.relevance}</b></span>
     <span>Adjacent sentences · <b>{r.continuity??'Unavailable'}</b></span>
   </div></>:<p>Semantic comparison unavailable for this text or model. Only phrase and rule checks are shown.</p>}
   {r.concepts.map((c,i)=><article key={i}>
     <strong>{c.concept}</strong> · {c.status} {c.similarity!=null&&'('+c.similarity+')'}
     {c.excerpt&&<p>“{c.excerpt}”</p>}
   </article>)}
   <h4>Wording to check</h4>
   {r.conflicts.length===0&&<p>No opposing terms or negation flagged by the English rules.</p>}
   {r.conflicts.map((c,i)=><article key={i}><strong>{c.reason}</strong><p>Reference · {c.reference}</p><p>Answer · {c.answer}</p></article>)}
   <p>{r.word_count} words · {r.unique_words} distinct words · {r.sentences} sentences</p>
   {r.agreement_checks.length>0&&<p>Check English subject–verb agreement near “{r.agreement_checks.join('”, “')}”.</p>}
   <details><summary>Answer used for this review</summary><p className="response">{data.answer}</p></details>
 </section>
}

export default function AnswerReview({id,index,live}){
 const [data,setData]=useState(null)
 const [busy,setBusy]=useState(false)
 const [error,setError]=useState('')
 const [reference,setReference]=useState('')
 const [concepts,setConcepts]=useState('')
 const [source,setSource]=useState('draft')
 const [verdict,setVerdict]=useState('')
 const [notes,setNotes]=useState('')
 const [changed,setChanged]=useState(false)
 async function run(method,body){
   setBusy(true)
   setError('')
   try{
     const response=await staffFetch(apiOrigin+'/api/assignments/'+id+'/answers/'+index+'/review',{
       method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)
     })
     const result=await response.json()
     setData(result)
     setReference(result.guide?.reference||'')
     setConcepts(result.guide?.concepts.join('\n')||'')
     setSource(result.guide?.source||'draft')
     setVerdict(result.decision?.verdict||'')
     setNotes(result.decision?.notes||'')
     setChanged(false)
   }catch(ex){setError(ex.message)}
   finally{setBusy(false)}
 }
 function compare(){
   if(data.decision&&!window.confirm('Replace this private review and clear its saved decision?'))return
   run('POST',{reference,source,concepts:concepts.split('\n').map(x=>x.trim()).filter(Boolean),version:data.version})
 }
 return <details className="vision-review" onToggle={e=>{if(e.currentTarget.open&&!data&&!busy)run('GET')}}>
   <summary>Review answer content</summary>
   <p>Private to the assigned evaluator and administrators. Published feedback and scores are entered separately.</p>
   {error&&<p role="alert">{error}</p>}
   {busy&&<p role="status">Processing review…</p>}
   {data&&<fieldset disabled={busy} onChange={e=>e.stopPropagation()}>
     <div onChange={()=>setChanged(true)}>
       {live&&<label>Transcript source<select value={source} onChange={e=>setSource(e.target.value)}>
         <option value="draft">Live draft</option><option value="auto">Detect language</option>
         <option value="en">English</option><option value="te">Telugu</option><option value="hi">Hindi</option><option value="mixed">Mixed languages</option>
       </select></label>}
       {live&&<p>For full transcripts, transcribe each clip in the selected mode first. Verify recognition errors against the audio.</p>}
       <label>Reference answer<textarea rows="3" maxLength="4000" value={reference} onChange={e=>setReference(e.target.value)}/></label>
       <label>Expected concepts · one per line, up to 20<textarea rows="3" value={concepts} onChange={e=>setConcepts(e.target.value)}/></label>
     </div>
     <button type="button" disabled={!reference.trim()||!concepts.trim()} onClick={compare}>Analyze and save comparison</button>
     {data.result&&!changed&&<>
       <Findings data={data}/>
       <label>Your correctness decision<select value={verdict} onChange={e=>setVerdict(e.target.value)}>
         <option value="">Choose after reviewing</option>
         {['Correct','Partially correct','Incorrect','Insufficient evidence'].map(v=><option key={v}>{v}</option>)}
       </select></label>
       <label>Private notes<textarea maxLength="2000" value={notes} onChange={e=>setNotes(e.target.value)}/></label>
       <button type="button" disabled={!verdict} onClick={()=>run('PUT',{version:data.version,verdict,notes})}>Save private decision</button>
       {data.decision&&<p role="status">Saved decision · {data.decision.verdict}</p>}
     </>}
   </fieldset>}
 </details>
}
