import {useEffect,useState} from 'react'

export function taskLabel(row,index){
 const language=index<2?(row.native_language==='te'?'Telugu':'Hindi'):'English'
 return language+(index%2?' spontaneous speech':' reading')
}

export function SpeechTasks(){
 const [language,setLanguage]=useState('te')
 return <section>
   <label>Native language<select name="native_language" onChange={e=>setLanguage(e.target.value)}>
     <option value="te">Telugu</option><option value="hi">Hindi</option>
   </select></label>
   <p>Provide a passage to read aloud and a speaking topic in each language. Reuse the same prompts to track progress.</p>
   {[0,1,2,3].map(i=><label key={i<2?language+i:i}>{taskLabel({native_language:language},i)}
     <textarea name="task" required maxLength="1500" rows="3" placeholder={i%2?'Topic to discuss':'Passage to read aloud'}/>
   </label>)}
 </section>
}

export function ProgressTable({sessions}){
 return <>{sessions.map(session=><section key={session.submitted}>
   <h4>{new Date(session.submitted*1000).toLocaleString()}</h4>
   {session.tasks.map(t=><article className="summary-row" key={t.task}>
     <strong>{t.task}</strong>
     <p>{t.seconds==null?'Recording unavailable':t.seconds+' s recorded'} · {t.wpm==null?'Pace unavailable':t.words+' words · '+t.wpm+' words/min'}</p>
     {t.distinct!=null&&<p>{t.distinct} distinct words | {t.fillers} possible fillers</p>}
     {t.active!=null?<p>{t.active} s active | {t.gaps} internal gaps {t.active_wpm!=null&&' | '+t.active_wpm+' words per active minute'}</p>:<p>Activity and gap measurements unavailable.</p>}
     <p>Pronunciation · {t.pronunciation||'Pending review'}</p>
   </article>)}
 </section>)}</>
}

export function Communication({row,request,candidate}){
 const [sessions,setSessions]=useState([])
 const [error,setError]=useState('')
 const [reload,setReload]=useState(0)
 useEffect(()=>{
   let active=true
   request('/'+row.id+'/communication').then(data=>{if(active)setSessions(data)})
     .catch(e=>{if(active)setError(e.message)})
   return ()=>{active=false}
 },[row.id,row.revision,reload,request])
 return <section className="notice">
   <h3>Communication progress</h3>
   <p>Current assessment and up to four earlier published attempts with the same evaluator, languages and prompts.</p>
   <p>Pace estimates include pauses. Transcription errors and language differences affect word counts. Compare each task with its earlier attempts.</p>
   {!candidate&&<p>Run audio analysis and the full transcript for every clip in the specified language, then refresh. Interrupted captures leave pace unavailable.</p>}
   <button type="button" onClick={()=>{setError('');setReload(n=>n+1)}}>Refresh progress</button>
   {error?<p role="alert">{error}</p>:sessions.length?<ProgressTable sessions={sessions}/>:<p>Loading progress...</p>}
 </section>
}
