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
