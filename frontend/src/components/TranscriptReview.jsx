import {apiOrigin} from '../services/origin.js'
import {useState} from 'react'
import {staffFetch} from '../stores/authStore'
import {clock} from '../services/workspace'

const labels={auto:'Detect language',en:'English',te:'Telugu',hi:'Hindi',mixed:'Mixed languages'}
const percent=x=>x==null?'Unavailable':Math.round(x*100)+'%'

export function Transcript({data,seek}){
 const {patterns,errors}=data
 return <section className="transcript">
   <p>{data.model} · {labels[data.mode]} {data.detected&&' · Initial language '+data.detected+' ('+percent(data.language_probability)+')'}</p>
   {!data.text&&<p>No speech recognized in this clip.</p>}
   {data.text&&<>
     <p>Select a word to replay it. Percentages are model estimates. Missing alignment is shown as plain text.</p>
     <div className="transcript-lines">
       {data.segments.map((segment,index)=><section key={index}>
         <button type="button" className="link" onClick={()=>seek(segment.start)}>{clock(Math.floor(segment.start))} · Play segment</button>
         <div className="row">{segment.words.length?segment.words.map((word,i)=>
           word.start==null?<span key={i}>{word.text}</span>:
           <button type="button" key={i} onClick={()=>seek(word.start)} title={word.start+'–'+word.end+' s'}>
             {word.text} <small>{percent(word.confidence)}</small>
           </button>):<span>{segment.text}</span>}</div>
       </section>)}
     </div>
     <p>{patterns.words} words · {patterns.fillers} possible fillers · {patterns.repetitions} immediate repetitions</p>
     {patterns.fillers>0&&<p>Possible fillers · {patterns.filler_examples.join(', ')}</p>}
     {patterns.repetitions>0&&<p>Repeated phrases · {patterns.repetition_examples.join(', ')}</p>}
     <small>Common expressions may be intentional. Check the recording before interpreting them.</small>
   </>}
   {errors&&<div role="status">
     <h4>Transcription accuracy check</h4>
     <p>Word error rate · {errors.wer.percent}% ({errors.wer.edits} edits / {errors.wer.units} reference words)</p>
     <p>Character error rate · {errors.cer.percent}% ({errors.cer.edits} edits / {errors.cer.units} reference characters)</p>
     <small>Lower is better. Insertions can push rates above 100%. These measure recognition errors only.</small>
   </div>}
 </section>
}

export default function TranscriptReview({id,code,seek,initialLanguage='auto'}){
 const [language,setLanguage]=useState(initialLanguage)
 const [data,setData]=useState(null)
 const [reference,setReference]=useState('')
 const [busy,setBusy]=useState(false)
 const [error,setError]=useState('')
 async function run(compare=false){
   setBusy(true)
   setError('')
   try{
     const response=await staffFetch(apiOrigin+'/api/assignments/'+id+'/audio/'+code+'/transcript',{
       method:'POST',headers:{'Content-Type':'application/json'},
       body:JSON.stringify({language,refresh:!!data&&!compare,reference:compare?reference:null})
     })
     setData(await response.json())
   }catch(ex){setError(ex.message)}
   finally{setBusy(false)}
 }
 return <details className="vision-review">
   <summary>Review full transcript</summary>
   <label>Recording language<select disabled={busy} value={language} onChange={e=>{setLanguage(e.target.value);setData(null);setError('')}}>
     {Object.entries(labels).map(([key,name])=><option key={key} value={key}>{name}</option>)}
   </select></label>
   {language==='mixed'&&<p>Whisper checks language across audio windows. Short switches within a sentence may be missed.</p>}
   <button type="button" disabled={busy} onClick={()=>run()}>{busy?'Processing…':data?'Transcribe again':'Transcribe recording'}</button>
   {error&&<p role="alert">{error}</p>}
   {data&&<>
     <Transcript data={data} seek={seek}/>
     <label>Reference transcript<textarea rows="3" disabled={busy} placeholder="Type exactly what you hear, including repeated words." maxLength="20000" value={reference}
       onChange={e=>{setReference(e.target.value);setData({...data,errors:null})}}/></label>
     <p>The reference is used for this comparison only. Case, punctuation and extra spaces are ignored.</p>
     <button type="button" disabled={busy||!reference.trim()} onClick={()=>run(true)}>Compare transcripts</button>
   </>}
 </details>
}
