import {apiOrigin} from './services/origin.js'
import {useEffect,useState} from 'react'
import {Users,Activity,ArrowRight, Sun,Moon,LogOut,UserRound,LayoutDashboard,ClipboardList,BookOpen, Settings2,FileText,Mic} from 'lucide-react'
import {Account,People} from './components/Accounts'
import useAuthStore,{staffFetch} from './stores/authStore'
import Assignments from './components/Assignments'
import AuthPortal from './components/AuthPortal'
import ShowcaseLanding from './components/ShowcaseLanding'
import SessionDossiers from './components/SessionDossiers'
import CandidateCockpit from './components/CandidateCockpit'
import AdminCockpit from './components/AdminCockpit'
import TitleBar from './components/TitleBar'
import {navigation} from './services/workspace'
import './App.css'

const icons={Assessments:ClipboardList,Users,Activity,Overview:LayoutDashboard,Sessions:ClipboardList,Reports:FileText,Practice:Mic,Guide:BookOpen,Account:UserRound}
function Brand(){return <span className="brand"><img alt="" src="./mark.svg"/>Ajna</span>}
function Guide({role}){
 const steps=role==='candidate'?['Choose a practice question or write your own.','Start the timer. Speak aloud and check your framing with the optional camera preview.','Stop the timer and review your own notes. Nothing is submitted to an evaluator.']:['Open Sessions and choose New session. Select a mode and add a prompt.','Start the session, obtain consent and select a device option. Wait for Streaming before speaking.','Close capture, then finish the session. Open Reports to check that audio, frames and words were saved.','Review the transcript and evidence. Save notes, fill in your rubric and export the report as JSON.']
 return <><h1>Getting started</h1><section className="card"><h2>Assessments</h2><p>{role==='candidate'?'Open Assessments and choose an invitation. Start when it opens, save drafts and submit before the deadline. Return here for published feedback.':'Choose Assessments, then New assessment. Enter registered candidate emails, questions and a deadline. Open a submission to score it and publish feedback.'}</p></section><div className="card"><h2>{role==='candidate'?'Practice privately':'Run a local session'}</h2>{steps.map((s,i)=><p className="step" key={i}><b>{i+1}</b>{s}</p>)}</div>
 <div className="card"><h2>What happens to my data?</h2><p>{role==='candidate'?'Practice notes and camera previews stay on this page. Leaving the page clears them.':'Transcripts, timestamps, device counts, notes and ratings are stored in local MongoDB. Assigned live interviews save audio for review. Raw video is not saved. Exported reports may contain personal information.'}</p><p>Speech recognition and similarity require available local models. Camera observations alone cannot establish misconduct.</p></div></>
}

function Workspace({user,themeButton}){
 const {role,full_name,email}=user
 const pages=navigation(role)
 const [page,setPage]=useState(pages[0])
 const [dirty,setDirty]=useState(false)
 useEffect(()=>{
   if(!dirty)return
   const warn=e=>{e.preventDefault();e.returnValue=''}
   window.addEventListener('beforeunload',warn)
   return ()=>window.removeEventListener('beforeunload',warn)
 },[dirty])
 const [capture,setCapture]=useState(false)
 const logout=useAuthStore(s=>s.logout)
 const change=next=>{
   if(next===page)return
   if(page==='Practice'&&!window.confirm('Leave practice? This clears the timer and unsaved notes.'))return
   if(dirty&&!window.confirm('Discard unsaved assessment changes?'))return
   setDirty(false)
   if(next==='exit')logout()
   else setPage(next)
 }
 useEffect(()=>{document.title=page+' · Ajna';document.getElementById('content')?.focus();window.scrollTo(0,0)},[page])
 return <div className="shell">
 <aside className="rail"><Brand/><span className="role">{role} workspace</span>
 <nav aria-label="Workspace">{pages.map(label=>{const Icon=icons[label];return <button key={label} aria-current={page===label?'page':undefined} disabled={capture} onClick={()=>change(label)}><Icon/>{label}</button>})}</nav>
 <div className="railFoot"><span className="avatar">{full_name?.[0]}</span><div><strong>{full_name}</strong><small>{role}</small></div></div></aside>
 <div className="desk"><header className="bar"><span className="context">{role} <span>/</span> {page}</span><div className="row">{themeButton}<button disabled={capture} onClick={()=>change('exit')}><LogOut/>Sign out</button></div></header>
 <main id="content" tabIndex="-1">
 {role==='admin'&&['Users','Activity'].includes(page)&&<People key={page} activity={page==='Activity'}/>}
 {page==='Assessments'&&<Assignments onCapture={setCapture} candidate={role==='candidate'} dirty={dirty} onDirty={setDirty}/>}
 {page==='Overview'&&<AdminCockpit open={()=>change('Sessions')}/>}
 {page==='Practice'&&<CandidateCockpit/>}
 {['Sessions','Reports'].includes(page)&&<SessionDossiers key={page} reports={page==='Reports'} onCapture={setCapture}/>}
 {page==='Guide'&&<Guide role={role}/>}
 {page==='Account'&&<><h1>Account</h1><section className="card"><h2>{full_name}</h2><p>{email}</p><span className="pill">{role}</span></section><Account user={user}/><section className="card"><h2><Settings2/> Appearance</h2><p>Your theme is remembered in this browser.</p>{themeButton}</section></>}
 </main></div></div>
}

export default function App(){
 const {user,isAuthenticated,logout}=useAuthStore()
 const [view,setView]=useState('home')
 const [theme,setTheme]=useState(()=>localStorage.getItem('ajna.theme')==='dark'?'dark':'light')
 const [verifying,setVerifying]=useState(isAuthenticated)
 const [offline,setOffline]=useState(false)
 useEffect(()=>{
   if(!isAuthenticated)document.title='Ajna · Assessment workspace'

 },[isAuthenticated])
 useEffect(()=>{document.documentElement.dataset.theme=theme;localStorage.setItem('ajna.theme',theme)},[theme])
 useEffect(()=>{
   if(!verifying)return
   const controller=new AbortController()
   const timeout=setTimeout(()=>{controller.abort();setOffline(true);setVerifying(false)},10000)
   staffFetch(apiOrigin+'/api/auth/me',{signal:controller.signal})
    .then(async r=>{
      if(controller.signal.aborted)return
      if([401,403].includes(r.status)){logout();setView('login')}
      else if(!r.ok)throw Error()
      else {const current=await r.json();if(!controller.signal.aborted)useAuthStore.setState({user:current})}
    }).catch(()=>{if(!controller.signal.aborted){if(useAuthStore.getState().isAuthenticated)setOffline(true);else setView('login')}})
    .finally(()=>{clearTimeout(timeout);if(!controller.signal.aborted)setVerifying(false)})
   return ()=>{clearTimeout(timeout);controller.abort()}
 },[verifying,logout])
 const dark=theme==='dark'
 const themeButton=<button className="theme" title={dark?'Use light theme':'Use dark theme'} aria-label={dark?'Use light theme':'Use dark theme'} onClick={()=>setTheme(dark?'light':'dark')}>{dark?<Sun/>:<Moon/>}</button>
 return <>{window.electronAPI&&<TitleBar/>}
 {verifying?<main role="status">Checking your account…</main>:offline?<main className="card"><h1>Cannot reach Ajna</h1><p>Start the local services with START.cmd, then retry.</p><button onClick={()=>{setOffline(false);setVerifying(true)}}>Retry</button><button onClick={()=>{setOffline(false);logout()}}>Sign out</button></main>:
 isAuthenticated&&user&&navigation(user.role).length?<Workspace key={user.id} user={user} themeButton={themeButton}/>:
 <div className="public"><header className="top"><button className="plain" aria-label="Ajna home" onClick={()=>setView('home')}><Brand/></button><div className="row">{themeButton}<button onClick={()=>setView(view==='login'?'register':'login')}>{view==='login'?'Create account':'Sign in'} <ArrowRight/></button></div></header>
 {view==='home'?<ShowcaseLanding go={setView}/>:<AuthPortal key={view} view={view} go={setView}/>}</div>}
 </>
}
