import {useState} from 'react'
import {ArrowLeft,Eye,EyeOff,ShieldCheck} from 'lucide-react'
import useAuthStore,{resetPassword} from '../stores/authStore'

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
     if(help){await resetPassword({email,code:data.get('code'),new_password:password});go('login');return}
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
 <p>{signup?'Register to receive assessments and practice privately. Staff accounts are created by your administrator.':help?'Ask your administrator for a one-time code. It expires in 15 minutes. After resetting, sign in again.':'Use your account email. Ajna opens your candidate, evaluator or administrator workspace automatically.'}</p>

 <form onSubmit={submit}>
 {signup&&<label>Full name<input required name="name" autoComplete="name" maxLength="100"/></label>}
 <label>Email address<input required type="email" name="email" placeholder="you@example.com" autoComplete="username"/></label>
 {help&&<label>Recovery code<input required name="code" autoComplete="one-time-code"/></label>}
 <label htmlFor="pw">{help?"New password":"Password"}</label><div className="password"><input required id="pw" name="pw" type={show?'text':'password'} minLength={signup||help?12:1} placeholder={signup||help?'At least 12 characters':''} autoComplete={signup||help?'new-password':'current-password'}/><button type="button" className="plain" aria-label={show?'Hide password':'Show password'} onClick={()=>setShow(!show)}>{show?<EyeOff/>:<Eye/>}</button></div>
 {!signup&&!help&&<button type="button" className="link" onClick={()=>go('help')}>Forgot password?</button>}
 {error&&<p role="alert">{error}</p>}
 <button className="primary full" disabled={isLoading}>{isLoading?'Please wait…':help?'Reset password':signup?'Create account':'Sign in'}</button>
 <button type="button" className="link full" onClick={()=>go(signup||help?'login':'register')}>{signup||help?'Already registered? Sign in':'New candidate? Create an account'}</button>
 </form>
 </section></main>
}
