export function endpoints(location){
 const api=location?.protocol==='https:'?location.origin:'http://localhost:8000'
 return {api,socket:api.replace(/^http/,'ws')}
}

export const {api:apiOrigin,socket:socketOrigin}=endpoints(globalThis.location)
