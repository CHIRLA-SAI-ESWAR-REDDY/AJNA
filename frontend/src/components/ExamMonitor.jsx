import {useEffect,useRef,useState} from 'react'
import {liveCapture} from '../services/liveCapture'

export default function ExamMonitor({id,request}){
 const video=useRef(null)
 const stop=useRef(null)
 const [running,setRunning]=useState(false)
 const [status,setStatus]=useState('')
 const [signal,setSignal]=useState(null)
 useEffect(()=>()=>stop.current?.(),[])
 function toggle(){
   setSignal(null)
   if(stop.current){
     stop.current()
     stop.current=null
     setRunning(false)
     setStatus('Monitoring stopped.')
     return
   }
   setRunning(true)
   setStatus('Waiting for device access...')
   const ticket=async()=> (await request('/'+id+'/monitor','POST',{consent:true})).ticket
   stop.current=liveCapture(id,video.current,ticket,msg=>{
     if(msg.type==='signal')setSignal(msg)
   },message=>{
     setStatus(message.replace(' Close capture to retry with microphone only.',''))
     setSignal(null)
   },true,'/ws/exam/'+encodeURIComponent(id))
 }
 return <section className="notice">
   <h3>Optional exam monitoring</h3>
   <p>Starting shares camera frames and microphone audio with the local server. It saves device coverage and timed observations, without saving recordings. Your evaluator reviews these separately from your score. You can stop at any time.</p>
   <div className="row">
     <video ref={video} hidden={!running} muted playsInline style={{width:150,maxWidth:'100%'}}/>
     <button type="button" onClick={toggle}>{running?'Stop monitoring':'Allow and start monitoring'}</button>
   </div>
   <p role="status">{status}</p>
   {signal&&<p>Camera · {signal.camera||'Waiting for frames'} · Microphone · {signal.level==null?'Waiting for audio':signal.level+' dBFS'}</p>}
 </section>
}
