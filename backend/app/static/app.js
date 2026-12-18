import { createClient } from "https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2/+esm";

/* Alifonso prenzipet: agente bilingüe SOLO por voz.
   Sin paneles, sin correo, sin caja de texto: el príncipe animado en
   primer plano escucha y responde hablando (Jose, 2026-12-18). */

const $ = (s) => document.querySelector(s);
const stage = $("#stage"), hint = $("#hint"), subtitle = $("#subtitle");
const micBtn = $("#mic"), ccBtn = $("#cc"), ratingBox = $("#rating");
const modeBtn = $("#mode"), keyboardBtn = $("#keyboard");
const textbar = $("#textbar"), textbox = $("#textbox");
const layers = [$("#prince-a"), $("#prince-b")];
let front = 0, currentState = "", idleTimer = null, stateTimer = null;

/* Vídeo VP9 con transparencia a resolución nativa (608x1160, 24 fps):
   el WebP 504x720 se veía borroso estirado a pantalla completa. */
const STATES = {
  saludando: "/static/alifonso/saludando.webm",
  alegre: "/static/alifonso/alegre.webm",
  explicando: "/static/alifonso/explicando.webm",
  impaciente: "/static/alifonso/impaciente.webm",
  paseando: "/static/alifonso/paseando.webm",
};
const POSTERS = Object.fromEntries(Object.entries(STATES).map(
  ([k, v]) => [k, v.replace(".webm", ".png")]));

/* ---------- Presencia visual preparada para Live2D ----------
   Hoy: capas WebP animadas del retrato original (estados/emociones).
   Mañana: un modelo Live2D ocupará este mismo escenario sin cambiar
   el resto de la app: basta registrar un renderizador con setState(),
   setMouth(open01) para sincronía labial y lookAt(x,y). El retrato
   original sigue siendo la referencia maestra del personaje. */
const PrinceRenderer = {
  kind: "video-alpha", // futuro: "live2d"
  layers: ["fondo", "cuerpo", "capa", "cabeza", "ojos", "boca"],
  states: ["saludando", "paseando", "alegre", "explicando", "impaciente"],
  setState(name) { setState(name); },
  setMouth(_open01) { /* Live2D: parámetro ParamMouthOpenY */ },
  lookAt(_x, _y) { /* Live2D: ParamEyeBallX/Y, ParamAngleX/Y */ },
};
window.AlifonsoPrince = PrinceRenderer;

function setState(name) {
  if (name === currentState || !STATES[name]) return;
  currentState = name;
  const back = layers[1 - front];
  const old = layers[front];
  back.poster = POSTERS[name];
  if (!back.src.endsWith(STATES[name])) { back.src = STATES[name]; back.load(); }
  const show = () => {
    back.play().catch(() => {});
    back.classList.add("visible");
    old.classList.remove("visible");
    front = 1 - front;
    setTimeout(() => { if (!old.classList.contains("visible")) old.pause(); }, 400);
  };
  if (back.readyState >= 2) show();
  else back.addEventListener("canplay", show, { once: true });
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
  const score = (v) => {
    let s = 0;
    if (/^an(-|_)/i.test(v.lang) && lang === "an") s += 50;
    if (/^es(-|_)ES/i.test(v.lang)) s += 30;
    else if (/^es(-|_)/i.test(v.lang)) s += 10;
    if (/natural|neural|online/i.test(v.name)) s += 25;
    if (/google/i.test(v.name)) s += 12;
    if (/álvaro|alvaro|pablo|jorge|diego|enrique|male|hombre/i.test(v.name)) s += 8;
    if (v.localService === false) s += 6;
    return s;
  };
  return voices.filter(v => score(v) > 0).sort((a, b) => score(b) - score(a))[0] || null;
}
function forSpeech(text, lang) {
  let t = text.replace(/[*_#>`]/g, "").replace(/https?:\/\/\S+/g, "").trim();
  if (lang === "an") {
    t = t.replace(/\bimachen\b/gi, "imáchen").replace(/\bimachens\b/gi, "imáchens")
         .replace(/\buei\b/gi, "güei").replace(/\bUesca\b/g, "Güesca");
  }
  return t;
}
let currentAudio = null, speakToken = 0;
async function fetchVoice(chunk, lang) {
  const { data: { session } } = await supabase.auth.getSession();
  const r = await fetch("/api/tts", {
    method: "POST",
    headers: { "Content-Type": "application/json",
               "Authorization": `Bearer ${session.access_token}` },
    body: JSON.stringify({ text: chunk, language: lang === "an" ? "an" : "es" }),
  });
  if (!r.ok) throw new Error("tts");
  return URL.createObjectURL(await r.blob());
}
function speakDevice(chunks, lang, token) {
  return new Promise((resolve) => {
    if (!("speechSynthesis" in window)) { resolve(); return; }
    window.speechSynthesis.cancel();
    let i = 0;
    const next = () => {
      if (token !== speakToken || i >= chunks.length) { resolve(); return; }
      const u = new SpeechSynthesisUtterance(chunks[i++].trim());
      const voice = pickVoice(lang);
      if (voice) { u.voice = voice; u.lang = voice.lang; } else u.lang = "es-ES";
      u.rate = 0.98; u.pitch = 1.06; // joven sin efecto robot/ardilla
      u.onend = () => setTimeout(next, 300);
      u.onerror = () => resolve();
      window.speechSynthesis.speak(u);
    };
    next();
  });
}
async function speak(text, lang) {
  const token = ++speakToken;
  stopSpeakingAudio();
  const chunks = (forSpeech(text, lang).match(/[^.!?…]+[.!?…]*/g) || [text])
    .map(c => c.trim()).filter(Boolean);
  if (!chunks.length) return;
  speaking = true;
  setState("explicando");
  try {
    // Voz neural con alma; se precarga la frase siguiente mientras suena.
    let pending = fetchVoice(chunks[0], lang);
    for (let i = 0; i < chunks.length; i++) {
      const url = await pending;
      if (token !== speakToken) { URL.revokeObjectURL(url); return; }
      pending = i + 1 < chunks.length ? fetchVoice(chunks[i + 1], lang) : null;
      await new Promise((resolve) => {
        currentAudio = new Audio(url);
        currentAudio.onended = resolve;
        currentAudio.onerror = resolve;
        currentAudio.play().catch(resolve);
      });
      URL.revokeObjectURL(url);
      if (i + 1 < chunks.length) await new Promise(r => setTimeout(r, 280)); // respiración
    }
  } catch {
    await speakDevice(chunks, lang, token); // respaldo: mejor voz del móvil
  } finally {
    if (token === speakToken) { speaking = false; currentAudio = null; }
  }
}
function stopSpeakingAudio() {
  if (currentAudio) { currentAudio.pause(); currentAudio = null; }
  window.speechSynthesis?.cancel();
}

/* ---------- Tres modos, sin panel: por voz o tocando la etiqueta ---------- */
const MODES = {
  conversation: { es: "Conversación", an: "Conversación" },
  explorer: { es: "Explorador", an: "Explorador" },
  learning: { es: "Aprendizaje", an: "Aprendizaje" },
};
let currentMode = "conversation";
function setMode(mode, lang = lastLanguage, announce = true) {
  if (!MODES[mode]) return;
  currentMode = mode;
  modeBtn.textContent = MODES[mode][lang] || MODES[mode].es;
  if (announce) {
    const msg = lang === "an"
      ? `Modo ${MODES[mode].an.toLowerCase()} activau.`
      : `Modo ${MODES[mode].es.toLowerCase()} activado.`;
    showSubtitle(msg); speak(msg, lang);
  }
}
modeBtn.addEventListener("click", (e) => {
  e.stopPropagation();
  const order = ["conversation", "explorer", "learning"];
  setMode(order[(order.indexOf(currentMode) + 1) % order.length]);
});

/* Comandos directos de memoria/diario/modo: se resuelven sin pasar por
   el modelo, para que consultar/borrar sea exacto. Guardar sigue
   requiriendo petición expresa («recuerda que…», «apunta en tu diario…»)
   y lo hace el agente con sus herramientas autorizadas. */
let pendingConfirm = null;
const norm = (t) => t.toLocaleLowerCase("es-ES").normalize("NFD").replace(/[\u0300-\u036f]/g, "");
async function say(text, lang) { showSubtitle(text); await speak(text, lang); setState("alegre"); later(3000, toIdle); }
async function handleCommand(raw) {
  const t = norm(raw), lang = detectLanguage(raw);
  if (pendingConfirm) {
    const action = pendingConfirm; pendingConfirm = null;
    if (/^(si|sí|vale|ok|claro|adelante|fes-lo|si,)/.test(t.trim())) {
      try {
        await api(action.path, { method: "DELETE" });
        await say(lang === "an" ? "Feito. Ya ye esborrau." : "Hecho. Ya está borrado.", lang);
      } catch { await say("No he podido borrarlo. Inténtalo otra vez.", lang); }
    } else {
      await say(lang === "an" ? "Vale, no esborro cosa." : "Vale, no borro nada.", lang);
    }
    return true;
  }
  const modeMatch = t.match(/modo (explorador|aprendizaje|conversacion|charrada)/);
  if (modeMatch) {
    setMode({ explorador: "explorer", aprendizaje: "learning",
              conversacion: "conversation", charrada: "conversation" }[modeMatch[1]], lang);
    return true;
  }
  if (/(que recuerdas|qué recuerdas|que sabes de mi|tu memoria|a tuya memoria|que recuerdas de yo)/.test(t)) {
    try {
      const mem = await api("/api/memories");
      const items = mem.filter(m => m.current).map(m => `${m.title}: ${m.current.content}`);
      await say(items.length
        ? (lang === "an" ? "Isto ye o que recuerdo: " : "Esto es lo que recuerdo: ") + items.join(". ")
        : (lang === "an" ? "Encara no tiengo dengún recuerdo tuyo guardau."
                         : "Todavía no tengo ningún recuerdo tuyo guardado."), lang);
    } catch { await say("No he podido consultar mi memoria.", lang); }
    return true;
  }
  if (/(lee|leeme|muestra|ensenya|amostra).*(diario|diario del principe)|que pone en tu diario/.test(t)) {
    try {
      const entries = await api("/api/journal");
      const items = entries.filter(e => e.current).map(e => `${e.title}: ${e.current.body}`);
      await say(items.length
        ? (lang === "an" ? "En o Diario d'o Prenzipet bi ha: " : "En el Diario del Príncipe hay: ") + items.join(". ")
        : (lang === "an" ? "O Diario d'o Prenzipet encara ye vuido."
                         : "El Diario del Príncipe todavía está vacío."), lang);
    } catch { await say("No he podido consultar el diario.", lang); }
    return true;
  }
  if (/(borra|esborra|elimina).*(tu memoria|tus recuerdos|a tuya memoria|os tuyos recuerdos)/.test(t)) {
    pendingConfirm = { path: "/api/memories" };
    await say(lang === "an" ? "¿Seguro que quiers que esborre totz os recuerdos? Di sí u no."
                            : "¿Seguro que quieres que borre todos tus recuerdos? Di sí o no.", lang);
    return true;
  }
  if (/(borra|esborra|elimina|vacia).*(diario)/.test(t)) {
    pendingConfirm = { path: "/api/journal" };
    await say(lang === "an" ? "¿Seguro que quiers vuidar o Diario d'o Prenzipet? Di sí u no."
                            : "¿Seguro que quieres vaciar el Diario del Príncipe? Di sí o no.", lang);
    return true;
  }
  return false;
}

async function ask(text) {
  const lang = detectLanguage(text);
  lastLanguage = lang;
  if (await handleCommand(text)) { hint.textContent = "Toca a Alifonso y habla"; return; }
  setState("explicando");
  hint.textContent = lang === "an" ? "Alifonso piensa…" : "Alifonso piensa…";
  try {
    const result = await api("/api/agent", {
      method: "POST",
      body: JSON.stringify({ message: text, conversation_id: conversationId,
                             mode: currentMode, language: lang }),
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
  if (speaking) { speakToken++; stopSpeakingAudio(); speaking = false; toIdle(); return; }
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
  if (e.target.closest("#rating,#cc,#mode,#keyboard,#textbar")) return;
  listen();
});
function setWriting(on) {
  textbar.classList.toggle("hidden", !on);
  stage.classList.toggle("writing", on); // príncipe se recoge, no lo tapa el teclado
  keyboardBtn.setAttribute("aria-expanded", String(on));
  keyboardBtn.classList.toggle("open", on);
  if (on) setTimeout(() => textbox.focus(), 60);
}
keyboardBtn.addEventListener("click", (e) => {
  e.stopPropagation();
  setWriting(textbar.classList.contains("hidden"));
});
textbar.addEventListener("submit", (e) => {
  e.preventDefault();
  const text = textbox.value.trim();
  if (!text) return;
  textbox.value = "";
  setWriting(false);
  subtitlesOn = true; ccBtn.setAttribute("aria-pressed", "true");
  ask(text); // responde hablando y con el texto visible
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
