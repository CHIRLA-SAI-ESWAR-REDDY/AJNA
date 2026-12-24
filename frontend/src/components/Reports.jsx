import {useEffect,useState} from 'react'

const date=t=>new Date(t*1000).toLocaleString()
const iso=t=>new Date(t*1000).toISOString()

export function ScoreChart({rows,open}){
 if(!rows.length)return <p>No published results yet.</p>
 const mean=rows.reduce((total,r)=>total+r.review.score,0)/rows.length
 return <>
   <p>Average score for the {rows.length} results shown · {mean.toFixed(1)}/100</p>
   {rows.map(r=><article className="summary-row" key={r.id}>
     <button type="button" className="link" onClick={()=>open(r.id)}>{r.title}</button>
     <p>{r.email||r.evaluator} · {r.native_language?'communication':r.mode} · {date(r.published)}{r.corrected?' · Corrected':''}</p>
     <div className="row">
       <meter min="0" max="100" aria-label={r.title+' score'} value={r.review.score} style={{width:'70%',height:'1.5rem'}}/>
       <strong>{r.review.score}/100</strong>
     </div>
   </article>)}
 </>
}

export function History({request,open}){
 const [offset,page]=useState(0)
 const [data,setData]=useState(null)
 const [error,setError]=useState('')
 useEffect(()=>{
   let active=true
   setData(null)
   setError('')
   request('/reports/history?offset='+offset).then(d=>{if(active)setData(d)})
     .catch(e=>{if(active)setError(e.message)})
   return ()=>{active=false}
 },[offset,request])
 return <section className="card">
   <h2>Published results</h2>
   {error?<p role="alert">{error}</p>:data?<ScoreChart rows={data.rows} open={open}/>:<p>Loading results...</p>}
   <div className="row">
     {!!offset&&<button type="button" onClick={()=>page(offset-10)}>Newer results</button>}
     {data?.more&&<button type="button" onClick={()=>page(offset+10)}>Older results</button>}
   </div>
 </section>
}

function cell(value){
 const raw=String(value??'')
 const safe=/^[\s\u0000-\u001f]*[=+@-]/.test(raw)?"'"+raw:raw
 return '"'+safe.replaceAll('"','""')+'"'
}

export function reportCsv(r){
 const rows=[['Assignment','Title','Format','Candidate','Evaluator','Submitted UTC','Published UTC','Corrected UTC','Score','Feedback','Question','Prompt','Task','Rating','Pronunciation','Comment','Observations']]
 for(const q of r.questions)rows.push([r.assignment,r.title,r.mode,r.candidate,r.evaluator,iso(r.submitted),iso(r.published),
   r.corrected?iso(r.corrected):'',r.score,r.feedback,q.number,q.question,q.task,q.rating,q.pronunciation,q.feedback,q.observations?.join('\n')])
 return '\ufeff'+rows.map(row=>row.map(cell).join(',')).join('\r\n')
}

export function reportText(r){
 return ['AJNA  /  Published assessment',r.title,r.mode+' · '+r.assignment,
   'Candidate: '+r.candidate,'Evaluator: '+r.evaluator,'Submitted: '+date(r.submitted),
   'Published: '+date(r.published),r.corrected?'Score corrected: '+date(r.corrected):'',
   'Score: '+r.score+'/100',r.feedback,
   ...r.questions.map(q=>['',q.number+'. '+q.question,q.task,q.rating,q.pronunciation,q.feedback,...(q.observations||[])].filter(v=>v!=null).join('\n'))
 ].join('\n')
}

function printReport(report){
 const frame=document.createElement('iframe')
 frame.title='Printable assessment'
 frame.style.cssText='position:fixed;width:1px;height:1px;bottom:0;border:0'
 document.body.appendChild(frame)
 const doc=frame.contentDocument
 doc.title='Ajna assessment'
 doc.body.style.cssText='font:12pt/1.55 sans-serif;white-space:pre-wrap;overflow-wrap:anywhere'
 doc.body.textContent=reportText(report)
 const cleanup=()=>frame.remove()
 frame.contentWindow.addEventListener('afterprint',cleanup,{once:true})
 setTimeout(cleanup,120000)
 frame.contentWindow.print()
}

export function ReportTools({row,candidate,request,change}){
 const [error,setError]=useState('')
 async function download(format){
   setError('')
   try{
     const report=await request('/'+row.id+'/report')
     if(format==='pdf')return printReport(report)
     const csv=format==='csv'
     const blob=new Blob([csv?reportCsv(report):JSON.stringify(report,null,2)],{type:csv?'text/csv;charset=utf-8':'application/json'})
     const link=document.createElement('a')
     link.href=URL.createObjectURL(blob)
     link.download='Ajna-'+row.id+'.'+format
     link.click()
     setTimeout(()=>URL.revokeObjectURL(link.href),10000)
   }catch(e){setError(e.message)}
 }
 function correct(e){
   e.preventDefault()
   const form=new FormData(e.currentTarget)
   const score=Number(form.get('score'))
   if(window.confirm('Publish the corrected score of '+score+'/100 immediately?'))change('correction',{score,reason:form.get('reason')})
 }
 return <section>
   {row.corrected&&<p>Score corrected {date(row.corrected)}</p>}
   <div className="row">
     <button type="button" onClick={()=>download('pdf')}>Print / Save as PDF</button>
     <button type="button" onClick={()=>download('csv')}>Download CSV</button>
     <button type="button" onClick={()=>download('json')}>Download report (JSON)</button>
   </div>
   {error&&<p role="alert">{error}</p>}
   {!candidate&&<details>
     <summary>Correct published score</summary>
     {row.corrections?.map((c,i)=><p key={i}>{date(c.at)} · {c.previous} → {c.score} · {c.reason} · Reviewer {c.by}</p>)}
     <form onSubmit={correct}>
       <label>New score out of 100<input name="score" type="number" min="0" max="100" required/></label>
       <label>Reason visible to staff only<textarea name="reason" required maxLength="1500"/></label>
       <button>Publish correction</button>
     </form>
   </details>}
 </section>
}
