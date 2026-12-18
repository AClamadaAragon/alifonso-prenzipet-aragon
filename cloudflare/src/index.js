const cors = (origin) => ({
  "Access-Control-Allow-Origin": origin,
  "Access-Control-Allow-Methods": "GET,POST,DELETE,OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type,Cf-Access-Jwt-Assertion",
  "Vary": "Origin",
  "Access-Control-Allow-Credentials": "true"
});
function json(data,status=200,headers={}) {
  return new Response(JSON.stringify(data),{status,headers:{"Content-Type":"application/json; charset=utf-8",...headers}});
}
async function accessClaims(request,env) {
  const token=request.headers.get("Cf-Access-Jwt-Assertion");
  if(!token || !env.ACCESS_TEAM_DOMAIN || !env.ACCESS_AUD) throw new Error("AUTH_REQUIRED");
  const parts=token.split(".");
  if(parts.length!==3) throw new Error("BAD_TOKEN");
  const decode=s=>JSON.parse(atob(s.replace(/-/g,"+").replace(/_/g,"/")));
  const header=decode(parts[0]),claims=decode(parts[1]);
  if(header.alg!=="RS256" || claims.iss!==`https://${env.ACCESS_TEAM_DOMAIN}.cloudflareaccess.com` ||
     !Array.isArray(claims.aud) || !claims.aud.includes(env.ACCESS_AUD) ||
     claims.exp*1000<Date.now() || (claims.nbf && claims.nbf*1000>Date.now()) || typeof claims.sub!=="string" || claims.sub.length>255) throw new Error("BAD_TOKEN");
  const jwksUrl=`https://${env.ACCESS_TEAM_DOMAIN}.cloudflareaccess.com/cdn-cgi/access/certs`;
  const jwks=await fetch(jwksUrl).then(r=>r.json());
  const jwk=jwks.keys.find(k=>k.kid===header.kid);
  if(!jwk) throw new Error("BAD_SIGNATURE");
  const key=await crypto.subtle.importKey("jwk",jwk,{name:"RSASSA-PKCS1-v1_5",hash:"SHA-256"},false,["verify"]);
  const data=new TextEncoder().encode(parts[0]+"."+parts[1]);
  const sig=Uint8Array.from(atob(parts[2].replace(/-/g,"+").replace(/_/g,"/")),c=>c.charCodeAt(0));
  if(!await crypto.subtle.verify("RSASSA-PKCS1-v1_5",key,sig,data)) throw new Error("BAD_SIGNATURE");
  return claims.sub;
}
const SYSTEM=`Eres Alifonso prenzipet D'ARAGÓN. Personalidad alegre, cercana, educada, curiosa, inteligente y empática. Hablas castellano de España y aragonés altoaragonés; sigues la lengua del usuario, respetas variantes y no inventas formas. Distingues historia documentada de leyenda. No afirmes haber ejecutado acciones externas si no se han ejecutado. Para acciones externas, pide confirmación explícita antes de ejecutarlas. No solicites credenciales ni datos sensibles.`;
export default {
 async fetch(request,env) {
  const origin=request.headers.get("Origin")||"";
  const url=new URL(request.url);
  // Same-origin PWA/API requests are preferred so Access cookies are first-party.
  // Cross-origin requests are accepted only from the explicitly configured app origin.
  const allowed=!origin || origin===url.origin || origin===env.APP_ORIGIN;
  if(request.method==="OPTIONS") return new Response(null,{status:204,headers:cors(allowed?(origin||url.origin):"null")});
  if(!allowed) return json({error:"Origin not allowed"},403);
  const headers=origin?cors(origin):{};
  if(url.pathname==="/api/health" && request.method==="GET") return json({ok:true,service:"alifonso-worker",ready:{access:!!(env.ACCESS_TEAM_DOMAIN&&env.ACCESS_AUD),openai:!!env.OPENAI_API_KEY,model:!!env.OPENAI_MODEL,d1:!!env.DB}},200,headers);
  let user;
  try { user=await accessClaims(request,env); }
  catch(e) { return json({error:e.message==="AUTH_REQUIRED"?"Authentication required":"Invalid access token"},401,headers); }
  if((url.pathname==="/api/memory") && !env.DB) return json({error:"Persistent storage is not configured yet"},503,headers);
  if(url.pathname==="/api/memory" && request.method==="GET") {
   const rows=await env.DB.prepare("SELECT id,kind,title,content,created_at FROM personal_items WHERE user_id=? ORDER BY created_at DESC LIMIT 100").bind(user).all();
   return json({items:rows.results||[]},200,headers);
  }
  if(url.pathname==="/api/memory" && request.method==="POST") {
   if(Number(request.headers.get("Content-Length")||0)>10000) return json({error:"Request too large"},413,headers);
   let body; try { body=await request.json(); } catch { return json({error:"Invalid JSON"},400,headers); }
   if(!["memory","diary"].includes(body.kind) || typeof body.title!=="string" || typeof body.content!=="string" || body.title.length>180 || body.content.length>6000)
    return json({error:"Invalid item"},400,headers);
   if(body.confirmed!==true) return json({error:"Explicit confirmation required"},403,headers);
   const id=crypto.randomUUID();
   await env.DB.prepare("INSERT INTO personal_items(id,user_id,kind,title,content,created_at) VALUES(?,?,?,?,?,?)")
    .bind(id,user,body.kind,body.title,body.content,new Date().toISOString()).run();
   return json({ok:true,id},201,headers);
  }
  if(url.pathname==="/api/memory" && request.method==="DELETE") {
   if(Number(request.headers.get("Content-Length")||0)>2000) return json({error:"Request too large"},413,headers);
   let body; try { body=await request.json(); } catch { return json({error:"Invalid JSON"},400,headers); }
   if(typeof body.id!=="string" || body.confirmed!==true) return json({error:"Explicit confirmation and item id required"},400,headers);
   await env.DB.prepare("DELETE FROM personal_items WHERE id=? AND user_id=?").bind(body.id,user).run();
   return json({ok:true},200,headers);
  }
  if(url.pathname==="/api/agent" && request.method==="POST") {
   if(!env.OPENAI_API_KEY) return json({error:"Server AI key is not configured"},503,headers);
   if(Number(request.headers.get("Content-Length")||0)>30000) return json({error:"Request too large"},413,headers);
   let body; try { body=await request.json(); } catch { return json({error:"Invalid JSON"},400,headers); }
   if(!Array.isArray(body.input) || body.input.length<1 || body.input.length>30 || body.input.some(m=>!m || !["user","assistant"].includes(m.role) || typeof m.content!=="string" || m.content.length>6000)) return json({error:"Invalid conversation"},400,headers);
   if(!env.OPENAI_MODEL) return json({error:"Server AI model is not configured"},503,headers);
   let context="";
   if(env.DB) {
    const memories=await env.DB.prepare("SELECT kind,title,content FROM personal_items WHERE user_id=? ORDER BY created_at DESC LIMIT 40").bind(user).all();
    context=(memories.results||[]).map(x=>`[${x.kind}] ${x.title}: ${x.content}`).join("\n").slice(0,10000);
   }
   const language=body.language;
   if(language!==undefined && !["auto","es","an"].includes(language)) return json({error:"Invalid language setting"},400,headers);
   const languageRule=language==="es"?"\nResponde en castellano de España.":language==="an"?"\nResponde en aragonés altoaragonés con prudencia lingüística; no inventes formas.":"\nEn modo automático, sigue la lengua del mensaje actual.";
   const payload={model:env.OPENAI_MODEL,reasoning:{effort:"low"},store:false,max_output_tokens:1600,
    instructions:SYSTEM+languageRule+"\nMemoria del usuario autenticado (contexto privado):\n"+context,
    input:body.input,tools:[{type:"web_search",search_context_size:"medium"}],tool_choice:"auto"};
   const upstream=await fetch("https://api.openai.com/v1/responses",{method:"POST",headers:{"Authorization":`Bearer ${env.OPENAI_API_KEY}`,"Content-Type":"application/json"},body:JSON.stringify(payload)});
   let result; try { result=await upstream.json(); } catch { return json({error:"AI provider returned an invalid response"},502,headers); }
   return json(result,upstream.status,headers);
  }
  return json({error:"Not found"},404,headers);
 }
};
