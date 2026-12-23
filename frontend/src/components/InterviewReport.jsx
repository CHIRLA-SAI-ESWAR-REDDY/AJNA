import {useEffect,useState} from 'react'
import {staffFetch} from '../stores/authStore'

const get=async(id,path)=>(await staffFetch('http://localhost:8000/api/assignments/'+id+'/'+path)).json()

export function Summary({data}){
 return <>
   <div className="row">
     <strong>{data.recorded} of {data.total} questions with complete captures</strong>
     <span>{data.seconds} s recorded across all attempts</span>
   </div>
   <p>Includes reconnects. Audio and transcript coverage reflects saved analyses. Refresh after running individual checks.</p>
   {data.questions.map(q=><article className="summary-row" key={q.number}>
     <button type="button" className="link" onClick={()=>document.getElementById('answer-'+q.number)?.focus()}>Question {q.number} · {q.outcome||(q.complete?'Recorded':'Check capture')}</button>
     <p>{q.seconds} s audio · {q.clips} clips · {q.interrupted} interrupted · {q.frames} frames</p>
     <p>{q.no_face} frames without a face detection · {q.multiple} with multiple detections</p>
     <p>Audio analysis {q.analyzed}/{q.clips} {q.pauses!=null&&' · '+q.pauses+' gaps in analyzed clips'} · Full transcripts {q.transcripts}/{q.clips}</p>
     <p>Private review · {q.decision||(q.reviewed?'Comparison saved':'Pending')}</p>
   </article>)}
 </>
}

export function Overview({id}){
 const [data,setData]=useState(null)
 const [error,setError]=useState('')
 const [reload,refresh]=useState(0)
 useEffect(()=>{
   let live=true
   get(id,'overview').then(value=>{if(live)setData(value)}).catch(ex=>{if(live)setError(ex.message)})
   return ()=>{live=false}
 },[id,reload])
 return <section className="notice">
   <div className="between"><h3>Interview overview</h3>
     <button type="button" onClick={()=>{setError('');setData(null);refresh(n=>n+1)}}>Refresh overview</button>
   </div>
   {error?<p role="alert">{error}</p>:data?<Summary data={data}/>:<p role="status">Loading interview evidence…</p>}
 </section>
}

export function QuestionReview({row,index}){
 const saved=row.review?.items?.[index]
 const complete=Object.values(row.runs||{}).some(r=>r.question===index&&r.closed&&r.chunks&&r.counts.frames&&r.counts.voiced)
 return <section className="notice">
   <h4>Candidate feedback · Question {index+1}</h4>
   {!complete&&<p>No complete camera and spoken answer capture. Explain the missing evidence to the candidate.</p>}
   {row.native_language&&<label>Pronunciation clarity
     <small>Listen to the recording. Describe specific words that affected understanding in your feedback. Do not rate accent.</small>
     <select name={'pronunciation'+index} defaultValue={saved?.pronunciation||''}>
       <option value="">Choose after listening</option>
       {complete&&['Clear','Occasional difficulty','Frequent difficulty'].map(v=><option key={v}>{v}</option>)}
       <option>Unavailable</option>
     </select>
   </label>}
   <label>Rating<select name={'rating'+index} defaultValue={saved?.rating||''}>
     <option value="">Select a rating</option>
     {complete&&['Strong','Satisfactory','Needs work'].map(v=><option key={v}>{v}</option>)}
     <option>Insufficient evidence</option>
   </select></label>
   <label>Feedback for this answer<textarea name={'comment'+index} maxLength="1500" rows="3" defaultValue={saved?.comment||''}/></label>
 </section>
}

export function PublishedReport({row}){
 const [error,setError]=useState('')
 async function download(){
   try{
     const report=await get(row.id,'interview-report')
     const link=document.createElement('a')
     link.href=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}))
     link.download='Ajna-interview-'+row.id+'.json'
     link.click()
     setTimeout(()=>URL.revokeObjectURL(link.href),10000)
     setError('')
   }catch(ex){setError(ex.message)}
 }
 return <section className="notice">
   <h3>Published interview report</h3>
   {row.review.items?.map((item,i)=><article key={i} className="summary-row">
     <strong>{i+1}. {row.questions[i]}</strong>
     <p><span className="pill">{item.rating}</span></p>
     {item.pronunciation&&<p>Pronunciation - {item.pronunciation}</p>}
     <p className="response">{item.comment}</p>
   </article>)}
   {!row.review.items&&<p>This earlier report contains overall feedback only.</p>}
   <button type="button" onClick={download}>Download report (JSON)</button>
   {error&&<p role="alert">{error}</p>}
 </section>
}
