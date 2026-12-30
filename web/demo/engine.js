import model from "./model.json"
const {weights,bias,labels,products,clauses,policy,reasons}=model
const roles={customer:"Aarav Rao",reviewer:"Nisha Kapoor",admin:"Dev Malhotra"}
const key="returnguard-v1", day=86400000
const stamp=t=>new Date(t??Date.now()).toISOString()
const id=p=>p+"-"+crypto.randomUUID().slice(0,8).toUpperCase()
const dot=(a,b)=>a.reduce((n,v,i)=>n+v*b[i],0)
const hash=async s=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(s))),x=>x.toString(16).padStart(2,"0")).join("")
const seedRows=[
["Meera Iyer",0,2,2,"The right ear cup stopped working on the second day."],
["Arjun Reddy",2,4,1,"I no longer need it."],
["Diya Menon",1,19,0,"The shoes are too small."],
["Kabir Das",3,2,3,"I ordered green but received a different bag."],
["Nila Shah",4,3,0,"Sleeves are too short."],
["Riya Sen",8,3,1,""],
["Dev Patel",7,6,4,"The charger was missing from the package.",false],
["Ananya Roy",6,3,1,"I changed my mind."],
["Rahul Kumar",5,4,1,""]]
function similarity(text,[terms,idf,docs]){
 const words=(text.toLowerCase().match(/\b\w\w+\b/g)||[]).filter(w=>terms.includes(w))
 const tokens=words.concat(words.slice(1).map((w,i)=>words[i]+" "+w))
 const values=terms.map((w,i)=>idf[i]*tokens.filter(k=>w===k).length)
 const norm=Math.hypot(...values)||1
 return docs.map(d=>dot(values,d)/norm)
}
async function append(c,actor,action,details,time=stamp()){
 const row={case_id:c.id,seq:c.events.length+1,created:time,actor,action,details,previous:c.events.at(-1)?.digest||"0".repeat(64)}
 c.events.push({...row,digest:await hash(JSON.stringify(row))})
}
async function verify(c){
 let previous="0".repeat(64),seq=1
 for(const {digest,...row} of c.events){
 if(row.seq!==seq++||row.previous!==previous||digest!==await hash(JSON.stringify(row)))return false
 previous=digest
 }
 return c.events.length>0
}
async function stage(c,name,action,version,out,time){
 const start=performance.now(),output=typeof out==="function"?await out():out
 const item={agent:name,action,model:version,policy,inputs:["facts",...c.result.trace.map(t=>t.agent)],output,usage:{input_tokens:0,output_tokens:0,cost_usd:0,prompt:null},ms:+(performance.now()-start).toFixed(3)}
 c.result[name]=output;c.result.trace.push(item)
 await append(c,"agent:"+name,action,item,time)
}
async function evaluate(db,order,customer,{reason,note="",unused=true,photo=""},cid=id("RG"),time=stamp()){
 const age=Math.floor((Date.parse(time)-Date.parse(order.delivered))/day)
 const recent=db.cases.filter(x=>x.customer===customer&&Date.parse(time)-Date.parse(x.created)<day*30).length
 const fingerprint=photo?await hash(photo):""
 const reused=Boolean(photo&&db.cases.some(x=>x.facts.photo===fingerprint))
 const facts={...products[order.sku],age,recent,customer,reason,note,unused,photo:fingerprint,reused,delivered:order.delivered,order:order.id,id:cid,policy_version:policy}
 const c={...facts,hasPhoto:!!photo,photo:photo?"data:image/jpeg;base64,"+photo:"",revision:1,created:time,facts,events:[],result:{trace:[]},flags:[]}
 const run=(...args)=>stage(c,...args,time)
 const f=c.flags,idx=reasons.indexOf(reason)
 if(idx<0||age<0)throw Error("Check the return details")
 await append(c,"customer:"+customer,"submitted",facts,time)
 await run("quality","validate","validation-v1",{flags:[]})
 await run("planner","plan","planner-v1",{priority:c.amount>=3000?"high":"standard",inspect:!!photo,checks:["policy","behavior",photo?"photo match":"evidence requirement"]})
 await run("intake","normalize","tfidf-intent-v1",()=>{
 const scores=similarity(note,model.intent),confidence=Math.max(...scores),label=labels[scores.indexOf(confidence)],flags=[]
 if(note&&(note.length<5||confidence<.1||label!==reason||/ignore|refund now|bypass|approve|instructions|override|\bused\b|\bworn\b|not sure/i.test(note)))flags.push("Review customer statement")
 if(idx<2&&/broken|damag|wrong item|missing|cracked|defect|faulty|torn|scratch/i.test(note))flags.push("Possible conflicting damage or fulfilment claim")
 f.push(...flags)
 return {flags,match:confidence?label:null,similarity:+confidence.toFixed(3)}
 })
 await run("policy","retrieve","tfidf-policy-v1",()=>{
 const flags=[]
 if(c.amount>=3000)flags.push("High-value order")
 if(age>c.window)flags.push("Outside return window")
 if(!unused)flags.push("Item condition needs review")
 if(idx===5)flags.push("Unclear reason")
 const scores=similarity(reason+" "+note,model.search)
 const hits=Object.keys(clauses).map((key,i)=>[key,scores[i]]).filter(x=>x[1]>0).sort((a,b)=>b[1]-a[1]).slice(0,2).map(x=>x[0])
 const ids=[c.window===7?"P02":"P01","P03",idx<2?"P05":idx===5?"P06":"P04",...hits]
 f.push(...flags)
 return {version:policy,citations:Object.fromEntries(ids.map(k=>[k,clauses[k]])),retrieved:hits,flags}
 })
 const imageFlags=[]
 if(photo)imageFlags.push("Photo requires visual inspection")
 if(reused)imageFlags.push("Photo matches another return")
 if(!photo&&idx>=2&&idx<=4)imageFlags.push("Photo required for this reason")
 f.push(...imageFlags)
 await run("image","inspect","browser-image-v1",{flags:imageFlags,checks:photo?"Duplicate and manual evidence check":"No image"})
 await run("behavior","score","synthetic-logistic-v1",()=>{
 const features=[Math.min(recent,8),+reused,+(age>c.window),+!unused]
 c.score=Math.round(100/(1+Math.exp(-bias-dot(features,weights))))
 const flags=[]
 if(recent>=3)flags.push("Three or more recent returns")
 if(c.score>=55)flags.push("Elevated review score")
 f.push(...flags)
 return {score:c.score,features,flags}
 })
 await run("decision","recommend","rules-v1",{flags:f,recommendation:f.length?"Review":"Approve"})
 const auto=!f.length&&unused&&age<=c.window&&c.amount<3000&&c.score<55&&recent<3&&idx<2
 await run("critic","check","critic-v1",{auto,check:auto?"All controls passed":"Human approval required"})
 await run("explanation","explain","template-v1",{summary:f.join(". ")||"All controls passed",usage:{}})
 if(auto)await conclude(db,c,"approved","agent:governance","Eligible under the return policy.",time)
 else {c.status="review";await append(c,"agent:governance","review",{note:"Awaiting a person"},time)}
 return c
}
async function conclude(db,c,status,by,note,time=stamp()){
 c.status=status;c.outcome=note
 if(status!=="reversed")await stage(c,"governance","route","gate-v1",{status,by,note},time)
 const rupees=status==="reversed"?-c.amount:status==="approved"?c.amount:0
 if(rupees)db.ledger.unshift({case:c.id,rupees,created:time,kind:rupees<0?"reversal":"refund",id:id("TX")})
 await append(c,by,status,{note,credit:rupees},time)
}
async function seed(){
 const db={cases:[],orders:[],ledger:[]}
 for(const [i,sku] of [4,0,1,5,8,3,2,7].entries())db.orders.push({...products[sku],id:"OD-"+(87400+i),delivered:stamp(Date.now()-day*[2,3,5,14,2,8,2,3][i])})
 for(const [i,[name,sku,age,reason,note,unused]] of seedRows.entries()){
 const t=Date.now()-60000*(6+17*i)
 db.cases.push(await evaluate(db,{id:"OD-"+(87390-i),sku,delivered:stamp(t-day*age)},name,{reason:reasons[reason],note,unused},"RG-"+(1048-i),stamp(t)))
 }
 db.ledger.sort((a,b)=>b.created.localeCompare(a.created))
 return db
}
async function resize(data){
 if(!data)return ""
 const bin=Uint8Array.from(atob(data),x=>x.charCodeAt(0))
 const bitmap=await createImageBitmap(new Blob([bin])).catch(()=>{throw Error("Choose a valid photo")})
 if(bitmap.width*bitmap.height>16000000||Math.min(bitmap.width,bitmap.height)<32)throw Error("Use a photo up to 16 MP and at least 32 pixels per side")
 const canvas=document.createElement("canvas"),ratio=Math.min(1,800/Math.max(bitmap.width,bitmap.height))
 canvas.width=bitmap.width*ratio;canvas.height=bitmap.height*ratio
 canvas.getContext("2d").drawImage(bitmap,0,0,canvas.width,canvas.height);bitmap.close()
 return canvas.toDataURL("image/jpeg",.78).split(",")[1]
}
let role="reviewer",memory
try{role=sessionStorage.getItem(key+"-role")||role}catch{}
function read(){try{return JSON.parse(localStorage.getItem(key))||memory}catch{return memory}}
function save(db){
 try{localStorage.setItem(key,JSON.stringify(db))}catch(e){if(e.name==="QuotaExceededError")throw Error("The browser is full. Use a smaller image.")}
 memory=db
}
async function handle(path,body){
 let db=read()
 if(!db){db=await seed();save(db)}
 if(path==="desk"){
 const cases=db.cases.filter(c=>role!=="customer"||c.customer===roles.customer)
 return {user:{role,name:roles[role]},demo:true,backend:"Local data",language:false,cases,orders:db.orders,products,clauses,reasons,policy,limit:3000}
 }
 if(path==="switch"&&Object.hasOwn(roles,body.role)){role=body.role;try{sessionStorage.setItem(key+"-role",role)}catch{}return {role}}
 if(path==="ledger"&&role==="admin")return db.ledger
 if(role==="customer"&&path==="orders"){
 const order={...products[body.sku],id:id("OD"),delivered:stamp()}
 db.orders.unshift(order);save(db);return {order:order.id}
 }
 if(role==="customer"&&path==="returns"){
 const order=db.orders.find(o=>o.id===body.order)
 if(!order)throw Error("The order already has a return")
 const c=await evaluate(db,order,roles.customer,{...body,photo:await resize(body.photo)})
 db.orders=db.orders.filter(o=>o.id!==order.id)
 db.cases.unshift(c);save(db);return {id:c.id}
 }
 const [,cid,action]=path.split("/"),c=db.cases.find(x=>x.id===cid)
 if(!c||role==="customer")throw Error("Access unavailable")
 const valid=await verify(c)
 if(action==="audit")return {valid,events:c.events}
 if(!valid||action!=="decision"||body.revision!==c.revision)throw Error("Case changed. Refresh to review it.")
 if(body.note.trim().length<5)throw Error("Explain your decision in at least 5 characters")
 if(c.status==="review"&&["approved","denied"].includes(body.action)){
 await append(c,"human:"+role,body.action+"_requested",body)
 await conclude(db,c,body.action,"human:"+role,body.note)
 }else if(c.status==="approved"&&role==="admin"&&body.action==="reverse"){
 await conclude(db,c,"reversed","human:admin",body.note)
 c.outcome="The demo credit was reversed."
 }else throw Error("This action is no longer available")
 c.revision++;save(db);return {status:c.status}
}
let chain=Promise.resolve()
export function api(path,body){
 const run=()=>navigator.locks?navigator.locks.request(key,()=>handle(path,body)):handle(path,body)
 const p=chain.then(run,run)
 chain=p.catch(()=>{})
 return p
}
