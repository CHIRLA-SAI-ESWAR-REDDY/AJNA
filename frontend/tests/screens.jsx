import React from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {test} from 'node:test'
import assert from 'node:assert/strict'
import {CapturePanel} from '../src/components/SessionReview'
import Candidate from '../src/components/CandidateCockpit'
import Auth from '../src/components/AuthPortal'
import Landing from '../src/components/ShowcaseLanding'
import Sessions from '../src/components/SessionDossiers'
import Admin from '../src/components/AdminCockpit'

test('capture choices precede even a long prompt and require an explicit start',()=>{
 for(const mode of ['interview','communication','proctoring']){
   const html=renderToStaticMarkup(<CapturePanel session={{id:'test',config:{mode,prompt:'LONG QUESTION'}}}/>)
   assert.ok(html.includes('Camera + microphone'))
   assert.ok(html.indexOf('Close capture')<html.indexOf('LONG QUESTION'))
   assert.equal(html.includes('Microphone only'),mode!=='proctoring')
   assert.ok(html.includes('<video hidden'))
 }
})
test('candidate practice has no generated response or submission claim',()=>{
 const html=renderToStaticMarkup(<Candidate/>)
 assert.match(html,/Start timer/)
 assert.match(html,/Preview camera/)
 assert.match(html,/Nothing is recorded/)
 assert.doesNotMatch(html,/Submit answer|AI score/i)
})
test('staff screens render explicit loading states and no fabricated counts',()=>{
 assert.match(renderToStaticMarkup(<Sessions/>),/Loading sessions/)
 assert.match(renderToStaticMarkup(<Sessions reports/>),/Reports/)
 assert.match(renderToStaticMarkup(<Admin/>),/Checking database/)
})
test('landing and account pages separate staff sign-in and candidate registration',()=>{
 assert.match(renderToStaticMarkup(<Landing/>),/Register as a candidate/)
 assert.match(renderToStaticMarkup(<Auth view="login"/>),/Forgot password/)
 assert.match(renderToStaticMarkup(<Auth view="register"/>),/Full name/)
 assert.match(renderToStaticMarkup(<Auth view="help"/>),/Recovery code/)
})
import {Account,People} from '../src/components/Accounts'
test('account and administration screens',()=>{
 assert.match(renderToStaticMarkup(<Account user={{full_name:'Sam'}}/>),/Current password/)
 assert.match(renderToStaticMarkup(<People/>),/Create account/)
 assert.match(renderToStaticMarkup(<People activity/>),/Account activity/)
})
import {Attempt,CreateAssignment,stage,assignmentPayload} from '../src/components/Assignments'
test('assessment controls reflect role, deadline and publication',()=>{
 const row={title:'Queues',questions:['Explain FIFO'],opens:10,due:20,status:'started'}
 const html=(candidate,now)=>renderToStaticMarkup(<Attempt {...{row,candidate,now}}/>)
 assert.match(renderToStaticMarkup(<CreateAssignment/>),/Candidate emails/)
 assert.equal(stage(row,5),'Scheduled')
 assert.match(html(true,11),/Submit answers/)
 assert.doesNotMatch(html(false,11),/Submit answers/)
 assert.doesNotMatch(html(true,20),/Submit answers/)
 row.status='submitted'
 row.review={score:90,feedback:'Private draft'}
 assert.match(html(false,21),/Publish feedback/)
 assert.doesNotMatch(html(true,21),/Private draft|Publish feedback/)
 row.status='published'
 assert.match(html(true,21),/90\/100/)
})
import Interview,{Evidence} from '../src/components/Interview'
test('candidate preflight and submitted audio controls are distinct',()=>{
 const row={position:0,questions:['Describe FIFO'],total:1,seconds:60,due:200,
   runs:{abc:{question:0,closed:true,counts:{samples:16000,frames:4,no_face:0,multiple:0},chunks:1,segments:[]}}}
 const html=renderToStaticMarkup(<Interview row={row} now={100}/>)
 assert.match(html,/Check camera and microphone/)
 assert.match(html,/Describe FIFO/)
 assert.doesNotMatch(html,/Load audio/)
 assert.match(renderToStaticMarkup(<Evidence row={row} index={0}/>),/Load audio/)
})

import VisionReview from '../src/components/VisionReview'
test('vision timeline distinguishes missing data and consent',()=>{
 const vision={engine:'OpenCV',tracks:2,events:[{start:12,end:15,label:'Low light'}],
   ranges:{roll:[-3,5]},measured:{eyes:2,pose:0,iris:0,compared:0},continuity:false}
 const html=renderToStaticMarkup(<VisionReview vision={vision}/>)
 assert.match(html,/Low light/)
 assert.match(html,/00:12/)
 assert.match(html,/Iris position unavailable/)
 assert.doesNotMatch(html,/comparison enabled/)
})

import {Measurements} from '../src/components/AudioReview'
test('audio measurements label unknowns and give seek targets for pauses',()=>{
 const data={duration:10,active_seconds:8,inactive_seconds:2,detector:'Silero',pause_count:1,
   pauses:[[2,3.25]],pause_seconds:1.25,pitch_hz:200,periodic_frames:2}
 const html=renderToStaticMarkup(<Measurements data={data}/>)
 assert.match(html,/200 Hz/)
 assert.match(html,/1.25 s/)
 assert.match(html,/No recognized words/)
 assert.match(html,/overlap estimates unavailable/)
 assert.doesNotMatch(html,/NaN|undefined/)
})
test('review controls only appear for staff with saved audio',()=>{
 const row={runs:{key:{question:0,closed:true,counts:{samples:16000,frames:1,no_face:0,multiple:0},chunks:1,segments:[]}}}
 assert.match(renderToStaticMarkup(<Evidence row={row} index={0}/>),/Analyze audio/)
 assert.doesNotMatch(renderToStaticMarkup(<Evidence row={row} index={0} candidate/>),/Analyze audio/)
})
import {Transcript} from '../src/components/TranscriptReview'
test('multilingual review and honest missing confidence',()=>{
 const data={model:'Whisper tiny',mode:'mixed',text:'hello',patterns:{words:1,fillers:0,repetitions:0},
   segments:[{text:'hello',start:3,words:[{text:'hello',start:3,end:4,confidence:null}]}],
   errors:{wer:{percent:100,edits:1,units:1},cer:{percent:20,edits:1,units:5}}}
 const html=renderToStaticMarkup(<Transcript data={data}/>)
 assert.match(html,/Mixed languages/)
 assert.match(html,/Unavailable/)
 assert.match(html,/Character error rate/)
 assert.match(html,/00:03/)
 assert.doesNotMatch(html,/88%|NaN/)
})

import {Findings} from '../src/components/AnswerReview'
test('private answer controls are absent from candidate results',()=>{
 const row={id:'a',status:'published',questions:['Explain queues'],answers:['FIFO'],review:{score:90,feedback:'Good'}}
 assert.doesNotMatch(renderToStaticMarkup(<Attempt row={row} candidate/>),/Review answer content/)
 assert.match(renderToStaticMarkup(<Attempt row={row} candidate={false}/>),/Review answer content/)
})
test('concept review reports unavailable semantic measurements',()=>{
 const result={model:null,concepts:[{concept:'FIFO',status:'Exact phrase'}],conflicts:[],agreement_checks:[],word_count:1,unique_words:1,sentences:1}
 const html=renderToStaticMarkup(<Findings data={{answer:'FIFO',result}}/>)
 assert.match(html,/Semantic comparison unavailable/)
 assert.match(html,/Exact phrase/)
})

import {Windows} from '../src/components/ReviewTimeline'
test('combined timeline makes missing signals explicit',()=>{
 const data={duration:4,detector:'Silero',windows:[{start:2,activity:0,smoothed_dbfs:-96,activity_state:'Quiet',activity_uncertainty:.1,flags:[]}]}
 const html=renderToStaticMarkup(<Windows data={data}/>)
 assert.match(html,/Play 00:02/)
 assert.match(html,/Camera timing unavailable/)
 assert.match(html,/No aligned words/)
 assert.doesNotMatch(html,/NaN|undefined/)
})

import Assignments from '../src/components/Assignments'
import {Suggestions} from '../src/components/Coaching'
test('coaching permission and evaluator tools are separated',()=>{
 const row={id:'a',status:'submitted',questions:['Explain FIFO'],answers:['Queue']}
 assert.match(renderToStaticMarkup(<Assignments candidate={false}/>),/New assessment/)
 assert.match(renderToStaticMarkup(<Attempt row={row} candidate/>),/Allow local AI feedback/)
 assert.doesNotMatch(renderToStaticMarkup(<Attempt row={row} candidate={false}/>),/Generate suggestions/)
 row.coaching_consent={allowed:true}
 assert.match(renderToStaticMarkup(<Attempt row={row} candidate={false}/>),/Generate suggestions/)
 assert.doesNotMatch(renderToStaticMarkup(<Attempt row={row} candidate/>),/Generate suggestions/)
})
test('reviewer can inspect evidence before inserting a suggestion',()=>{
 const result={model:'test',language:'English',evidence:[{id:'Q1',text:'FIFO queue'}],
 draft:{strengths:[],improvements:[],follow_ups:[{text:'Explain FIFO.',quote:'FIFO',evidence_id:'Q1'}]}}
 const html=renderToStaticMarkup(<Suggestions result={result}/>)
 assert.match(html,/FIFO queue/)
 assert.match(html,/Add to editable feedback/)
})

import {Summary} from '../src/components/InterviewReport'
test('live report separates review and publication',()=>{
 const row={id:'example',mode:'live',status:'submitted',questions:['First','Second'],runs:{}}
 const staff=renderToStaticMarkup(<Attempt row={row} candidate={false}/>)
 assert.match(staff,/Interview overview/)
 assert.match(staff,/rating1/)
 assert.match(staff,/Insufficient evidence/)
 assert.doesNotMatch(staff,/Download report/)
 const waiting=renderToStaticMarkup(<Attempt row={row} candidate/>)
 assert.doesNotMatch(waiting,/Interview overview|rating1|Download report/)
 row.status='published'
 row.review={score:80,feedback:'Overall',items:[{rating:'Strong',comment:'Specific example'},{rating:'Needs work',comment:'Explain more'}]}
 const result=renderToStaticMarkup(<Attempt row={row} candidate/>)
 assert.match(result,/Download report/)
 assert.match(result,/Specific example/)
 assert.doesNotMatch(result,/Private review/)
})
test('overview displays coverage without inventing analysis',()=>{
 const html=renderToStaticMarkup(<Summary data={{total:1,recorded:0,seconds:1,questions:[{
  number:1,clips:1,interrupted:1,frames:2,seconds:1,no_face:0,multiple:0,analyzed:0,transcripts:0
 }]}}/>)
 assert.match(html,/Check capture/)
 assert.doesNotMatch(html,/gaps in analyzed clips|NaN|undefined/)
})

import {Exam,Timeline} from '../src/components/Exam'
test('Timed exam shows choices, writing space, server timer and staff review',()=>{
 const row={id:'a',mode:'exam',title:'Exam',questions:['Pick','Explain'],options:[['One','Two'],[]],
   answers:['Two',''],server_time:100,due:165,started:90,submitted:165,automatic:true,
   keys:['Two',null],events:[{id:'e',kind:'hidden',at:105}],status:'submitted'}
 const html=renderToStaticMarkup(<Exam row={row}/>)
 assert.match(html,/1:05 remaining/)
 assert.match(html,/type="radio"/)
 assert.match(html,/textarea/)
 assert.doesNotMatch(html,/Dismiss event/)
 const timeline=renderToStaticMarkup(<Timeline row={row}/>)
 assert.match(timeline,/1 of 1/)
 assert.match(timeline,/Dismiss event/)
 assert.match(timeline,/Time expired/)
})

test('Exam invitations send bank selections without live interview settings',()=>{
 const data=new FormData()
 for(const [key,val] of Object.entries({title:'Exam',mode:'exam',minutes:'5',emails:'a@example.org',due:'2030-01-01T12:00'}))data.append(key,val)
 data.append('bank','first')
 data.append('bank','second')
 const payload=assignmentPayload(data)
 assert.deepEqual(payload.bank_ids,['first','second'])
 assert.equal(payload.minutes,5)
 assert.equal('seconds' in payload,false)
 assert.equal('questions' in payload,false)
})

import {SpeechTasks,ProgressTable,taskLabel} from '../src/components/Communication'
test('Communication tasks preserve prompt order and show missing pace',()=>{
 const data=new FormData()
 data.set('mode','communication')
 data.set('native_language','hi')
 data.set('emails','a@example.org')
 for(const q of ['A','B','C','D'])data.append('task',q)
 const body=assignmentPayload(data)
 assert.equal(body.mode,'live')
 assert.deepEqual(body.questions,['A','B','C','D'])
 assert.equal(taskLabel(body,0),'Hindi reading')
 assert.equal(taskLabel(body,3),'English spontaneous speech')
 assert.match(renderToStaticMarkup(<SpeechTasks/>),/Telugu reading/)
 assert.match(renderToStaticMarkup(<ProgressTable sessions={[{submitted:100,tasks:[{task:'Reading'}]}]}/>),/Pace unavailable/)
})

import {ScoreChart,ReportTools,reportCsv,reportText} from '../src/components/Reports'
test('Published reports preserve CSV text and limit correction controls to staff',()=>{
 const row={title:'=SUM(1)',published:123,submitted:100,score:0,feedback:'Good, "clear"',review:{score:0},
   questions:[{number:1,question:'Read',feedback:'Test'}]}
 const csv=reportCsv(row)
 assert.ok(csv.includes("'=SUM(1)"))
 assert.ok(csv.includes('Good, ""clear""'))
 assert.match(reportText(row),/Score: 0\/100/)
 assert.match(renderToStaticMarkup(<ScoreChart rows={[row]}/>),/0.0\/100/)
 assert.match(renderToStaticMarkup(<ReportTools row={row}/>),/Publish correction/)
 const candidate=renderToStaticMarkup(<ReportTools row={row} candidate/>)
 assert.doesNotMatch(candidate,/Publish correction/)
 assert.match(candidate,/Save as PDF/)
})

import {PolicyForm} from '../src/components/Governance'
test('Admin settings show saved model, disabled coaching and retention limits',()=>{
 const config={active_llm_model:'custom:3b',coaching_enabled:false,retention_days:30}
 const html=renderToStaticMarkup(<PolicyForm config={config}/>)
 assert.match(html,/custom:3b/)
 assert.match(html,/value="30"/)
 assert.doesNotMatch(html,/checked/)
 assert.match(html,/Saving never deletes data/)
})

test('Timed exam explains optional monitoring and evidence limits',()=>{
 const row={id:'test',questions:['Explain'],answers:[''],options:[[]],server_time:1,due:60}
 const candidate=renderToStaticMarkup(<Exam row={row}/>)
 assert.match(candidate,/Allow and start monitoring/)
 assert.match(candidate,/without saving recordings/)
 const report=renderToStaticMarkup(<Timeline row={{...row,keys:[null],started:1,submitted:30,status:'submitted',
   monitor_sessions:1,monitor_frames:12,monitor_samples:32000,events:[{source:'camera',kind:'Low light',at:2,id:'x',duration:2,observations:4,signals:{brightness:21}}]}}/>)
 assert.match(report,/Low light/)
 assert.match(report,/brightness 21/)
 assert.match(report,/Dismiss event/)
})

import {ExpressionSummary,LiveExpression} from '../src/components/VisionReview'

test('expression detail separates uncertain predictions from scores',()=>{
 const data={available:true,model:'MobileFaceNet',counts:{Uncertain:1},samples:[{seconds:1.5,label:'Uncertain',confidence:.42}]}
 const html=renderToStaticMarkup(<ExpressionSummary data={data}/>)
 assert.match(html,/1.50 s/)
 assert.match(html,/Uncertain/)
 assert.match(html,/excluded from scoring/)
 assert.match(renderToStaticMarkup(<LiveExpression id="test"/>),/No current estimate/)
})
