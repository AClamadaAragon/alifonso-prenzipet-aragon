import { createClient } from "https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2/+esm";

/* Alifonso prenzipet: agente bilingüe SOLO por voz.
   Sin paneles, sin correo, sin caja de texto: el príncipe animado en
   primer plano escucha y responde hablando (Jose, 2026-12-18). */

const $ = (s) => document.querySelector(s);
const stage = $("#stage"), hint = $("#hint"), subtitle = $("#subtitle");
const micBtn = $("#mic"), ccBtn = $("#cc"), ratingBox = $("#rating");
const layers = [$("#prince-a"), $("#prince-b")];
let front = 0, currentState = "", idleTimer = null, stateTimer = null;

const STATES = {
  saludando: "/static/alifonso/saludando.webp",
  alegre: "/static/alifonso/alegre.webp",
  explicando: "/static/alifonso/explicando.webp",
  impaciente: "/static/alifonso/impaciente.webp",
  paseando: "/static/alifonso/paseando.webp",
};
for (const src of Object.values(STATES)) { const i = new Image(); i.src = src; }

function setState(name) {
  if (name === currentState || !STATES[name]) return;
  currentState = name;
  const back = layers[1 - front];
  back.src = STATES[name];
  const show = () => {
    back.classList.add("visible");
    layers[front].classList.remove("visible");
    front = 1 - front;
  };
  if (back.complete && back.naturalWidth) show();
  else back.onload = show;
}
function later(ms, fn) { clearTimeout(stateTimer); stateTimer = setTimeout(fn, ms); }
function armIdle() {
  clearTimeout(idleTimer);
  idleTimer = setTimeout(() => setState("impaciente"), 45000);
}
function toIdle() { setState("paseando"); armIdle(); }

/* ---------- Sesión anónima: entrada directa, sin correo ----------
   Supabase anonymous sign-in crea un usuario real por dispositivo;
   memoria, diario y valoración quedan ligados a ese usuario con la
   misma seguridad (RLS + backend) que una cuenta con correo. */
let supabase = null, conversationId = null, ready = false;

async function initSession() {
  const config = await (await fetch("/api/config")).json();
  supabase = createClient(config.supabase_url, config.supabase_anon_key, {
    auth: { persistSession: true, autoRefreshToken: true },
  });
  let { data: { session } } = await supabase.auth.getSession();
  if (!session) {
    const { data, error } = await supabase.auth.signInAnonymously();
    if (error) throw error;
    session = data.session;
  }
  ready = Boolean(session);
  return ready;
}
async function api(path, options = {}) {
  const { data: { session } } = await supabase.auth.getSession();
  if (!session) await initSession();
  const { data: { session: fresh } } = await supabase.auth.getSession();
  const response = await fetch(path, {
    ...options,
    headers: { "Content-Type": "application/json",
               "Authorization": `Bearer ${fresh.access_token}`,
               ...(options.headers || {}) },
  });
  const result = await response.json().catch(() => null);
  if (!response.ok) throw new Error(result?.detail || "No se pudo completar la operación.");
  return result;
}

/* ---------- Idioma: español o aragonés según le hablen ---------- */
const AN_MARKERS = ["uei","güei","ye","bi","muito","charrar","cuaca","prenzipet","aragones",
  "grazias","imachen","achustes","polida","polido","chen","luenga","ziudat","Uesca","uesca",
  "soi","puetz","fas","diz","imos","totz","muitas","muitos","ista","iste","ixo","ixa",
  "cuando","cuán","cómo","como","qué","que","gracias","hola","buenos","quiero","puedes"];
function detectLanguage(text) {
  const words = text.toLocaleLowerCase("es-ES").match(/[a-záéíóúüñ']+/g) || [];
  const an = ["uei","güei","ye","bi","muito","charrar","cuaca","prenzipet","grazias","imachen",
              "achustes","polida","polido","chen","luenga","ziudat","uesca","soi","puetz",
              "diz","imos","totz","muitas","muitos","ista","ixo","ixa"];
  const es = ["gracias","hola","buenos","quiero","puedes","cuando","cómo","qué","también","muy"];
  const anHits = words.filter(w => an.includes(w)).length;
  const esHits = words.filter(w => es.includes(w)).length;
  return anHits > esHits ? "an" : "es";
}

/* ---------- Voz: escuchar y hablar ---------- */
const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
let recognition = null, listening = false, speaking = false;
let subtitlesOn = false, lastLanguage = "es";

function showSubtitle(text) {
  subtitle.textContent = text || "";
  subtitle.classList.toggle("hidden", !subtitlesOn || !text);
}
function pickVoice(lang) {
  const voices = window.speechSynthesis?.getVoices() || [];
  if (lang === "an") {
    return voices.find(v => /^an(-|_)/i.test(v.lang))
        || voices.find(v => /^es(-|_)ES/i.test(v.lang))
        || voices.find(v => /^es(-|_)/i.test(v.lang)) || null;
  }
  return voices.find(v => /^es(-|_)ES/i.test(v.lang))
      || voices.find(v => /^es(-|_)/i.test(v.lang)) || null;
}
function forSpeech(text, lang) {
  let t = text.replace(/[*_#>`]/g, "").replace(/https?:\/\/\S+/g, "").trim();
  if (lang === "an") {
    t = t.replace(/\bimachen\b/gi, "imáchen").replace(/\bimachens\b/gi, "imáchens")
         .replace(/\buei\b/gi, "güei").replace(/\bUesca\b/g, "Güesca");
  }
  return t;
}
function speak(text, lang) {
  return new Promise((resolve) => {
    if (!("speechSynthesis" in window) || !text) { resolve(); return; }
    window.speechSynthesis.cancel();
    // Frases cortas con pausas para respirar, voz joven y alegre.
    const chunks = forSpeech(text, lang).match(/[^.!?…]+[.!?…]*/g) || [text];
    speaking = true;
    setState("explicando");
    let i = 0;
    const next = () => {
      if (i >= chunks.length) { speaking = false; resolve(); return; }
      const u = new SpeechSynthesisUtterance(chunks[i++].trim());
      const voice = pickVoice(lang);
      if (voice) { u.voice = voice; u.lang = voice.lang; }
      else u.lang = "es-ES";
      u.rate = 0.96; u.pitch = 1.18; // joven, alegre, sin prisa
      u.onend = () => setTimeout(next, 260); // pausa para respirar
      u.onerror = () => { speaking = false; resolve(); };
      window.speechSynthesis.speak(u);
    };
    next();
  });
}

async function ask(text) {
  const lang = detectLanguage(text);
  lastLanguage = lang;
  setState("explicando");
  hint.textContent = lang === "an" ? "Alifonso piensa…" : "Alifonso piensa…";
  try {
    const result = await api("/api/agent", {
      method: "POST",
      body: JSON.stringify({ message: text, conversation_id: conversationId,
                             mode: "conversation", language: lang }),
    });
    conversationId = result.conversation_id;
    const replyLang = result.language || lang;
    showSubtitle(result.reply);
    await speak(result.reply, replyLang);
    setState("alegre");
    later(3500, toIdle);
  } catch (e) {
    const msg = lang === "an"
      ? "Perdona, agora no puedo responder. Torna a prebar-lo en un rato."
      : "Perdona, ahora no puedo responder. Vuelve a intentarlo en un rato.";
    showSubtitle(msg);
    await speak(msg, lang);
    toIdle();
  } finally {
    hint.textContent = "Toca a Alifonso y habla";
  }
}

function listen() {
  if (speaking) { window.speechSynthesis?.cancel(); speaking = false; toIdle(); return; }
  if (!Recognition) {
    hint.textContent = "Este navegador no escucha voz; prueba con Chrome";
    hint.classList.remove("faded");
    return;
  }
  if (listening) { recognition.stop(); return; }
  recognition = new Recognition();
  recognition.lang = "es-ES"; // el navegador no ofrece aragonés; entiende ambos
  recognition.interimResults = false;
  recognition.maxAlternatives = 1;
  recognition.onstart = () => {
    listening = true;
    micBtn.classList.add("listening");
    setState("alegre"); // atento, escuchando
    hint.textContent = "Te escucho…";
    hint.classList.remove("faded");
    clearTimeout(idleTimer);
  };
  recognition.onresult = (event) => {
    const text = event.results[0][0].transcript.trim();
    if (text) ask(text);
  };
  recognition.onerror = () => { hint.textContent = "Toca a Alifonso y habla"; };
  recognition.onend = () => {
    listening = false;
    micBtn.classList.remove("listening");
    if (!speaking && currentState === "alegre") toIdle();
  };
  recognition.start();
}

stage.addEventListener("click", (e) => {
  if (e.target.closest("#rating") || e.target.closest("#cc")) return;
  listen();
});
micBtn.addEventListener("click", (e) => { e.stopPropagation(); listen(); });
ccBtn.addEventListener("click", (e) => {
  e.stopPropagation();
  subtitlesOn = !subtitlesOn;
  ccBtn.setAttribute("aria-pressed", String(subtitlesOn));
  if (!subtitlesOn) subtitle.classList.add("hidden");
  else if (subtitle.textContent) subtitle.classList.remove("hidden");
});

/* ---------- Valoración mínima con escudos, en la esquina ---------- */
const shieldSVG = `<svg viewBox="0 0 40 48" aria-hidden="true"><defs><clipPath id="esc"><path d="M4 3h32v22c0 10-7 16-16 20C11 41 4 35 4 25z"/></clipPath></defs><g clip-path="url(#esc)"><rect width="40" height="48" fill="#f2c230"/><rect x="7" width="6" height="48" fill="#c60b1e"/><rect x="17" width="6" height="48" fill="#c60b1e"/><rect x="27" width="6" height="48" fill="#c60b1e"/></g><path d="M4 3h32v22c0 10-7 16-16 20C11 41 4 35 4 25z" fill="none" stroke="#8a6d2f" stroke-width="2"/></svg>`;
let myShields = 0;
function paintRating(summary) {
  myShields = summary?.my_shields || myShields;
  ratingBox.innerHTML = "";
  for (let n = 1; n <= 5; n++) {
    const b = document.createElement("button");
    b.type = "button";
    b.innerHTML = shieldSVG;
    b.className = n <= myShields ? "filled" : "";
    b.setAttribute("aria-label", `Valorar con ${n} escudos`);
    b.addEventListener("click", async (e) => {
      e.stopPropagation();
      try {
        const s = await api("/api/rating", { method: "PUT", body: JSON.stringify({ shields: n }) });
        paintRating(s);
        setState("alegre"); later(2500, toIdle);
      } catch { /* sin paneles: si falla, los escudos quedan como estaban */ }
    });
    ratingBox.append(b);
  }
  const label = document.createElement("span");
  label.textContent = summary?.count
    ? `${String(summary.average).replace(".", ",")} (${summary.count})` : "";
  ratingBox.append(label);
}

/* ---------- Arranque: saluda y queda vivo esperando ---------- */
(async () => {
  setState("saludando");
  later(6000, toIdle);
  setTimeout(() => hint.classList.add("faded"), 9000);
  if ("speechSynthesis" in window) window.speechSynthesis.getVoices();
  try {
    await initSession();
    paintRating(await api("/api/rating"));
  } catch {
    paintRating(null);
    hint.textContent = "Toca a Alifonso y habla";
  }
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
})();
