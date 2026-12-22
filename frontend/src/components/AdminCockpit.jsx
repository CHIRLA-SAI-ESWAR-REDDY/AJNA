import React, {useEffect, useState} from 'react';
import WorkspaceHeader from './WorkspaceHeader';
import { staffFetch } from '../stores/authStore';
import SessionDossiers from './SessionDossiers';

export default function AdminCockpit({user,onLogout,onNavigateRole}) {
  const [tab,setTab]=useState('Overview');
  const [stats,setStats]=useState(null);
  const [error,setError]=useState(false);
  async function refresh(){
    setError(false);
    setStats(null);
    try {
      const r=await staffFetch('http://localhost:8000/api/admin/system-stats');
      const data=await r.json();
      if(data.database.status!=='ONLINE') throw Error();
      setStats(data);
    } catch {setError(true);}
  }
  useEffect(()=>{refresh()},[]);
  return <div className="cockpit-shell" style={{WebkitAppRegion:'no-drag'}}>
    <WorkspaceHeader role="admin" user={user} onLogout={onLogout} onNavigateRole={onNavigateRole} activeTab={tab}
      tabs={['Overview','Session Dossiers'].map(id=>({id,label:id}))} onTabChange={setTab}/>
    {tab==='Session Dossiers'? <SessionDossiers/> :
    <section className="ajna-glass" style={{margin:24,padding:28,overflowY:'auto',color:'#edf5ff'}}>
      <button className="btn-glass" style={{float:'right'}} onClick={refresh}>Refresh</button>
      <h2 style={{fontSize:24}}>Local system overview</h2>
      {error?<p role="alert">Cannot load counts. Check your admin login and MongoDB.</p>:!stats?<p role="status">Checking database...</p>:<>
        <p>MongoDB online · {stats.database.ping_latency_ms} ms · {new Date(stats.timestamp*1000).toLocaleString()}</p>
        <div style={{display:'grid',gridTemplateColumns:'repeat(auto-fit,minmax(160px,1fr))',gap:18,marginTop:24}}>
          {Object.entries(stats.database.counts).map(([key,n])=><div key={key} style={{background:'#101d31',padding:24,borderRadius:14}}>
          <div style={{color:'#98b2d0',textTransform:'capitalize'}}>{key.replaceAll('_',' ')}</div>
          <strong style={{fontSize:32,color:'#5eead4'}}>{n}</strong></div>)}
        </div>
        <p style={{marginTop:24}}>Open Session Dossiers to review transcripts, evidence and evaluator notes across accounts.</p>
      </>}
    </section>}
  </div>;
}
