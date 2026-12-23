export function navigation(role){
 const pages={admin:['Overview','Assessments','Users','Activity','Sessions','Reports'],evaluator:['Assessments','Sessions','Reports'],candidate:['Assessments','Practice']}
 return Object.hasOwn(pages,role)?[...pages[role],'Guide','Account']:[]
}
export function visibleSessions(rows, reports, filter, text){
 const query=text.trim().toLowerCase()
 return rows.filter(s=>(!reports||s.status==='completed')&&(!filter||s.status===filter)&&
 [s.id,s.config.mode,s.config.prompt].some(value=>value?.toLowerCase().includes(query)))
}
export function clock(seconds){
 return [Math.floor(seconds/60),seconds%60].map(n=>String(n).padStart(2,'0')).join(':')
}
