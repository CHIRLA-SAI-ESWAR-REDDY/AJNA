import {useState,useRef,useEffect} from 'react'
import {Video,VideoOff,Play,Pause,RotateCcw} from 'lucide-react'
import {clock} from '../services/workspace'

export default function CandidateCockpit(){
 const [seconds,setSeconds]=useState(0),[running,run]=useState(false)
 const [camera,setCamera]=useState(false),[error,setError]=useState(''),[busy,setBusy]=useState(false)
 const video=useRef(),origin=useRef(),stream=useRef()
 useEffect(()=>()=>stream.current?.getTracks().forEach(t=>t.stop()),[])
 useEffect(()=>{
  if(!running)return
  const timer=setInterval(()=>setSeconds(Math.floor((Date.now()-origin.current)/1000)),250)
  return ()=>clearInterval(timer)
 },[running])
 function turnOff(){
   stream.current?.getTracks().forEach(t=>t.stop())
   stream.current=null
   if(video.current)video.current.srcObject=null
   setCamera(false)
 }
 async function preview(){
  if(camera)return turnOff()
  setBusy(true);setError('')
  try{
    const local=await navigator.mediaDevices.getUserMedia({video:true,audio:false})
    if(!video.current){local.getTracks().forEach(t=>t.stop());return}
    stream.current=local;video.current.srcObject=local
    local.getVideoTracks()[0].onended=turnOff
    setCamera(true)
  }catch{setError('Camera unavailable. Check permissions or practice without video.')}
  finally{setBusy(false)}
 }
 return <><span className="eyebrow">Candidate</span><h1>Practice room</h1>
 <p>Private practice only. Assigned interviews and evaluator submissions are not available yet.</p>
 <div className="practice"><article className="card"><h2>Rehearse an answer</h2>
 <label>Practice question<textarea rows="4" defaultValue="Describe a project you worked on. What challenge did you face, and how did you solve it?"/></label>
 <label>Personal notes<textarea rows="6" placeholder="Outline the challenge, your actions and the result."/></label>
 <small>Nothing is recorded or uploaded. Notes are cleared when you leave.</small></article>
 <section className="card"><h2>Speaking timer</h2><div className="timer">{clock(seconds)}</div>
 <div className="row"><button className="primary" onClick={()=>{origin.current=Date.now()-seconds*1000;run(!running)}}>{running?<Pause/>:<Play/>}{running?'Pause':seconds?'Resume':'Start timer'}</button>
 <button onClick={()=>{run(false);setSeconds(0)}}><RotateCcw/>Reset</button></div>
 <hr/><h2>Camera check</h2><p>Check your framing before speaking. Your microphone stays off.</p>
 <button disabled={busy} onClick={preview}>{camera?<VideoOff/>:<Video/>}{camera?'Turn off camera':busy?'Connecting…':'Preview camera'}</button>
 <video hidden={!camera} autoPlay ref={video} muted playsInline/>{error&&<p role="alert">{error}</p>}</section></div></>
}
