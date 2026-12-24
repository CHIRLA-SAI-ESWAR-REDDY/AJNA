import {apiOrigin} from '../services/origin.js'
import {useEffect,useState} from 'react'
import {staffFetch} from '../stores/authStore'

async function admin(path,body){
 const response=await staffFetch(apiOrigin+'/api/admin/'+path,{
   method:body?'POST':'GET',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)
 })
 return response.json()
}

export function PolicyForm({config,save,busy}){
 return <form onSubmit={e=>{
   e.preventDefault()
   const fields=new FormData(e.currentTarget)
   save({revision:config.revision,coaching_enabled:fields.has('enabled'),
     active_llm_model:fields.get('model').trim(),retention_days:Number(fields.get('days'))||null})
 }}>
   <fieldset disabled={busy}>
     <label><input type="checkbox" name="enabled" defaultChecked={config.coaching_enabled}/> Enable local AI coaching</label>
     <label>Installed Ollama model and tag
       <input name="model" required maxLength="100" defaultValue={config.active_llm_model} placeholder="qwen2.5:3b"/>
     </label>
     <p>New coaching requests use this model only with candidate consent. An unavailable model leaves manual review available.</p>
     <label>Retention period in days
       <input type="number" name="days" min="1" max="3650" defaultValue={config.retention_days??''} placeholder="Leave blank to disable"/>
     </label>
     <p>Published assessments become eligible after this many days from publication or the latest score correction. Saving never deletes data.</p>
     <button className="primary">Save policy</button>
   </fieldset>
 </form>
}

export default function Governance(){
 const [config,setConfig]=useState(null)
 const [preview,setPreview]=useState(null)
 const [busy,setBusy]=useState(true)
 const [error,setError]=useState('')
 const [message,setMessage]=useState('')
 async function load(body){
   setBusy(true)
   setError('')
   setMessage('')
   setPreview(null)
   try{
     const saved=await admin('config',body)
     setConfig(saved)
     if(body)setMessage('Saved policy version '+saved.revision)
     const result=await admin('retention')
     if(result.revision!==saved.revision)throw Error('Policy changed. Refresh before editing.')
     setPreview(result)
   }catch(e){setError(e.message)}
   finally{setBusy(false)}
 }
 useEffect(()=>{load()},[])
 return <section className="card">
   <div className="between"><h2>Coaching and retention</h2><button disabled={busy} onClick={()=>load()}>Refresh policy</button></div>
   {config&&<PolicyForm key={config.revision} config={config} busy={busy} save={load}/>}
   {error&&<p role="alert">{error}</p>}
   <p role="status">{busy?'Checking policy...':message}</p>
   {preview&&<p>{preview.days?preview.eligible+' published assessments eligible for offline deletion.':'Retention cleanup disabled.'}</p>}
   <p>Use the offline maintenance tool for backups, recovery and deletion. Review changes in account activity.</p>
 </section>
}
