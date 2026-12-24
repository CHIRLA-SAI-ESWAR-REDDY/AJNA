import {apiOrigin} from '../services/origin.js'
import {taskLabel} from './Communication'
import ReviewTimeline from './ReviewTimeline'
import TranscriptReview from './TranscriptReview'
import AudioReview from './AudioReview'
import {useEffect,useRef,useState} from 'react'
import {staffFetch} from '../stores/authStore'
import {liveCapture} from '../services/liveCapture'
import VisionReview from './VisionReview'
import {clock} from '../services/workspace'

function Playback({id,code,language}){
 const player=useRef(null)
 const clip=useRef(null)
 const [error,setError]=useState('')
 const [loaded,setLoaded]=useState(false)
 useEffect(()=>()=>{if(clip.current)URL.revokeObjectURL(clip.current)},[])
 async function load(position){
   setError('')
   try{
     if(!clip.current){
       const response=await staffFetch(apiOrigin+'/api/assignments/'+id+'/audio/'+code)
       const blob=await response.blob()
       if(!player.current)return
       if(!clip.current){
         clip.current=URL.createObjectURL(blob)
         player.current.src=clip.current
         setLoaded(true)
       }
     }
     if(typeof position==='number'){
       player.current.currentTime=position
       await player.current.play()
     }
   }catch(ex){setError(ex.message)}
 }
 return <>
   <audio ref={player} controls hidden={!loaded} style={{maxWidth:'100%'}}/>
   {!loaded&&<button type="button" onClick={()=>load()}>Load audio</button>}
   {error&&<p role="alert">{error}</p>}
   <TranscriptReview initialLanguage={language} id={id} code={code} seek={load}/>
   <ReviewTimeline id={id} code={code} seek={load}/>
   <AudioReview id={id} code={code} seek={load}/>
 </>
}

export function Evidence({row,index,candidate}){
 const runs=Object.entries(row.runs||{}).filter(([,run])=>run.question===index)
 if(!runs.length)return <p>No saved capture.</p>
 return runs.map(([code,run])=><div key={code} className="notice">
   <strong>{run.closed?'Saved':'Interrupted'} · {(run.counts.samples/16000).toFixed(1)} s audio · {run.counts.frames} frames</strong>
   <p>No face detected in {run.counts.no_face} frames. Multiple faces in {run.counts.multiple}. Check lighting and framing before interpreting these counts.</p>
   {run.vision&&<VisionReview vision={run.vision}/>}
   <p>Live draft · {run.segments.map(s=>s.text).join(' ')||(run.asr?'No text recognized.':'Transcription unavailable.')}</p>
   {!candidate&&run.chunks>0&&<Playback language={row.native_language?(index<2?row.native_language:'en'):'auto'} id={row.id} code={code}/>}
 </div>)
}

export default function Interview({row,now,request,setItem,onCapture}){
 const video=useRef(null), stop=useRef(null), preview=useRef(null), mounted=useRef(true)
 const [phase,setPhase]=useState('idle')
 const [status,setStatus]=useState('')
 const [meter,setMeter]=useState(0)
 const [consent,setConsent]=useState(false)
 const [checked,setChecked]=useState(false)
 const [question,setQuestion]=useState(row.questions[row.position])
 const [until,setUntil]=useState(row.until)
 const [camera,setCamera]=useState(null)
 const [spoken,setSpoken]=useState('')
 const [expressions,setExpressions]=useState(false)
 const [continuity,setContinuity]=useState(false)
 const [text,setText]=useState('')
 const remaining=Math.max(0,Math.ceil((until||row.due)-now))
 const locked=phase!=='idle'
 const pos=row.position
 const language=spoken||(row.native_language?(pos<2?row.native_language:'en'):'auto')
 function release(){
   preview.current?.()
   preview.current=null
   stop.current?.()
   stop.current=null
 }
 useEffect(()=>{
   mounted.current=true
   return ()=>{mounted.current=false;release()}
 },[])
 function state(next){
   if(!mounted.current)return
   setPhase(next)
   onCapture(next!=='idle')
 }
 async function reload(message){
   release()
   state('saving')
   try{
     const latest=await request('/'+row.id)
     if(mounted.current){setItem(latest);setQuestion(latest.questions[latest.position]);setUntil(latest.until);setStatus(message)}
   }catch(ex){setStatus(ex.message)}
   finally{state('idle')}
 }
 async function check(){
   state('checking')
   setChecked(false)
   setStatus('Allow camera and microphone access to test your devices locally.')
   try{
     const stream=await navigator.mediaDevices.getUserMedia({audio:true,video:true})
     if(!mounted.current){stream.getTracks().forEach(t=>t.stop());return}
     let timer,context
     preview.current=()=>{clearInterval(timer);stream.getTracks().forEach(t=>t.stop());context?.close()}
     video.current.srcObject=stream
     await video.current.play()
     if(!mounted.current)return
     context=new AudioContext()
     const analyser=context.createAnalyser()
     context.createMediaStreamSource(stream).connect(analyser)
     const bytes=new Uint8Array(analyser.fftSize)
     timer=setInterval(()=>{
       analyser.getByteTimeDomainData(bytes)
       const level=Math.max(...bytes)-Math.min(...bytes)
       setMeter(level)
       if(level>3&&video.current?.videoWidth)setChecked(true)
     },120)
     state('preview')
     setStatus('Speak and check your framing. This preview stays on your device.')
   }catch{
     release()
     state('idle')
     setStatus('Device check failed. Check camera and microphone permissions and close other capture apps.')
   }
 }
 function start(){
   release()
   setText('')
   setCamera(null)
   state('connecting')
   setStatus('Preparing the interview…')
   const ticket=async()=> (await request('/'+row.id+'/ticket','POST',{
     revision:row.revision,position:pos,consent,continuity,language,expressions
   })).ticket
   stop.current=liveCapture(row.id,video.current,ticket,msg=>{
     if(msg.type==='auth_verified'){setQuestion(msg.question);setUntil(msg.until);state('streaming')}
     if(msg.type==='telemetry_update'){
       if(msg.payload.face_count!==undefined)setCamera(msg.payload)
       if(msg.payload.rms_energy!==undefined)setMeter(Math.min(255,msg.payload.rms_energy*1000))
     }
     if(msg.type==='transcription')setText(previous=>previous+' '+msg.payload.text)
     if(msg.type==='saved')reload('Recording saved. Review the details below before continuing.')
   },message=>{
     setStatus(message)
     if(message.startsWith('Reconnecting'))state('connecting')
     else if(!message.startsWith('Streaming')&&!message.startsWith('Authenticating'))reload(message)
   },true,'/ws/interview/'+row.id+'/'+pos+'?continuity='+Number(continuity)+'&expressions='+Number(expressions))
 }
 async function advance(){
   const final=pos+1===row.total||now>=row.due
   const complete=Object.values(row.runs||{}).some(r=>r.question===pos&&r.closed&&r.chunks&&r.counts.frames&&r.counts.voiced)
   const warning=complete?'':'This question has no complete recording. '
   if(!window.confirm(warning+(final?'Submit this interview to your evaluator?':'Finish this question and continue?')+' You cannot return to it.'))return
   state('saving')
   try{
     const result=await request('/'+row.id+'/advance','POST',{revision:row.revision})
     state('idle')
     setItem(result)
   }catch(ex){state('idle');setStatus(ex.message)}
 }
 function finish(){
   if(stop.current?.finish()){
     state('saving')
     setStatus('Saving audio and finalizing the transcript…')
   }else reload('Capture stopped. Check for saved evidence before continuing.')
 }
 return <article className="card">
   <div className="between"><span className="pill">Question {pos+1} of {row.total}</span>
   <strong>{until?clock(remaining)+' remaining':row.seconds+' seconds per answer'}</strong></div>
   <progress aria-label="Questions completed" max={row.total} value={pos} style={{width:'100%'}}/>
   <p>{pos} completed · {row.total-pos} remaining including this question</p>
   {row.native_language&&pos<4&&<p><strong>{taskLabel(row,pos)}</strong> - {pos%2?'Speak in your own words on the topic below.':'Read the passage aloud exactly as written.'}</p>}
   <h2>{question||'Your question appears when streaming begins.'}</h2>
   <p>Camera frames are analyzed for lighting, faces, head movement and available eye landmarks and discarded. Audio recordings, voice and pause measurements, available transcripts and counts are saved locally, including interrupted attempts. Your evaluator and administrators can review them after submission.</p>
   <p>The timer starts when streaming begins and continues during reconnects. The assessment deadline takes priority.</p>
   <video ref={video} muted playsInline hidden={!locked} style={{width:'100%',maxWidth:480,borderRadius:12}}/>
   {locked&&<p>Microphone <meter value={meter} max="255"/> {camera!==null&&' · Faces detected '+camera.face_count}</p>}
   {camera&&locked&&<p role="status">{camera.state} {camera.face_count===0&&'Center your face and light it from the front.'} {camera.roll!==undefined&&' / Head tilt '+camera.roll+' degrees'} {camera.iris!==undefined&&' / Iris position '+camera.iris}</p>}
   {phase==='preview'&&<label>Spoken language for live captions
     <select value={language} onChange={e=>setSpoken(e.target.value)}>
       <option value="auto">Automatic / mixed</option><option value="en">English</option>
       <option value="te">Telugu</option><option value="hi">Hindi</option>
     </select>
   </label>}
   {phase==='preview'&&<label><input type="checkbox" style={{display:'inline',width:'auto',minHeight:0}} checked={expressions} onChange={e=>setExpressions(e.target.checked)}/> Optional: share live facial expression estimates with my evaluator and save timestamped predictions for review. Frames are discarded. These estimates cannot establish feelings and do not affect scoring.</label>}
   {locked&&expressions&&camera?.expression&&<p>Expression estimate: {camera.expression.label||camera.expression.status}</p>}
   {phase==='preview'&&<label><input type="checkbox" style={{display:'inline',width:'auto',minHeight:0}} checked={continuity} onChange={e=>setContinuity(e.target.checked)}/> Optional: compare my appearance within this recording. The reference stays in memory. Only observations are saved.</label>}
   {phase==='preview'&&<label><input style={{display:'inline',width:'auto',minHeight:0}} type="checkbox" checked={consent} onChange={e=>setConsent(e.target.checked)}/> I consent to camera analysis, audio recording and evaluator review.</label>}
   <div className="row">
     {!locked&&remaining>0&&<button onClick={check}>Check camera and microphone</button>}
     {phase==='preview'&&<button className="primary" disabled={!checked||!consent||!remaining} onClick={start}>Start recording</button>}
     {phase==='preview'&&<button onClick={()=>{release();state('idle');setStatus('Preview closed.')}}>Close preview</button>}
     {phase==='connecting'&&<button onClick={()=>reload('Connection stopped.')}>Cancel connection</button>}
     {phase==='streaming'&&<button className="danger" onClick={finish}>Stop and save recording</button>}
     {!locked&&<button className="primary" onClick={advance}>{pos+1===row.total||now>=row.due?'Submit interview':'Next question'}</button>}
   </div>
   <p role="status">{status}</p>
   {!remaining&&<p>Time is up. Continue to finalize the available evidence.</p>}
   {locked&&text&&<p>{text}</p>}
   <Evidence row={row} index={pos} candidate/>
 </article>
}
