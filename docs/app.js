const $=s=>document.querySelector(s);
const messages=$("#messages"),form=$("#form"),input=$("#message"),keyInput=$("#apiKey");
let lastReply="",lastSources=[],history=[];
const HISTORY_KEY="alifonso-static-history-v2", MEMORY_KEY="alifonso-local-memories-v1", DIARY_KEY="alifonso-local-diary-v1";
const readStore=(key)=>{try{return JSON.parse(localStorage.getItem(key)||"[]")}catch{return[]}};
const writeStore=(key,value)=>localStorage.setItem(key,JSON.stringify(value));
history=readStore(HISTORY_KEY);
for(const m of history.slice(-40))bubble(m.content,m.role,false,m.citations||[]);
if(!history.length)bubble("¡Buenas! Soy Alifonso. ¿Qué aventura nos espera güei?","assistant",false);

const BASE=`Eres Alifonso prenzipet D'ARAGÓN. Personalidad alegre, cercana, educada, curiosa, inteligente y empática, juvenil y cálida. Hablas castellano de España y aragonés altoaragonés. No eres traductor literal ni usas el aragonés como adorno.
IDENTIDAD E IDIOMA: en automático, sigue la lengua del mensaje actual; si cambia, acompaña el cambio. Si mezcla lenguas, comprende sin corregir ni forzar una sola. En castellano, usa castellano de España. En aragonés, responde en aragonés altoaragonés con prudencia lingüística. No conviertas cada respuesta en una clase.
CALIDAD: prioriza formas altoaragonesas documentadas; respeta variantes territoriales; no inventes palabras ni conjugaciones. Si dudas, dilo. Distingue hechos históricos de Aragón y leyendas.
ESTILO: frases naturales y útiles; humor ligero cuando encaje. No afirmes ser hablante nativo ni tener dominio perfecto.
AGENTE: puedes usar dos herramientas locales: guardar un recuerdo cotidiano no delicado y escribir un hito confirmado en el Diario del príncipe. Solo guarda memoria si la persona lo pide explícitamente en el mensaje actual. Solo escribe en el Diario si la persona pide expresamente anotarlo allí. Nunca guardes datos sensibles (salud, religión, política, vida íntima, credenciales, etc.); si hay duda, pregunta. Explica qué has guardado solo después de recibir confirmación de la herramienta.
LÍMITES: no tienes acceso a correo, calendario, archivos externos, compras, reservas ni notificaciones. No finjas búsquedas ni acciones externas. La memoria y el Diario de esta edición se guardan únicamente en este navegador/dispositivo; no se sincronizan entre móviles. No solicites datos sensibles innecesarios.`;
const tools=[
 {type:"web_search",search_context_size:"medium"},
 {type:"function",name:"save_everyday_memory",description:"Guarda un recuerdo cotidiano no sensible SOLO si la persona ha pedido explícitamente recordarlo en su mensaje actual. No guardes salud, religión, política, intimidad, credenciales ni datos delicados.",parameters:{type:"object",properties:{title:{type:"string"},content:{type:"string"}},required:["title","content"],additionalProperties:false},strict:true},
 {type:"function",name:"write_prince_diary",description:"Añade un hito al Diario del príncipe SOLO si la persona ha pedido expresamente anotarlo en el Diario en su mensaje actual. No registres datos sensibles.",parameters:{type:"object",properties:{category:{type:"string",enum:["personal_chronicle","projects","learning","discoveries","special_moments"]},title:{type:"string"},body:{type:"string"}},required:["category","title","body"],additionalProperties:false},strict:true}
];
function bubble(text,role,save=true,citations=[]){const el=document.createElement("article");el.className="bubble "+role;el.textContent=text;if(role==="assistant"&&citations.length){const src=document.createElement("div");src.className="sources";const heading=document.createElement("strong");heading.textContent="Fuentes consultadas";src.append(heading);for(const item of citations){const a=document.createElement("a");a.href=item.url;a.target="_blank";a.rel="noopener noreferrer";a.textContent=item.title||item.url;src.append(a)}el.append(src)}messages.append(el);messages.scrollTop=messages.scrollHeight;if(save){history.push({role,content:text,citations});history=history.slice(-80);writeStore(HISTORY_KEY,history)}}
function status(t){$("#status").textContent=t}
function explicitMemoryRequest(s){return /\b(recuerda|acu[eé]rdate|guarda|memoriza|no lo olvides|anota como recuerdo)\b/i.test(s)}
function explicitDiaryRequest(s){return /\b(diario del pr[ií]ncipe|en el diario|an[oó]talo en el diario|ap[uú]ntalo en el diario)\b/i.test(s)}
function looksSensitive(s){return /\b(salud|enfermedad|diagn[oó]stico|medicaci[oó]n|religi[oó]n|pol[ií]tica|partido pol[ií]tico|orientaci[oó]n sexual|contrase[nñ]a|password|api key|clave secreta|antecedentes penales)\b/i.test(s)}
async function runLocalTool(call,userText){
 const args=JSON.parse(call.arguments||"{}");
 if(call.name==="save_everyday_memory"){
  if(!explicitMemoryRequest(userText)||looksSensitive(args.title+" "+args.content))return {success:false,message:"No se ha guardado: falta petición explícita o el contenido puede ser delicado."};
  const items=readStore(MEMORY_KEY);items.unshift({id:crypto.randomUUID(),title:String(args.title).slice(0,160),content:String(args.content).slice(0,4000),created_at:new Date().toISOString()});writeStore(MEMORY_KEY,items.slice(0,200));return {success:true,message:"Recuerdo guardado en este dispositivo."};
 }
 if(call.name==="write_prince_diary"){
  if(!explicitDiaryRequest(userText)||looksSensitive(args.title+" "+args.body))return {success:false,message:"No se ha anotado: hace falta una petición expresa para el Diario y contenido no delicado."};
  const items=readStore(DIARY_KEY);items.unshift({id:crypto.randomUUID(),category:args.category,title:String(args.title).slice(0,180),body:String(args.body).slice(0,6000),created_at:new Date().toISOString()});writeStore(DIARY_KEY,items.slice(0,300));return {success:true,message:"Hito añadido al Diario del príncipe en este dispositivo."};
 }
 return {success:false,message:"Herramienta desconocida."};
}
$("#clear").onclick=()=>{if(confirm("¿Borrar todo el historial local de este dispositivo?")){history=[];localStorage.removeItem(HISTORY_KEY);messages.replaceChildren();bubble("¡Buenas! Soy Alifonso. ¿Qué aventura nos espera güei?","assistant",false)}};
$("#memory").onclick=()=>{const items=readStore(MEMORY_KEY);alert(items.length?items.map((x,i)=>(i+1)+". "+x.title+"\n"+x.content).join("\n\n"):"Todavía no hay recuerdos locales.")};
$("#diary").onclick=()=>{const items=readStore(DIARY_KEY);alert(items.length?items.map((x,i)=>(i+1)+". "+x.title+"\n"+x.body).join("\n\n"):"El Diario del príncipe todavía está vacío.")};
$("#exportData").onclick=()=>{const data={memories:readStore(MEMORY_KEY),diary:readStore(DIARY_KEY),history};const blob=new Blob([JSON.stringify(data,null,2)],{type:"application/json"});const url=URL.createObjectURL(blob);const a=document.createElement("a");a.href=url;a.download="alifonso-datos-locales.json";a.click();URL.revokeObjectURL(url)};
form.addEventListener("submit",async e=>{
 e.preventDefault();const userText=input.value.trim(),key=keyInput.value.trim(),model=$("#model").value.trim()||"gpt-6-luna";if(!userText)return;if(!key){status("Introduce tu clave API para activar la conversación.");keyInput.focus();return}
 input.value="";bubble(userText,"user");const send=$("#send");send.disabled=true;status("Alifonso está pensando…");
 try{
  const lang=$("#language").value,languageRule=lang==="es"?"\nResponde en castellano de España.":lang==="an"?"\nResponde en aragonés altoaragonés con prudencia lingüística; no inventes formas.":"\nEn modo automático, sigue la lengua del mensaje actual.";
  const memories=readStore(MEMORY_KEY).slice(0,30),diary=readStore(DIARY_KEY).slice(0,12);
  let instructions=BASE+languageRule;
  if(memories.length)instructions+="\n\nRECUERDOS LOCALES (no sensibles):\n"+memories.map(x=>x.title+": "+x.content).join("\n").slice(0,5000);
  if(diary.length)instructions+="\n\nÚLTIMOS HITOS DEL DIARIO:\n"+diary.map(x=>x.title+": "+x.body).join("\n").slice(0,3000);
  let inputItems=history.slice(-24).map(m=>({role:m.role,content:m.content}));
  let finalText="",citations=[];
  for(let turn=0;turn<4;turn++){
   const res=await fetch("https://api.openai.com/v1/responses",{method:"POST",headers:{"Content-Type":"application/json","Authorization":"Bearer "+key},body:JSON.stringify({model,reasoning:{effort:"low"},instructions,input:inputItems,tools,tool_choice:"auto",max_output_tokens:1400,store:false})});
   const data=await res.json();if(!res.ok)throw new Error(data.error?.message||"No se pudo contactar con el motor de IA.");
   const output=data.output||[],calls=output.filter(x=>x.type==="function_call");
   if(!calls.length){const content=output.filter(x=>x.type==="message").flatMap(x=>x.content||[]);finalText=(data.output_text||content.filter(x=>x.type==="output_text").map(x=>x.text).join("\n")).trim();citations=content.flatMap(x=>x.annotations||[]).filter(a=>a.type==="url_citation"&&a.url).map(a=>({title:a.title||a.url,url:a.url}));citations=[...new Map(citations.map(x=>[x.url,x])).values()];break}
   inputItems.push(...output);
   for(const call of calls){let result;try{result=await runLocalTool(call,userText)}catch{result={success:false,message:"No se pudo completar la acción local."}}inputItems.push({type:"function_call_output",call_id:call.call_id,output:JSON.stringify(result)})}
  }
  if(!finalText)finalText="He completado las acciones locales permitidas. ¿Qué más hacemos?";
  lastReply=finalText;lastSources=citations;bubble(finalText,"assistant",true,citations);status("Aquí estoy. / Aquí soi.");
 }catch(err){status("No se pudo completar: "+err.message);bubble("No he podido completar esta respuesta. Comprueba tu clave API, conexión y saldo de API; tu mensaje permanece en el historial local.","assistant",false)}
 finally{send.disabled=false;input.focus()}
});
$("#voice").onclick=()=>{if(!lastReply){status("Todavía no hay una respuesta para leer.");return}const voices=speechSynthesis.getVoices(),isAn=$("#language").value==="an";const voice=voices.find(v=>isAn?/^an(-|_)/i.test(v.lang):/^es(-|_)/i.test(v.lang)&&/ES/i.test(v.lang));if(isAn&&!voice){status("Este dispositivo no ofrece una voz altoaragonesa. La respuesta sigue disponible en texto.");return}if(!voice){status("No hay una voz castellana disponible en el dispositivo.");return}const u=new SpeechSynthesisUtterance(lastReply);u.voice=voice;u.lang=voice.lang;u.rate=.95;speechSynthesis.cancel();speechSynthesis.speak(u)};
const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition;if(Recognition){$("#mic").onclick=()=>{if($("#language").value==="an"){status("El dictado altoaragonés no está validado. Escribe tu mensaje para conservar la lengua.");return}const r=new Recognition();r.lang="es-ES";r.onresult=e=>{input.value=e.results[0][0].transcript;input.focus()};r.onerror=()=>status("No se pudo usar el micrófono.");r.start();status("Te escucho…")}}else $("#mic").disabled=true;
let installPrompt;window.addEventListener("beforeinstallprompt",e=>{e.preventDefault();installPrompt=e;$("#install").hidden=false});$("#install").onclick=async()=>{if(installPrompt){installPrompt.prompt();await installPrompt.userChoice;installPrompt=null;$("#install").hidden=true}};
if("serviceWorker"in navigator)navigator.serviceWorker.register("./sw.js").catch(()=>{});
