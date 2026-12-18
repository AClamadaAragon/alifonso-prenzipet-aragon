const $=s=>document.querySelector(s);
const messages=$("#messages"),form=$("#form"),input=$("#message"),workerInput=$("#workerUrl");
let lastReply="",history=[];
const HISTORY_KEY="alifonso-static-history-v3", MEMORY_KEY="alifonso-local-memories-v1", DIARY_KEY="alifonso-local-diary-v1", WORKER_KEY="alifonso-worker-url-v1";
const readStore=key=>{try{return JSON.parse(localStorage.getItem(key)||"[]")}catch{return[]}};
const writeStore=(key,value)=>localStorage.setItem(key,JSON.stringify(value));
workerInput.value=localStorage.getItem(WORKER_KEY)||"https://alifonso-prenzipet-aragon.laclamadauesca.workers.dev";
history=readStore(HISTORY_KEY);
for(const m of history.slice(-40))bubble(m.content,m.role,false,m.citations||[]);
if(!history.length)bubble("¡Buenas! Soy Alifonso. ¿Qué aventura nos espera güei?","assistant",false);
const SYSTEM="Eres Alifonso prenzipet D'ARAGÓN. Personalidad alegre, cercana, educada, curiosa, inteligente y empática. Hablas castellano de España y aragonés altoaragonés; sigues la lengua del usuario, respetas variantes y no inventas formas. Distingues historia documentada de leyenda. No afirmes haber ejecutado acciones externas si no se han ejecutado. Para acciones externas, pide confirmación explícita. No solicites credenciales ni datos sensibles.";
function bubble(text,role,save=true,citations=[]){
 const el=document.createElement("article");el.className="bubble "+role;el.textContent=text;
 if(role==="assistant"&&citations.length){const src=document.createElement("div");src.className="sources";const heading=document.createElement("strong");heading.textContent="Fuentes consultadas";src.append(heading);for(const item of citations){const a=document.createElement("a");a.href=item.url;a.target="_blank";a.rel="noopener noreferrer";a.textContent=item.title||item.url;src.append(a)}el.append(src)}
 messages.append(el);messages.scrollTop=messages.scrollHeight;
 if(save){history.push({role,content:text,citations});history=history.slice(-80);writeStore(HISTORY_KEY,history)}
}
function status(t){$("#status").textContent=t}
function workerBase(){const v=workerInput.value.trim().replace(/\/+$/,"");if(!/^https:\/\/[a-z0-9.-]+(?::\d+)?$/i.test(v))throw new Error("Introduce la dirección HTTPS del backend de Alifonso.");localStorage.setItem(WORKER_KEY,v);return v}
async function request(path,options={}){const base=workerBase();const res=await fetch(base+path,{...options,credentials:"include",headers:{"Content-Type":"application/json",...(options.headers||{})}});let data={};try{data=await res.json()}catch{}if(!res.ok)throw new Error(data.error||("Error del servidor ("+res.status+")."));return data}
$("#checkConnection").onclick=async()=>{try{status("Comprobando la conexión con Alifonso…");const data=await request("/api/health");const ready=data.ready||{};const missing=Object.entries(ready).filter(([,value])=>!value).map(([key])=>key);status(missing.length?"Backend activo; configuración pendiente: "+missing.join(", ")+".":"Backend listo: acceso, IA y almacenamiento configurados.");}catch(err){status("No se pudo comprobar el backend: "+err.message)}};
$("#clear").onclick=()=>{if(confirm("¿Borrar todo el historial local de este dispositivo?")){history=[];localStorage.removeItem(HISTORY_KEY);messages.replaceChildren();bubble("¡Buenas! Soy Alifonso. ¿Qué aventura nos espera güei?","assistant",false)}};
async function listPersonalItems(kind){
 const local=readStore(kind==="memory"?MEMORY_KEY:DIARY_KEY);
 try{
  const remote=await request("/api/memory");
  const items=(remote.items||[]).filter(x=>x.kind===kind).map(x=>({id:x.id,title:x.title,content:x.content,body:x.content,created_at:x.created_at,remote:true}));
  const known=new Set(items.map(x=>x.id));
  return [...items,...local.filter(x=>!x.id||!known.has(x.id))];
 }catch{return local}
}
async function addPersonalItem(kind){
 const title=prompt(kind==="memory"?"Título breve del recuerdo:":"Título de la entrada del diario:");
 if(!title||!title.trim())return;
 const content=prompt(kind==="memory"?"¿Qué quieres que Alifonso recuerde?":"¿Qué quieres anotar en el Diario del príncipe?");
 if(!content||!content.trim())return;
 if(!confirm("¿Confirmas que quieres guardar este contenido "+(kind==="memory"?"en tus recuerdos":"en el Diario del príncipe")+"?"))return;
 const item={id:crypto.randomUUID(),title:title.trim(),content:content.trim(),body:content.trim(),created_at:new Date().toISOString()};
 try{
  const saved=await request("/api/memory",{method:"POST",body:JSON.stringify({kind,title:item.title,content:item.content,confirmed:true})});
  item.id=saved.id;item.remote=true;status("Guardado en la memoria privada de Alifonso.");
 }catch(err){
  const key=kind==="memory"?MEMORY_KEY:DIARY_KEY;const local=readStore(key);local.unshift(item);writeStore(key,local);
  status("Guardado solo en este dispositivo. La sincronización segura aún no está disponible ("+err.message+").");
 }
}
$("#memory").onclick=async()=>{const items=await listPersonalItems("memory");const text=items.length?items.map((x,i)=>(i+1)+". "+x.title+"\n"+(x.content||x.body||"")).join("\n\n"):"Todavía no hay recuerdos guardados.";alert(text+"\n\nPulsa Aceptar para añadir un recuerdo.");await addPersonalItem("memory")};
$("#diary").onclick=async()=>{const items=await listPersonalItems("diary");const text=items.length?items.map((x,i)=>(i+1)+". "+x.title+"\n"+(x.content||x.body||"")).join("\n\n"):"El Diario del príncipe todavía está vacío.";alert(text+"\n\nPulsa Aceptar para añadir una entrada.");await addPersonalItem("diary")};
$("#exportData").onclick=()=>{const data={memories:readStore(MEMORY_KEY),diary:readStore(DIARY_KEY),history};const blob=new Blob([JSON.stringify(data,null,2)],{type:"application/json"});const url=URL.createObjectURL(blob);const a=document.createElement("a");a.href=url;a.download="alifonso-datos-locales.json";a.click();URL.revokeObjectURL(url)};
form.addEventListener("submit",async e=>{
 e.preventDefault();const userText=input.value.trim();if(!userText)return;
 input.value="";bubble(userText,"user");const send=$("#send");send.disabled=true;status("Alifonso está pensando…");
 try{
  const lang=$("#language").value;
  const prior=history.slice(-24).map(m=>({role:m.role,content:m.content}));
  const result=await request("/api/agent",{method:"POST",body:JSON.stringify({input:prior,language:lang})});
  const output=result.output||[];
  const textOut=(result.output_text||output.filter(x=>x.type==="message").flatMap(x=>x.content||[]).filter(x=>x.type==="output_text").map(x=>x.text).join("\n")).trim();
  if(!textOut)throw new Error("El motor no ha devuelto una respuesta legible.");
  const citations=output.filter(x=>x.type==="message").flatMap(x=>x.content||[]).flatMap(x=>x.annotations||[]).filter(a=>a.type==="url_citation"&&a.url).map(a=>({title:a.title||a.url,url:a.url}));
  lastReply=textOut;bubble(textOut,"assistant",true,[...new Map(citations.map(x=>[x.url,x])).values()]);status("Conectado. Aquí estoy. / Aquí soi.");
 }catch(err){status("No se pudo conectar: "+err.message);bubble("No he podido llegar al motor de Alifonso. Comprueba que el backend esté desplegado y que la dirección HTTPS sea correcta. Si el acceso protegido no está configurado, tendrás que iniciar sesión en Cloudflare Access.","assistant",false)}
 finally{send.disabled=false;input.focus()}
});
workerInput.addEventListener("change",()=>{const v=workerInput.value.trim();if(v)localStorage.setItem(WORKER_KEY,v);else localStorage.removeItem(WORKER_KEY)});
$("#voice").onclick=()=>{if(!lastReply){status("Todavía no hay una respuesta para leer.");return}const voices=speechSynthesis.getVoices();const voice=voices.find(v=>/^es(-|_)/i.test(v.lang)&&/ES/i.test(v.lang))||voices.find(v=>/^es/i.test(v.lang));if(!voice){status("No hay una voz castellana disponible en el dispositivo.");return}const u=new SpeechSynthesisUtterance(lastReply);u.voice=voice;u.lang=voice.lang;u.rate=.95;speechSynthesis.cancel();speechSynthesis.speak(u)};
const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition;if(Recognition){$("#mic").onclick=()=>{if($("#language").value==="an"){status("El dictado altoaragonés no está validado. Escribe tu mensaje para conservar la lengua.");return}const r=new Recognition();r.lang="es-ES";r.onresult=e=>{input.value=e.results[0][0].transcript;input.focus()};r.onerror=()=>status("No se pudo usar el micrófono.");r.start();status("Te escucho…")}}else $("#mic").disabled=true;
let installPrompt;window.addEventListener("beforeinstallprompt",e=>{e.preventDefault();installPrompt=e;$("#install").hidden=false});$("#install").onclick=async()=>{if(installPrompt){installPrompt.prompt();await installPrompt.userChoice;installPrompt=null;$("#install").hidden=true}};
if("serviceWorker"in navigator)navigator.serviceWorker.register("./sw.js").catch(()=>{});
