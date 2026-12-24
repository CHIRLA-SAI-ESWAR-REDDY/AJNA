import {apiOrigin} from '../services/origin.js'
import {create} from 'zustand'

const base=apiOrigin
const key='ajna.session'
function read(){
 try{return JSON.parse(localStorage.getItem(key))||{}}catch{return {}}
}
function state(data){
 return {token:data.access_token,refreshToken:data.refresh_token,user:data.user,
   isAuthenticated:Boolean(data.access_token&&data.user),loginId:data.loginId}
}
function save(data){
 localStorage.setItem(key,JSON.stringify(data))
 useAuthStore.setState(state(data))
}
function clear(){
 localStorage.removeItem(key)
 useAuthStore.setState(state({}))
}
async function checked(response){
 if(response.ok)return response
 const {detail}=await response.json().catch(()=>({}))
 throw Error(typeof detail==='string'?detail:'Check the details and try again ('+response.status+').')
}
function post(path,body){
 return fetch(base+'/api/auth/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
}
async function enter(path,body){
 useAuthStore.setState({isLoading:true})
 try{
   const data=await (await checked(await post(path,body))).json()
   save({...data,loginId:crypto.randomUUID()})
   return data.user
 }finally{useAuthStore.setState({isLoading:false})}
}
export async function resetPassword(body){await checked(await post('reset',body))}
const useAuthStore=create((set,get)=>({
 ...state(read()),isLoading:false,
 login:(email,password)=>enter('login',{email,password}),
 register:(email,password,full_name)=>enter('register',{email,password,full_name,role:'candidate'}),
 forget:()=>{if(read().loginId===get().loginId)clear()},
 updateUser:user=>{if(read().loginId===get().loginId)save({...read(),user})},
 logout:async()=>{
   const id=get().loginId
   try{await staffFetch(base+'/api/auth/logout',{method:'POST',signal:AbortSignal.timeout(8000)})}
   catch{if(read().loginId===id)window.alert('Server sign-out could not be confirmed. Signing out locally.')}
   finally{if(read().loginId===id)clear()}
 },
 getWsTicket:async session_id=>{
   try{
     const r=await staffFetch(base+'/api/auth/ws-ticket',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({session_id})})
     return (await r.json()).ticket
   }catch{return null}
 }
}))
export default useAuthStore

if(typeof window!=='undefined'){
 window.addEventListener('storage',e=>{
   if(e.key!==key&&e.key!==null)return
   const data=read()
   if(data.loginId!==useAuthStore.getState().loginId)window.location.reload()
   else useAuthStore.setState(state(data))
 })
}

let pending
function renew(old){
 if(pending)return pending
 async function rotate(){
   if(read().refresh_token!==old.refresh_token)return
   const r=await post('refresh',{refresh_token:old.refresh_token})
   const data=await r.json()
   if(read().refresh_token!==old.refresh_token)return
   if(r.status===401)clear()
   if(!r.ok)throw Error('Unable to renew login.')
   save({...data,loginId:old.loginId})
 }
 const locks=globalThis.navigator?.locks
 pending=(locks?locks.request(key,rotate):rotate()).finally(()=>{pending=null})
 return pending
}
export async function staffFetch(url,options={}){
 const old=read()
 if(!old.access_token||old.loginId!==useAuthStore.getState().loginId||new URL(url).origin!==base)
   throw Error('Authenticated API request required')
 const request=data=>{
   const headers=new Headers(options.headers)
   headers.set('Authorization','Bearer '+data.access_token)
   return fetch(url,{...options,headers})
 }
 let r=await request(old)
 if(r.status===401){
   await renew(old)
   const current=read()
   if(!current.access_token||current.loginId!==old.loginId)throw Error('Sign in again')
   r=await request(current)
   if(r.status===401&&read().access_token===current.access_token)clear()
 }
 if(read().loginId!==old.loginId)throw Error('Login changed')
 return checked(r)
}
