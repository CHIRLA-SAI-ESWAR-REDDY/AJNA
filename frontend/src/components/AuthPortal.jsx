import {useState} from 'react'
import {ArrowLeft,Eye,EyeOff,ShieldCheck} from 'lucide-react'
import useAuthStore from '../stores/authStore'

export default function AuthPortal({view,go}){
 const {login,register,isLoading}=useAuthStore()
 const [show,setShow]=useState(false)
 const [error,setError]=useState('')
 const signup=view==='register', help=view==='help'
 async function submit(e){
   e.preventDefault()
   const data=new FormData(e.currentTarget)
   const email=data.get('email').trim(), password=data.get('pw')
   setError('')
   try{
     if(signup){
       const name=data.get('name').trim()
       if(!name)throw Error('Enter your name.')
       if(new TextEncoder().encode(password).length>72)throw Error('Use a shorter password, up to 72 bytes.')
       await register(email,password,name)
     }else await login(email,password)
     go('login')
   }catch(ex){setError(ex instanceof TypeError?'Cannot reach Ajna. Start the local services and try again.':ex.message.includes('[object')?'Check the name, email and password.':ex.message)}
 }
 return <main className="auth"><button className="plain" onClick={()=>go('home')}><ArrowLeft/> Home</button>
 <section className="card"><span className="eyebrow"><ShieldCheck/> Local account</span>
 <h1>{signup?'Create a candidate account':help?'Account help':'Welcome back'}</h1>
 <p>{signup?'Register for private practice. Staff accounts are created by your administrator.':help?'Self-service password reset is not available yet. Contact your local administrator for help with access. Never share your password.':'Use your account email. Ajna opens your candidate, evaluator or administrator workspace automatically.'}</p>
 {help?<button className="primary" onClick={()=>go('login')}>Return to sign in</button>:
 <form onSubmit={submit}>
 {signup&&<label>Full name<input required name="name" autoComplete="name" maxLength="100"/></label>}
 <label>Email address<input required type="email" name="email" placeholder="you@example.com" autoComplete="username"/></label>
 <label htmlFor="pw">Password</label><div className="password"><input required id="pw" name="pw" type={show?'text':'password'} minLength={signup?6:1} placeholder={signup?'At least 6 characters':''} autoComplete={signup?'new-password':'current-password'}/><button type="button" className="plain" aria-label={show?'Hide password':'Show password'} onClick={()=>setShow(!show)}>{show?<EyeOff/>:<Eye/>}</button></div>
 {!signup&&<button type="button" className="link" onClick={()=>go('help')}>Forgot password?</button>}
 {error&&<p role="alert">{error}</p>}
 <button className="primary full" disabled={isLoading}>{isLoading?'Please wait…':signup?'Create account':'Sign in'}</button>
 <button type="button" className="link full" onClick={()=>go(signup?'login':'register')}>{signup?'Already registered? Sign in':'New candidate? Create an account'}</button>
 </form>}
 </section></main>
}
