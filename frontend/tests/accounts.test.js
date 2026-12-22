import test from 'node:test'
import assert from 'node:assert/strict'
const storage=new Map()
globalThis.localStorage={getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v),removeItem:k=>storage.delete(k)}
const {default:store,staffFetch}=await import('../src/stores/authStore.js')
const url='http://localhost:8000/api/auth/me'
const tokens={access_token:'old',refresh_token:'refresh',user:{id:'a'}}
test('two expired requests renew once, retry and revoke on logout',async()=>{
 let renew=0,logout=0
 globalThis.fetch=async(path,options)=>{
   if(path.endsWith('/login'))return Response.json(tokens)
   if(path.endsWith('/refresh')){
     renew++
     return Response.json({...tokens,access_token:'fresh',refresh_token:'next'})
   }
   if(options.headers.get('Authorization')==='Bearer old')return Response.json({},{status:401})
   assert.equal(options.headers.get('Authorization'),'Bearer fresh')
   if(path.endsWith('/logout'))logout++
   return Response.json({})
 }
 await store.getState().login('a','b')
 await assert.rejects(staffFetch('https://example.org'))
 await Promise.all([staffFetch(url),staffFetch(url)])
 assert.equal(renew,1)
 assert.equal(store.getState().refreshToken,'next')
 await store.getState().logout()
 assert.equal(logout,1)
 assert.equal(storage.size,0)
})
test('revoked refresh clears the account',async()=>{
 globalThis.fetch=async path=>path.endsWith('/login')?Response.json(tokens):Response.json({},{status:401})
 await store.getState().login('a','b')
 await assert.rejects(staffFetch(url))
 assert.equal(store.getState().isAuthenticated,false)
})
