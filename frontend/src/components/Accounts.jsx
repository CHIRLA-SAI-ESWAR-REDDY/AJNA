import {apiOrigin} from '../services/origin.js'
import {useState,useEffect} from 'react'
import useAuthStore,{staffFetch} from '../stores/authStore'

async function api(path,method='GET',body){
 const response=await staffFetch(apiOrigin+'/api/'+path,{
   method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)
 })
 return response.json()
}

function Fields({mode,onSave}){
 const [busy,setBusy]=useState(false)
 const [error,setError]=useState('')
 async function submit(e){
   e.preventDefault()
   const form=e.currentTarget
   setBusy(true)
   setError('')
   try{await onSave(Object.fromEntries(new FormData(form)));form.reset()}
   catch(ex){setError(ex.message)}
   finally{setBusy(false)}
 }
 return <form className="card" onSubmit={submit}>
   <h2>{mode}</h2>
   {mode==='Create account'?<>
     <label>Full name<input required name="full_name" maxLength="100"/></label>
     <label>Email<input required name="email" type="email"/></label>
     <label>Role<select name="role"><option value="candidate">Candidate</option><option value="evaluator">Evaluator</option></select></label>
   </>:<label>Current password<input required name="current_password" type="password" autoComplete="current-password"/></label>}
   <label>New password<input type="password" autoComplete="new-password" required name={mode==='Create account'?'password':'new_password'} minLength="12" placeholder="At least 12 characters"/></label>
   {error&&<p role="alert">{error}</p>}
   <button disabled={busy} className="primary">{mode}</button>
 </form>
}

export function Account({user}){
 const {updateUser,forget}=useAuthStore()
 const [message,setMessage]=useState('')
 async function update(e){
   e.preventDefault()
   try{
     updateUser(await api('auth/me','PATCH',{full_name:e.currentTarget.elements.full_name.value}))
     setMessage('Profile saved.')
   }catch(ex){setMessage(ex.message)}
 }
 return <div className="pair">
   <form className="card" onSubmit={update}><h2>Profile</h2>
     <label>Full name<input name="full_name" required maxLength="100" defaultValue={user.full_name}/></label>
     <button>Save name</button><p role="status">{message}</p>
     <p>Changing your password signs you out. Sign back in with your new password.</p>
   </form>
   <Fields mode="Change password" onSave={async body=>{await api('auth/password','POST',body);forget()}}/>
 </div>
}

export function People({activity=false}){
 const [rows,setRows]=useState(null)
 const [offset,setOffset]=useState(0)
 const [revision,reload]=useState(0)
 const [message,setMessage]=useState('')
 const [code,setCode]=useState('')
 const [error,setError]=useState('')
 useEffect(()=>{
   let live=true
   setRows(null)
   setError('')
   api(activity?'admin/account-events':'admin/users?offset='+offset)
    .then(data=>{if(live)setRows(data)}).catch(ex=>{if(live)setError(ex.message)})
   return ()=>{live=false}
 },[activity,offset,revision])
 async function change(u,body){
   if(!window.confirm((body?'Change access and sign out ':'Have you verified the identity of ')+u.email+'?'))return
   setCode('')
   setMessage('')
   setError('')
   try{
     const path='admin/users/'+encodeURIComponent(u.id)
     if(body){await api(path,'PATCH',body);reload(n=>n+1);setMessage('Updated '+u.email)}
     else setCode(u.email+' — '+(await api(path+'/recovery','POST')).code)
   }catch(ex){setError(ex.message)}
 }
 return <>
   <h1>{activity?'Account activity':'Users'}</h1>
   <p>{activity?'Latest 100 account, policy, retention and consent events. Times are local.':'Verify identity before sharing a recovery code privately. Access changes end the current login.'}</p>
   {!activity&&<Fields mode="Create account" onSave={async body=>{
     const u=await api('admin/users','POST',body)
     setMessage('Created '+u.email)
     setCode('')
     reload(n=>n+1)
   }}/>}
   <button onClick={()=>reload(n=>n+1)}>Refresh</button>
   {message&&<p role="status">{message}</p>}
   {error&&<p role="alert">{error}</p>}
   {code&&<section className="card" style={{overflowWrap:'anywhere'}}>One-time code valid for 15 minutes<br/><strong>{code}</strong> <button onClick={()=>setCode('')}>Dismiss</button></section>}
   {!rows&&!error&&<p>Loading…</p>}
   {rows?.length===0&&<p>No more records.</p>}
   {rows?.map((u,i)=>activity?
     <article className="card" key={i}><strong>{u.action.replaceAll('_',' ')}</strong> · {new Date(u.at*1000).toLocaleString()}<p>Actor {u.actor||'Unknown'} {u.target&&' / Target '+u.target}</p></article>:
     <article className="card" key={u.id} style={{overflowWrap:'anywhere'}}>
       <h2>{u.full_name}</h2><p>{u.email} · {u.id} · {u.role} · {u.is_active?'Active':'Inactive'}</p>
       {u.role!=='admin'&&<div className="row" style={{flexWrap:'wrap'}}>
         <button onClick={()=>change(u,{is_active:!u.is_active})}>{u.is_active?'Deactivate':'Activate'}</button>
         <button onClick={()=>change(u,{role:u.role==='candidate'?'evaluator':'candidate'})}>Make {u.role==='candidate'?'evaluator':'candidate'}</button>
         <button disabled={!u.is_active} onClick={()=>change(u)}>Issue recovery code</button>
       </div>}
     </article>)}
   {!activity&&<div className="row"><button disabled={!offset} onClick={()=>setOffset(offset-50)}>Previous</button>
   <button disabled={rows?.length!==50} onClick={()=>setOffset(offset+50)}>Next</button></div>}
 </>
}
