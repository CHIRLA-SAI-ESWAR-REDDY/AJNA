import test from 'node:test'
import assert from 'node:assert/strict'
import {navigation,visibleSessions,clock} from '../src/services/workspace.js'

test('role navigation separates practice from review and rejects unknown roles',()=>{
 assert.deepEqual(navigation('candidate'),['Assessments','Practice','Guide','Account'])
 assert.equal(navigation('admin')[0],'Overview')
 assert.equal(navigation('evaluator')[0],'Assessments')
 assert.ok(!navigation('evaluator').includes('Overview'))
 for(const bad of ['toString','unknown',undefined])assert.deepEqual(navigation(bad),[])
})
const rows=['created','completed','active'].map((status,i)=>({status,id:'session-'+i,config:{mode:i?'communication':'interview',prompt:i===1?'Describe a queue.':''}}))
test('reports exclude in-progress and unstarted records',()=>{
 assert.deepEqual(visibleSessions(rows,true,'',''),[rows[1]])
 assert.deepEqual(visibleSessions(rows,true,'','session-0'),[])
})
test('search supports prompt, mode, ID and combined status filters',()=>{
 assert.deepEqual(visibleSessions(rows,false,'',' QUEUE '),[rows[1]])
 assert.deepEqual(visibleSessions(rows,false,'active','comm'),[rows[2]])
 assert.deepEqual(visibleSessions(rows,false,'','session-0'),[rows[0]])
 assert.deepEqual(visibleSessions([],false,'',''),[])
})
test('practice timer rolls over cleanly',()=>{
 assert.deepEqual([0,59,60,601].map(clock),['00:00','00:59','01:00','10:01'])
})
