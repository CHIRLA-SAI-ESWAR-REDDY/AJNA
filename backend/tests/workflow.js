async function workflow(){
 window.confirm=()=>true
 async function wait(label,lookup){
   for(let i=0;i<150;i++){
     const el=lookup()
     if(el&&!el.matches?.(':disabled'))return el
     await new Promise(resolve=>setTimeout(resolve,60))
   }
   throw Error('Timeout: '+label)
 }
 const find=selector=>wait(selector,()=>document.querySelector(selector))
 async function click(label){
   const button=await wait(label,()=>[...document.querySelectorAll('button')].find(b=>b.textContent.trim()===label))
   button.click()
 }
 async function input(name,value){
   const el=await find('[name="'+name+'"]')
   Object.getOwnPropertyDescriptor(Object.getPrototypeOf(el),'value').set.call(el,value)
   el.dispatchEvent(new Event('input',{bubbles:true}))
 }
 async function login(name){
   await wait('login screen',()=>document.querySelector('.public'))
   if(!document.querySelector('[name=email]'))await click('Sign in')
   await input('email',name+'@example.org')
   await input('pw','temporary integration password')
   await click('Sign in')
   await click('Assessments')
 }
 await login('amy')
 await click('Open')
 await click('Start assessment')
 await find('textarea[name=answer]')
 document.querySelectorAll('textarea[name=answer]').forEach(el=>el.value='FIFO')
 await click('Submit answers')
 await wait('submission',()=>document.body.textContent.includes('Answers submitted'))
 await click('Sign out')
 await login('sam')
 await click('Open')
 await input('score','87')
 await input('feedback','Browser feedback')
 await click('Publish feedback')
 await wait('publication',()=>document.body.textContent.includes('Feedback published'))
 await click('Sign out')
 await login('amy')
 await click('Reports')
 await click('Browser workflow')
 await wait('result',()=>document.body.textContent.includes('Browser feedback')&&document.body.textContent.includes('87/100'))
}
workflow().then(()=>'passed',e=>e.message).then(body=>fetch('/result',{method:'POST',body}))
