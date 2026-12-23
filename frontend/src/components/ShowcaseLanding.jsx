import {ArrowRight,ShieldCheck} from 'lucide-react'
import {modes} from './modes'

function Illustration(){
 return <svg viewBox="0 0 540 383" className="art" aria-hidden="true">
  <defs><pattern id="grid" width="30" height="30" patternUnits="userSpaceOnUse"><path d="M30 0H0V30" fill="none" stroke="#ffffff" opacity=".09"/></pattern></defs>
  <rect width="540" height="383" fill="#202653" rx="32"/><rect width="540" height="383" fill="url(#grid)" rx="32"/>
  <circle cx="267" cy="182" r="149" fill="none" stroke="#8689ea" strokeDasharray="3 8"/>
  <g transform="rotate(-6 180 180)"><rect x="48" y="52" width="224" height="252" rx="23" fill="#aca9ff"/>
  <path fill="#4341bd" d="M48 257Q74 206 148 205Q234 210 272 276V281Q272 304 249 304H71Q48 304 48 281Z"/>
  <path d="M115 178L103 215Q124 251 175 226L168 180" fill="#b15d45"/>
  <path d="M111 155Q76 113 135 89Q199 76 201 139L213 161L201 166Q196 220 157 204Q126 193 111 155" fill="#f3a078"/>
  <path fill="#151939" d="M111 177Q76 170 80 135Q59 110 89 97Q89 64 126 73Q160 45 181 75Q222 68 211 107Q192 129 159 113L148 151Q124 130 120 150L125 167Z"/>
  <path d="M180 143h4M192 181q-12 3-17-4" stroke="#301b33" strokeWidth="4" fill="none" strokeLinecap="round"/>
  <path d="M98 168V128a43 43 0 0 1 85-12" fill="none" stroke="#f5edce" strokeWidth="8"/><rect x="87" y="132" width="36" height="52" rx="17" fill="#fff9e7"/></g>
  <g transform="rotate(6 375 210)"><rect x="286" y="93" width="202" height="228" rx="22" fill="#9ce1d6"/>
  <path d="M312 267Q346 193 334 170Q333 117 397 117Q457 118 454 189L472 294Z" fill="#161b40"/>
  <path d="M413 200L424 252L361 268L371 207" fill="#ad6659"/>
  <path d="M407 175L368 142Q355 169 338 170L338 188L326 204L340 210Q345 246 370 235Q413 220 419 183Z" fill="#eaa183"/>
  <path d="M351 186h4M348 217q9 3 15-4" stroke="#301b33" strokeWidth="4" strokeLinecap="round" fill="none"/>
  <path d="M286 294Q308 250 365 244Q393 272 423 236Q469 241 488 277V299Q488 321 466 321H308Q286 321 286 299Z" fill="#137b76"/>
  <circle cx="412" cy="204" r="10" fill="none" stroke="#ffe693" strokeWidth="4"/></g>
  <g fill="#fff"><rect x="220" y="39" width="129" height="60" rx="23"/><path d="M244 93v24l24-24"/></g>
  {[9,18,27,16,36,25,10,24,16,8].map((v,i)=><rect key={i} x={242+i*9} y={69-v/2} width="5" height={v} rx="3" fill="#494ac8"/>)}
  <rect x="173" y="268" width="166" height="70" rx="18" fill="#fff"/>
  <circle cx="207" cy="303" r="19" fill="#c5f3e8"/><path d="M198 303l6 6 12-13" strokeWidth="4" stroke="#137b76" fill="none" strokeLinecap="round"/>
  <path d="M242 296h70M242 311h43" stroke="#7374cc" strokeLinecap="round" strokeWidth="6"/>
 </svg>
}
export default function ShowcaseLanding({go}){
 return <main className="landing"><div className="hero"><div>
 <span className="eyebrow">Ajna assessment workspace</span>
 <h1>Lead the interview.<br/><em>Review the details.</em></h1>
 <p>Assign written or live interviews, submit answers and review feedback. You can also practice privately or run a local capture session.</p>
 <div className="row"><button className="primary" onClick={()=>go('login')}>Sign in to Ajna <ArrowRight/></button><button onClick={()=>go('register')}>Register as a candidate</button></div>
 </div><Illustration/></div>
 <div className="between"><h2>Evaluator tools</h2><span className="hint"><ShieldCheck/> Local capture with consent</span></div>
 <div className="tiles">{modes.map(({id,icon:Icon,name,desc})=><article className="card" key={id}><span className={'symbol '+id}><Icon/></span><h3>{name}</h3><p>{desc}</p></article>)}</div>
 </main>
}
