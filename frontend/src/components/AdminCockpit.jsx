import {apiOrigin} from '../services/origin.js'
import Governance from './Governance'
import {useState,useEffect} from 'react'
import {ArrowRight,RefreshCw,Database} from 'lucide-react'
import {staffFetch} from '../stores/authStore'
export default function AdminCockpit({open}){
 const [stats,set]=useState(null),[error,fail]=useState(false)
 async function refresh(signal){
   try{
     const res=await staffFetch(apiOrigin+'/api/admin/system-stats',{signal})
     const data=await res.json()
     if(data.database.status!=='ONLINE')throw Error()
     if(!signal?.aborted)set(data)
   }catch{if(!signal?.aborted)fail(true)}
 }
 useEffect(()=>{
   const abort=new AbortController()
   queueMicrotask(()=>{if(!abort.signal.aborted)refresh(abort.signal)})
   return ()=>abort.abort()
 },[])
 return <><div className="between"><h1>System overview</h1><button onClick={()=>{fail(false);set(null);refresh()}} disabled={!stats&&!error}><RefreshCw/>Refresh</button></div>
 <p>Local database totals across all accounts.</p>
 {error?<p role="alert">Could not load counts. Check your admin access and MongoDB, then refresh.</p>:!stats?<p role="status">Checking databaseâ€¦</p>:
 <><div className="tiles stats">{Object.entries(stats.database.counts).map(([name,count])=><div key={name} className="card"><small>{name.replaceAll('_',' ')}</small><strong>{count}</strong></div>)}</div>
 <p className="hint"><Database/>MongoDB online Â· {stats.database.ping_latency_ms} ms Â· Updated {new Date(stats.timestamp*1000).toLocaleTimeString()}</p></>}
 <Governance/>
 <div className="card"><h2>Review local sessions</h2><p>Open saved observations, evaluator notes and reports across accounts.</p><button className="primary" onClick={open}>View sessions <ArrowRight/></button></div></>
}
