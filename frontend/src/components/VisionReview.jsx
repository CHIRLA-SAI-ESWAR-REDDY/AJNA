import {useEffect,useState} from 'react'
import {clock} from '../services/workspace'

const labels={roll:'Head tilt',pitch:'Pitch',yaw:'Yaw',iris:'Horizontal iris position'}

export default function VisionReview({vision}){
 const {measured,events,ranges}=vision
 return <details className="vision-review">
   <summary>Camera timeline · {events.length} sustained observations</summary>
   <p>{vision.engine} · {vision.tracks} single-face tracking intervals · {measured.eyes} frames with eye landmarks</p>
   {vision.expressions&&<ExpressionSummary data={vision.expressions}/>}
   {Object.entries(ranges).map(([key,[low,high]])=>
     <p key={key}>{labels[key]} · {low} to {high}{key==='iris'?' (0 to 1 across the eye)':' degrees'}</p>)}
   {!measured.pose&&<p>Full head pose unavailable.</p>}
   {!measured.iris&&<p>Iris position unavailable.</p>}
   {vision.continuity&&<p>Optional appearance comparison enabled for {measured.compared} frames. Lighting and movement can change the result.</p>}
   {events.length===0?<p>No sustained camera observations recorded.</p>:
     <ol>{events.map((event,i)=><li key={i}>
       <strong>{clock(Math.floor(event.start))} – {clock(Math.floor(event.end))}</strong> · {event.label}
     </li>)}</ol>}
   {vision.truncated&&<p>Only the first 100 intervals are displayed.</p>}
   <small>Times start at this recording. These estimates cannot establish identity, attention or misconduct. They do not affect the score.</small>
 </details>
}

const warning='Visible expression estimates can be wrong. They do not establish feelings, honesty or competence and are excluded from scoring.'
function reading(sample){
 return sample.label?sample.label+' / '+Math.round(sample.confidence*100)+'% model probability':sample.status
}

export function LiveExpression({id,request}){
 const [view,setView]=useState(null)
 useEffect(()=>{
   let active=true,timer
   async function refresh(){
     try{
       const result=await request('/'+id+'/live-expression')
       if(active)setView(result)
     }catch{if(active)setView({error:true})}
     if(active)timer=setTimeout(refresh,1000)
   }
   refresh()
   return ()=>{active=false;clearTimeout(timer)}
 },[id,request])
 return <section><h3>Live expression estimate</h3>
   <p>{view?.error?'Connection unavailable':view?.sample?'Question '+view.question+' / '+reading(view.sample):'No current estimate'}</p>
   <small>{warning}</small></section>
}

export function ExpressionSummary({data}){
 return <section><h4>Expression estimates</h4>
   <small>{data.model} / {warning}</small>
   {!data.available&&<p>Model unavailable for some or all of this recording.</p>}
   {!data.samples.length?<p>No usable samples.</p>:<>
     <ul>{Object.entries(data.counts).map(([name,count])=><li key={name}>{name}: {count} samples</li>)}</ul>
     <details><summary>Timestamped estimates</summary>
       {data.truncated&&<p>Only the latest {data.samples.length} samples are shown. Counts cover the full recording.</p>}
       <ol>{data.samples.map(s=><li key={s.seconds}>{s.seconds.toFixed(2)} s / {reading(s)}</li>)}</ol>
     </details>
   </>}
 </section>
}
