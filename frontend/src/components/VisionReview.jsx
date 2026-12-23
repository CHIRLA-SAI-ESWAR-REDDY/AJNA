import {clock} from '../services/workspace'

const labels={roll:'Head tilt',pitch:'Pitch',yaw:'Yaw',iris:'Horizontal iris position'}

export default function VisionReview({vision}){
 const {measured,events,ranges}=vision
 return <details className="vision-review">
   <summary>Camera timeline · {events.length} sustained observations</summary>
   <p>{vision.engine} · {vision.tracks} single-face tracking intervals · {measured.eyes} frames with eye landmarks</p>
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
