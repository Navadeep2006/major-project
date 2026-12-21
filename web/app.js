const $=id=>document.getElementById(id)
let pct=40,summary='',exportText=''
function add(parent,tag,text,cls='',click){
 const node=document.createElement(tag)
 node.textContent=text
 node.className=cls
 if(click) node.onclick=click
 parent.append(node)
 return node
}
async function request(url,data){
 const r=await cloudFetch(url,data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{})
 const body=await r.json()
 if(!r.ok)throw Error(body.error||'Unable to process request.')
 return body
}
function count(){
 const t=$('article').value.trim()
 $('count').textContent=(t?t.split(/\s+/).length:0)+' words'
 const n=t?t.split(/\s+/).length:0
 $('clear').disabled=!n
 $('estimate').textContent=n?'About '+Math.max(1,Math.round(n*pct/100))+' words · length varies by sentence':'Paste text or try an example to start'
 $('error').textContent=''
}
count()
$('filter').oninput=()=>{
 const q=$('filter').value.trim().toLowerCase()
 const items=Array.from($('terms').children)
 items.forEach(item=>item.hidden=!item.textContent.toLowerCase().includes(q))
 $('empty').hidden=items.some(item=>!item.hidden)
}
function fill(text,ref='',origin=''){
 $('article').value=text
 $('ref').value=ref
 $('origin').textContent=origin
 $('extra').open=false
 count()
}
$('article').oninput=()=>{
 if($('origin').textContent){$('origin').textContent='';$('ref').value=''}
 count()
}
$('clear').onclick=()=>fill('')
$('demo').onclick=async()=>{
 try{const d=await request('/example');fill(d.text,d.ref,'Cochrane · CD001290 · reference loaded')}
 catch(e){$('error').textContent=e.message}
}
$('file').onchange=async e=>{
 const file=e.target.files[0]
 if(!file)return
 e.target.value=''
 try{
 if(file.size>120000||!file.name.toLowerCase().endsWith('.txt'))throw Error('Choose a UTF-8 .txt file up to 30,000 characters.')
 const t=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer())
 if(t.length>30000)throw Error('The article exceeds 30,000 characters.')
 fill(t)
 }catch(err){$('error').textContent=err.message}
}
document.querySelectorAll('[data-p]').forEach(b=>b.onclick=()=>{
 const prev=document.querySelector('.choices [aria-pressed=true]')
 if(prev){prev.classList.remove('active');prev.setAttribute('aria-pressed','false')}
 b.classList.add('active');b.setAttribute('aria-pressed','true');pct=Number(b.dataset.p);count()
})
$('run').onclick=async()=>{
 if(!$('article').value.trim()){$('article').focus();$('error').textContent='Enter article text or try an example.';return}
 const b=$('run'),old=b.textContent
 b.disabled=true;b.textContent='Reading article…'
 $('error').textContent=''
 $('input').inert=true
 try{
 const d=await request('/analyze',{text:$('article').value,ref:$('ref').value,pct})
 render(d)
 $('output').hidden=false;$('input').hidden=true;$('reader').scrollTo({top:0,behavior:'instant'})
 }catch(e){$('error').textContent=e.message}
 finally{b.disabled=false;b.textContent=old;$('input').inert=false}
}
$('back').onclick=()=>{$('output').hidden=true;$('input').hidden=false;$('reader').scrollTo({top:0,behavior:'instant'})}
$('copy').onclick=async()=>{
 try{await navigator.clipboard.writeText(summary);$('copy').textContent='Copied ✓'}
 catch{$('copy').textContent='Use download'}
 setTimeout(()=>$('copy').textContent='Copy summary',1600)
}
$('save').onclick=()=>{
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob([exportText],{type:'text/plain'}))
 a.download='Lens-summary.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
$('close').onclick=()=>$('dialog').close()
function openBox(title){
 $('heading').textContent=title
 $('body').replaceChildren()
 $('dialog').showModal()
 return $('body')
}
function termBox(t){
 const body=openBox(t.term)
 add(body,'b',t.title)
 add(body,'p',t.info||'Detected by SciSpaCy. No definition is available in the local glossary.','')
 if(t.info)add(body,'p',t.support===null?'External explanation · not verified in the article.':'Explanation found in sentence '+(t.support+1),t.support===null?'warn':'')
 if(t.url){
 const a=add(body,'a','Read on MedlinePlus.gov ↗')
 a.href=t.url;a.target='_blank';a.rel='noreferrer'
 }else if(t.info)add(body,'small','Local glossary')
}
function inspect(source,i){
 const body=openBox('Source sentence '+(i+1))
 for(let j=Math.max(i-1,0);j<=Math.min(i+1,source.length-1);j++){
 add(body,j===i?'b':'p',source[j],j===i?'':'help')
 }
 add(body,'p','Edit the sentence below to check a claim against the original.')
 const field=add(body,'textarea',source[i])
 field.setAttribute('aria-label','Claim')
 add(body,'button','Check wording','primary',async()=>{
 try{
 const r=await request('/check',{source:source[i],claim:field.value})
 status.className=r.exact?'':'warn'
 status.textContent=r.exact?'Exact source match.':'No exact match. Review the wording in context.'
 for(const [key,[a,b]] of Object.entries(r.changes)){
 add(status,'span',' '+key+' changed ('+(a.join(', ')||'none')+' → '+(b.join(', ')||'none')+').')
 }
 }catch(e){status.textContent=e.message}
 })
 const status=add(body,'p','Exact source match.')
 field.oninput=()=>{status.className='';status.textContent='Check the edited claim.'}
}
function render(d){
 const {source,ids,terms,spans,counts,ease,rouge,checks}=d
 $('filter').value='';$('empty').hidden=true
 const lines=ids.map(i=>source[i])
 summary=lines.join('\n\n')
 const draft=$('draft'),report=$('report')
 draft.value=summary
 report.replaceChildren()
 draft.oninput=()=>report.replaceChildren()
 $('audit').onclick=async()=>{
   const value=draft.value
   report.textContent='Checking…'
   try{
     const {results}=await request('/audit',{text:originalText,draft:value})
     if(value!==draft.value || $('audit').onclick!==handler)return
     report.replaceChildren()
     const n=results.filter(r=>r.exact).length
     add(report,'h3',n+'/'+results.length+' exact matches · '+(results.length-n)+' to review')
     results.forEach(r=>{
       const row=add(report,'div','','line')
       add(row,'b',r.exact?'Exact match':r.index===null?'No close source found':'Unverified · similar wording',r.exact?'':'warn')
       add(row,'p',r.claim)
       if(r.index===null)return
       add(row,'button','Source S'+(r.index+1)+' ↗','num',()=>inspect(source,r.index))
       if(!r.exact)add(row,'p',source[r.index],'help')
       for(const [key,[a,b]] of Object.entries(r.changes))
         add(row,'p',key+' · source '+(a.join(', ')||'none')+' → draft '+(b.join(', ')||'none'),'warn')
     })
   }catch(e){report.textContent=e.message}
 }
 const handler=$('audit').onclick,originalText=$('article').value
 $('stats').textContent=counts[0]+' → '+counts[1]+' words  ·  '+Math.round(100*counts[1]/counts[0])+'% retained  ·  '+terms.length+' terms'
 $('matches').textContent=checks.filter(c=>c.exact).length+'/'+lines.length+' exact matches'
 $('lines').replaceChildren();$('terms').replaceChildren()
 lines.forEach((line,j)=>{
 const p=add($('lines'),'div','','line')
 add(p,'button','S'+(ids[j]+1)+' ↗','num',()=>inspect(source,ids[j]))
 let pos=0
 for(const [a,b,id] of spans[j]){
 p.append(line.slice(pos,a))
 const mark=add(p,'button',line.slice(a,b),'mark',()=>termBox(terms[id]))
 mark.title=terms[id].info||terms[id].title
 pos=b
 }
 p.append(line.slice(pos))
 if(!checks[j].exact)add(p,'p','Unverified wording · review source','warn')
 })
 if(!terms.length)add($('terms'),'p','No medical terms recognized in these sentences.')
 terms.forEach(t=>{
 const b=add($('terms'),'button',t.term+' ↗','term',()=>termBox(t))
 add(b,'span',t.info?t.title+' · '+(t.url?'MedlinePlus.gov':'Glossary'):t.title+' · no definition')
 if(t.info){
   add(b,'span',t.info)
   add(b,'span',t.support===null?'Outside the article · unverified':'Definition text in S'+(t.support+1))
 }
 })
 $('full').textContent=source.map((s,i)=>(i+1)+'. '+s).join('\n\n')
 $('metrics').textContent='Estimated Flesch Reading Ease (higher is easier)\nArticle '+ease[0]+'  ·  Summary '+ease[1]+'\n\n'+(rouge?'ROUGE-1 F1  '+rouge[0].toFixed(4)+'  ·  ROUGE-L F1  '+rouge[1].toFixed(4):'Add a reference summary to calculate ROUGE.')+'\n\nExact matches check wording, including numbers, units, negation and uncertainty. They cannot establish medical accuracy or rule out missing context.'
 $('metrics').textContent+='\n\nALBERT extractive summary · '+$('matches').textContent+
 '\nDefinition text found in article: '+terms.filter(t=>t.support!==null).length+' of '+terms.filter(t=>t.info).length+' available explanations.'+
 '\n\nPatel et al. (2022) reported ROUGE-1 0.3789 and ROUGE-L 0.2084. Dataset, references and scoring settings have not been confirmed to match, so no direct comparison is made.'
 document.querySelectorAll('#output details').forEach(e=>e.open=false)
 exportText='Lens | Article summary\n\n'+lines.map((s,j)=>'[S'+(ids[j]+1)+'] '+s).join('\n\n')+'\n\nTerm guide · external context\n'+terms.map(t=>t.term+' — '+(t.info||'No definition available')+' '+(t.url||'')).join('\n\n')+'\n\n'+$('metrics').textContent+'\n\nSource\n'+$('full').textContent
}

let scanJob=0
function resetScan(){
 clearPatientReport()
 scanJob++
 $('regions').hidden=true
 $('regions').open=false
 $('crops').replaceChildren()
 $('review').hidden=true
 $('feedback').textContent=''
 $('preview').removeAttribute('src')
 $('preview').className=''
 $('transcript').value=''
 $('verified').checked=false
 $('append').disabled=true
 $('extract').disabled=false
}
$('scanOpen').onclick=()=>$('scanner').showModal()
$('dismiss').onclick=()=>$('scanner').close()
$('scanner').onclose=()=>{resetScan();$('photo').value='';$('page').value=1}
for(const id of ['photo','page','mode'])$(id).oninput=()=>{resetScan();if(id==='photo')$('page').value=1}
$('preview').onclick=()=>$('preview').classList.toggle('zoom')
$('extract').onclick=async()=>{
 resetScan()
 const job=scanJob,file=$('photo').files[0],msg=$('feedback')
 if(!file||file.size>15728640)return msg.textContent='Choose a report up to 15 MB.'
 $('extract').disabled=true
 const whole=$('mode').value==='rx'
 msg.textContent=whole?'Finding lines and reading handwriting. This may take a few minutes…':'Reading report…'
 try{
 const r=await cloudFetch('/scan',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Mode':$('mode').value,'X-Page':$('page').value||1},body:file})
 const d=await r.json()
 if(job!==scanJob)return
 if(!r.ok)throw Error(d.error||'Scan failed.')
 $('preview').src='data:image/jpeg;base64,'+d.preview
 if(whole && d.regions.length){
   await $('preview').decode()
   if(job!==scanJob)return
   const guesses=d.text.split('\n')
   d.regions.forEach(([x,y,r,b],i)=>{
     const row=add($('crops'),'div','')
     const canvas=add(row,'canvas','')
     canvas.width=r-x
     canvas.height=b-y
     canvas.getContext('2d').drawImage($('preview'),x,y,r-x,b-y,0,0,r-x,b-y)
     add(row,'span',(i+1)+' · '+guesses[i])
   })
   $('regions').hidden=false
 }
 $('transcript').value=d.text
 $('review').hidden=false
 if(whole){
   msg.textContent=d.regions.length?d.regions.length+' lines detected · Unverified suggestions. Check the full page for missed lines and incorrect readings.':'No lines detected. Try a clearer, upright photo.'
   return
 }
 msg.textContent=d.pages+' page(s) · '+(!d.text?'No text detected. Try a clearer photo.':$('mode').value==='hand'?'Unverified handwriting suggestion.':d.uncertain.length?'Low confidence: '+d.uncertain.join(' · '):'Check all extracted text.')
 }catch(e){if(job===scanJob)msg.textContent=e.message}
 finally{if(job===scanJob)$('extract').disabled=false}
}
$('transcript').oninput=()=>{clearPatientReport();$('verified').checked=false;$('append').disabled=true}
$('verified').onchange=()=>{clearPatientReport();$('patient').disabled=$('append').disabled=!$('verified').checked||!$('transcript').value.trim()}
$('append').onclick=()=>{
 const text=[$('article').value,$('transcript').value.trim()].filter(Boolean).join('\n\n')
 if(text.length>30000)return $('feedback').textContent='Combined text exceeds 30,000 characters.'
 fill(text)
 $('scanner').close()
 $('article').focus()
}

$('home').onclick=()=>{
 if(!$('output').hidden)$('back').click()
 $('article').focus({preventScroll:true})
 $('article').scrollIntoView({block:'center'})
}
$('guide').onclick=()=>{
 const body=openBox('How Lens works')
 for(const [title,copy] of [
 ['1   Bring in your text','Paste English text, import a text file or scan a photo or PDF. For a prescription, choose Whole prescription and review every detected line before adding it.'],
 ['2   Choose a length','Lens selects sentences from the original article. Brief, Balanced and Detailed control the approximate amount retained.'],
 ['3   Check the source','Select a sentence number to read the original context or a highlighted term to see its explanation. Use the draft checker to compare your own wording.']
 ]){add(body,'h3',title);add(body,'p',copy)}
 add(body,'p','OCR and summaries can miss or misread details. Confirm unclear prescriptions with a pharmacist or prescriber.','warn')
}

// Project a double helix onto a canvas, painting the farthest atoms first.
function helix(canvas){
 const ctx=canvas.getContext('2d')
 if(!ctx)return
 const reduce=matchMedia('(prefers-reduced-motion: reduce)')
 let w,h,frame,phase=0,target=0,tilt=0,goal=0
 function paint(){
   frame=0
   if(!w||!h||document.hidden||$('input').hidden)return
   phase+=(target-phase)*.12
   tilt+=(goal-tilt)*.12
   ctx.clearRect(0,0,w,h)
   const scale=Math.min(w/550,h/340)
   ctx.save()
   ctx.translate(w*.52,h*.48)
   ctx.scale(scale,scale)
   ctx.rotate(-.56+tilt)
   const parts=[]
   function point(i,side){
     const angle=i*.108+phase
     const z=side*84*Math.sin(angle)
     const k=790/(790-z)
     return {x:i*6*k,y:side*84*Math.cos(angle)*k,z,k}
   }
   function bond(a,b,width,color){
     parts.push({z:(a.z+b.z)/2-5,draw(){
       ctx.strokeStyle=color
       ctx.lineWidth=width*a.k
       ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.lineTo(b.x,b.y);ctx.stroke()
     }})
   }
   for(let i=-68;i<=68;i++){
     const a=point(i,1),b=point(i,-1)
     if(i%3===0){
       const mid={x:(a.x+b.x)/2,y:(a.y+b.y)/2,z:0,k:1}
       for(const p of [a,b]){
         bond(p,mid,6,p===a?'#35b8b8':'#568ad0')
         bond(p,mid,2,'#bfffff99')
       }
     }
     for(const p of [a,b]){
       bond(p,point(i+1,p===a?1:-1),9,p===a?'#169d9d':'#386ea5')
       parts.push({z:p.z,draw(){
         const r=8*p.k
         const g=ctx.createRadialGradient(p.x-r*.35,p.y-r*.4,0,p.x,p.y,r)
         g.addColorStop(0,'#ffffff')
         g.addColorStop(.36,p===a?'#65ffed':'#99dfff')
         g.addColorStop(.8,p===a?'#0da7a5':'#3e83c9')
         g.addColorStop(1,'#16476a')
         ctx.fillStyle=g;ctx.beginPath();ctx.arc(p.x,p.y,r,0,7);ctx.fill()
       }})
     }
   }
   for(const item of parts.sort((a,b)=>a.z-b.z)){
     ctx.globalAlpha=.76+item.z*.0028
     item.draw()
   }
   ctx.restore()
   for(let i=1;i<145;i++){
     ctx.fillStyle='rgba(139,237,255,'+(.26+.21*Math.sin(i))+')'
     ctx.beginPath();ctx.arc((i*193.71+phase*i*.1+w)%w,(i*i*31.4)%h,i%9===0?2.4:1,0,7);ctx.fill()
   }
   if(Math.abs(target-phase)+Math.abs(goal-tilt)>.002)queue()
 }
 function queue(){if(!frame)frame=requestAnimationFrame(paint)}
 new ResizeObserver(()=>{
   w=canvas.clientWidth;h=canvas.clientHeight
   const d=Math.min(devicePixelRatio,2)
   canvas.width=w*d;canvas.height=h*d;ctx.setTransform(d,0,0,d,0,0);queue()
 }).observe(canvas)
 canvas.parentElement.onpointermove=e=>{
   if(reduce.matches||e.pointerType==='touch')return
   const rect=canvas.getBoundingClientRect()
   target=((e.clientX-rect.left)/w-.5)*1.5
   goal=((e.clientY-rect.top)/h-.5)*.28
   queue()
 }
 canvas.parentElement.onpointerleave=()=>{target=goal=0;queue()}
 document.addEventListener('visibilitychange',queue)
}
helix($('dna'))

if(!['127.0.0.1','localhost','[::1]'].includes(location.hostname)){
 document.querySelector('.bar small').textContent='Public demo'
 document.querySelector('.heroText p').textContent='Summarize articles and scan sample reports. Text and files go to a remote server. Use synthetic examples only. Never submit personal medical information.'
 document.querySelector('#scanner p').prepend('Public demo • Files go to a remote server. Only use synthetic samples. ')
}


function clearPatientReport(){
 $('patient').disabled=true
 $('patientView').hidden=true
 $('patientBody').replaceChildren()
}

// Only accept a complete row with one unit and an explicit two-sided range.
function labComparison(line){
 const row=line.match(/^([A-Za-z][A-Za-z ()/-]{1,65}?)\s*:?\s+(\d{1,8}(?:\.\d{1,7})?)\s*(mg\/dL|mmol\/L|g\/dL|g\/L|%|U\/L|mEq\/L|ng\/mL|µg\/dL|pg\/mL)\s+(?:\(([^()]+)\)|\[([^\[\]]+)\]|(.+))$/i)
 if(!row)return null
 const range=(row[4]||row[5]||row[6]).match(/^\s*(\d{1,8}(?:\.\d{1,7})?)\s*[-–—]\s*(\d{1,8}(?:\.\d{1,7})?)\s*$/)
 if(!range||Number(range[1])>=Number(range[2]))return null
 const value=Number(row[2])
 const position=value<Number(range[1])?'Below':value>Number(range[2])?'Above':'Within'
 return position+' the printed range of '+range[1]+' to '+range[2]+' '+row[3]
}

$('patient').onclick=()=>{
 if(!$('verified').checked)return
 const body=$('patientBody'),printed=$('mode').value==='print'
 body.replaceChildren()
 const lines=$('transcript').value.split(/\r?\n/).map(s=>s.trim()).filter(Boolean)
 add(body,'h3',printed?'Lab and document review':'Handwriting review')
 add(body,'p','Based on your checked transcription of this page. This is not a diagnosis or a verified prescription.')
 let compared=0,unclear=0
 const overview=add(body,'p','')
 lines.forEach((line,i)=>{
   const result=printed && labComparison(line)
   const unknown=/\?|�|\b(unclear|illegible|unreadable)\b/i.test(line)
   if(unknown)unclear++
   if(result)compared++
   const item=add(body,'div','','finding')
   add(item,'b',(i+1)+'. '+line)
   add(item,'p',unknown?'Unclear text. Ask the issuing clinic for clarification.':result|| (printed?'No reliable range comparison for this line.':'Transcription only. Verify with the prescriber or pharmacist.'),unknown?'warn':'')
 })
 overview.textContent=lines.length+' transcribed lines · '+unclear+' marked unclear'+(printed?' · '+compared+' compared with printed ranges':'')
 add(body,'h3','Questions for your care team')
 add(body,'p',printed?'Which results need follow-up? Do the listed ranges apply to me? A result inside or outside a range alone cannot establish a diagnosis.':'Can you confirm the exact medicine, strength, amount, timing and duration in writing? Do not use this transcription to decide what to take.')
 $('patientView').hidden=false
 $('patientView').scrollIntoView({block:'start'})
}
$('downloadPatient').onclick=()=>{
 const link=document.createElement('a')
 link.href=URL.createObjectURL(new Blob(['Lens patient report\n\n'+$('patientBody').innerText],{type:'text/plain;charset=utf-8'}))
 link.download='Lens-patient-report.txt'
 link.click()
 setTimeout(()=>URL.revokeObjectURL(link.href),1000)
}
