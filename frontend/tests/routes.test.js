import test from 'node:test'
import assert from 'node:assert/strict'
import {endpoints} from '../src/services/origin.js'

test('TLS deployment keeps API and socket on the application host',()=>{
 assert.deepEqual(endpoints({protocol:'https:',origin:'https://localhost:8443'}),
   {api:'https://localhost:8443',socket:'wss://localhost:8443'})
 assert.equal(endpoints().socket,'ws://localhost:8000')
})
