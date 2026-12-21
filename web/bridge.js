const sendCloud=(type,fields)=>parent.postMessage({isStreamlitMessage:true,type:'streamlit:'+type,...fields},'*')
const pending=new Map()
function resizeCloud(){sendCloud('setFrameHeight',{height:Math.ceil(document.body.getBoundingClientRect().height)+20})}
addEventListener('message',event=>{
 if(event.source!==parent||event.data.type!=='streamlit:render')return
 const reply=event.data.args.reply
 if(reply&&pending.has(reply.id)){
   pending.get(reply.id)({ok:!reply.data.error,json:async()=>reply.data})
   pending.delete(reply.id)
 }
 resizeCloud()
})
async function cloudFetch(path,opts={}){
 const id=crypto.randomUUID()
 const msg={id,path,body:null}
 if(path==='/scan'){
   msg.mode=opts.headers['X-Mode']
   msg.page=opts.headers['X-Page']
   msg.body=await new Promise((resolve,reject)=>{
     const reader=new FileReader()
     reader.onload=()=>resolve(reader.result.split(',')[1])
     reader.onerror=reject
     reader.readAsDataURL(opts.body)
   })
 }else if(opts.body)msg.body=JSON.parse(opts.body)
 return new Promise(resolve=>{
   pending.set(id,resolve)
   sendCloud('setComponentValue',{value:msg,dataType:'json'})
 })
}
sendCloud('componentReady',{apiVersion:1})
new ResizeObserver(resizeCloud).observe(document.body)
