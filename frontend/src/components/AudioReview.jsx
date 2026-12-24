import {apiOrigin} from '../services/origin.js'
import {useState} from 'react'
import {staffFetch} from '../stores/authStore'
import {clock} from '../services/workspace'

function value(number,unit=''){
 return number==null?'Unavailable':number+unit
}

export function Measurements({data,seek}){
 const speech=data.detector==='Silero'
 const ratio=data.duration?Math.round(data.active_seconds/data.duration*100):0
 const transcript=data.transcript
 const speakers=data.diarization
 return <section className="audio-review">
   <h3>Audio observations</h3>
   <div className="between"><strong>{speech?'Speech':'Sound activity'} · {ratio}%</strong>
     <small>{data.detector} · {data.duration} s recorded</small></div>
   <progress aria-label="Active recording time" value={ratio} max="100"/>
   <p>{data.active_seconds} s active · {data.inactive_seconds} s inactive</p>
   {!speech&&<p>Only sound level was measured. Background noise can count as activity.</p>}
   <h4>{data.pause_count} internal gaps · {data.pause_seconds} s total</h4>
   <p>Gaps of at least 0.25 s between active sections. Select one to listen from just before it.</p>
   <div className="row">{data.pauses.map(([start,end])=>
     <button type="button" key={start} onClick={()=>seek(Math.max(0,start-.5))}>
       {clock(Math.floor(start))} · {(end-start).toFixed(2)} s
     </button>)}</div>
   {data.pause_count>data.pauses.length&&<small>Showing the first 100 gaps.</small>}
   <h4>Live draft estimates</h4>
   {transcript?<p>{transcript.words} words · {value(transcript.wpm,' words/min')} · {transcript.fillers} possible fillers · {transcript.repetitions} consecutive repeated words</p>:
     <p>No recognized words. Speech rate and filler counts are unavailable.</p>}
   <p>Rate includes pauses and requires three seconds of audio. Filler matching uses English, Telugu and Hindi phrases. Full transcript review runs separately.</p>
   <details><summary>Signal and voice measurements</summary>
     <dl>{[
       ['Spectral centroid',data.centroid_hz,' Hz'],['Spectral bandwidth',data.bandwidth_hz,' Hz'],
       ['85% spectral rolloff',data.rolloff_hz,' Hz'],['Zero crossing rate',data.zero_crossing_rate,''],
       ['Median pitch',data.pitch_hz,' Hz'],['Overall RMS level',data.rms_dbfs,' dBFS'],
       ['Inactive level',data.noise_dbfs,' dBFS'],['Clipped samples',data.clipping_pct,'%'],
       ['Estimated jitter',data.jitter_pct,'%'],['Estimated shimmer',data.shimmer_pct,'%'],
       ['Harmonics-to-noise estimate',data.hnr_db,' dB'],['Periodic frames',data.periodic_frames,'']
     ].map(([label,num,unit])=><div key={label}><dt>{label}</dt><dd>{value(num,unit)}</dd></div>)}</dl>
     {data.pitch_range&&<p>Central 90% pitch range: {data.pitch_range.join(' to ')} Hz</p>}
     {!!data.pitch_track?.length&&<details><summary>Pitch by second · select to listen</summary>
       <div className="row" style={{maxHeight:180,overflow:'auto'}}>{data.pitch_track.map(([sec,hz])=>
         <button type="button" key={sec} onClick={()=>seek(sec)}>{clock(sec)} · {hz} Hz</button>)}</div>
     </details>}
     <p>Pitch and voice variation require enough periodic sound. Other sounds can affect these estimates.</p>
     <p>Mean MFCC coefficients · {data.mfcc?.join(', ')||'Unavailable'}</p>
     {data.egemaps?<details><summary>eGeMAPS features</summary><dl>{Object.entries(data.egemaps).map(([name,num])=>
       <div key={name}><dt>{name}</dt><dd>{value(num)}</dd></div>)}</dl></details>:<p>eGeMAPS unavailable for this recording.</p>}
   </details>
   {speakers?<details><summary>Estimated speaker intervals</summary>
     <p>{speakers.speakers} voice clusters · {speakers.overlap_seconds} s estimated overlap</p>
     <div className="row">{speakers.turns.map(([a,b,label],i)=>
       <button type="button" key={i} onClick={()=>seek(a)}>{label} · {a}–{b} s</button>)}</div>
   </details>:<p>Speaker separation and overlap estimates unavailable.</p>}
   <small>These observations do not identify speakers or affect the evaluation score.</small>
 </section>
}

export default function AudioReview({id,code,seek}){
 const [data,setData]=useState(null)
 const [busy,setBusy]=useState(false)
 const [error,setError]=useState('')
 async function analyze(){
   setBusy(true)
   setError('')
   try{
     const url=apiOrigin+'/api/assignments/'+id+'/audio/'+code+'/analysis'
     const response=await staffFetch(url+(data?'?refresh=true':''),{method:'POST'})
     setData(await response.json())
   }catch(ex){setError(ex.message)}
   finally{setBusy(false)}
 }
 return <>
   <button type="button" disabled={busy} onClick={analyze}>{busy?'Analyzing audio…':data?'Recalculate':'Analyze audio'}</button>
   {error&&<p role="alert">{error}</p>}
   {data&&<Measurements data={data} seek={seek}/>}
 </>
}
