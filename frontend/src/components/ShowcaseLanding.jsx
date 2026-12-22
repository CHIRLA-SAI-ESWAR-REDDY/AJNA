import React from 'react';
import { AudioLines, MessageSquareText, ScanFace } from 'lucide-react';
export default function ShowcaseLanding({user,onSelectRole}) {
  return <main style={{height:'100%',overflowY:'auto',color:'#edf5ff',padding:'4vh 7vw'}}>
    <header style={{display:'flex',alignItems:'center',justifyContent:'space-between'}}>
      <strong style={{letterSpacing:5,fontSize:22}}>AJNA</strong>
      <button className="btn-glass" onClick={()=>onSelectRole('auth')}>Sign In</button>
    </header>
    <section style={{maxWidth:1120,margin:'9vh auto 0'}}>
      <p style={{color:'#5eead4',letterSpacing:3,fontSize:12}}>LOCAL ASSESSMENT WORKSPACE</p>
      <h1 style={{fontSize:'clamp(32px,5vw,68px)',lineHeight:1.1,margin:'18px 0',fontWeight:700}}>Review the interview.<br/>See the evidence.</h1>
      <p style={{fontSize:17,color:'#b5c6da',maxWidth:640,lineHeight:1.6}}>Capture a session with consent, read the transcript and record your assessment. Raw audio and video stay out of the saved report.</p>
      <button className="btn-primary" style={{margin:'26px 0'}} onClick={()=>onSelectRole(user?.role||'auth')}>{user?'Open workspace':'Sign in to start'}</button>
      <div style={{display:'grid',gridTemplateColumns:'repeat(auto-fit,minmax(210px,1fr))',gap:18,marginTop:16}}>
        {[[MessageSquareText,'Interview','Compare transcribed answers with an optional reference. Review the original words alongside similarity.'],[AudioLines,'Communication','Read timed transcript segments and check speaking pace, including pauses.'],[ScanFace,'Proctoring','Review repeated missing or multiple face detections. Check lighting and framing before interpreting a flag.']].map(([Icon,title,description])=>
          <article className="ajna-glass" key={title} style={{padding:22}}><Icon color="#5eead4" size={24}/><h2 style={{fontSize:19,margin:'12px 0 6px'}}>{title}</h2><p style={{color:'#b5c6da',lineHeight:1.55}}>{description}</p></article>)}
      </div>
      <p style={{marginTop:20,color:'#93a9c4'}}>Evaluators manage sessions. Administrators oversee records. Candidate accounts open a practice preview.</p>
    </section>
  </main>;
}
