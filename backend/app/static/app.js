import { createClient } from "https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2/+esm";

const $ = (selector) => document.querySelector(selector);
const authPanel = $("#auth-panel"), chatPanel = $("#chat-panel"), authForm = $("#auth-form");
const authStatus = $("#auth-status"), chatStatus = $("#chat-status"), logoutButton = $("#logout");
const messages = $("#messages"), chatForm = $("#chat-form"), messageInput = $("#message");
const sendButton = $("#send-btn"), micButton = $("#mic-btn"), modeSelect = $("#mode");
let supabase, conversationId = null, activeTab = "chat", languagePreference = "auto", conversationLanguage = "es";

function status(node, text) { if (node) node.textContent = text || ""; }
function showAuthenticated(ok) {
  authPanel.classList.toggle("hidden", ok);
  chatPanel.classList.toggle("hidden", !ok);
  logoutButton.classList.toggle("hidden", !ok);
}
function addBubble(text, role) {
  const item = document.createElement("div");
  item.className = `bubble ${role}`;
  item.textContent = text;
  messages.append(item);
  messages.scrollTop = messages.scrollHeight;
}
function responseLanguage(text) {
  if (languagePreference === "es" || languagePreference === "an") return languagePreference;
  const words = text.toLocaleLowerCase("es-ES").match(/[a-záéíóúüñ']+/g) || [];
  const strong = ["güei", "charr", "muito", "ixo", "ixa", "ixe", "prenzipet", "diya"];
  const weak = ["uei", "uey", "ye", "goyo"];
  const hasStrongMarker = words.some(word => strong.some(marker => word === marker || word.startsWith(marker)));
  const weakMatches = new Set(words.filter(word => weak.includes(word)));
  return hasStrongMarker || weakMatches.size >= 2 ? "an" : "es";
}
function speak(text) {
  if (!("speechSynthesis" in window)) return false;
  const language = responseLanguage(text);
  const voices = window.speechSynthesis.getVoices();
  const voice = language === "an"
    ? voices.find(v => /^an(-|_)/i.test(v.lang))
    : voices.find(v => /^es(-|_)/i.test(v.lang) && /ES/i.test(v.lang));
  // Do not read Alto Aragonese with a Spanish voice and pretend it is authentic.
  if (language === "an" && !voice) {
    status(chatStatus, "La respuesta está en aragonés. La voz altoaragonesa todavía no está disponible en este dispositivo; puedes leerla en pantalla.");
    return false;
  }
  if (!voice && language === "es") return false;
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = voice.lang; utterance.rate = 0.96; utterance.pitch = 1.04;
  utterance.voice = voice;
  window.speechSynthesis.speak(utterance);
  return true;
}
function resetConversation() {
  conversationId = null; conversationLanguage = "es"; messages.replaceChildren();
  addBubble("¡Buenas! Soy Alifonso. ¿De qué hablamos hoy?", "assistant");
}
async function api(path, options = {}) {
  const { data: { session } } = await supabase.auth.getSession();
  if (!session) throw new Error("Tu sesión ha caducado. Vuelve a entrar.");
  const response = await fetch(path, {
    ...options,
    headers: { "Content-Type": "application/json", "Authorization": `Bearer ${session.access_token}`, ...(options.headers || {}) }
  });
  const result = response.status === 204 ? null : await response.json();
  if (!response.ok) throw new Error(result?.detail || "No se pudo completar la operación.");
  return result;
}
function showTab(tab) {
  activeTab = tab;
  $("#chat-workspace").classList.toggle("hidden", tab !== "chat");
  $("#history-panel").classList.toggle("hidden", tab !== "history");
  $("#memory-panel").classList.toggle("hidden", tab !== "memory");
  $("#journal-panel").classList.toggle("hidden", tab !== "journal");
  $("#settings-panel").classList.toggle("hidden", tab !== "settings");
  $("#tab-chat").classList.toggle("selected", tab === "chat");
  $("#tab-history").classList.toggle("selected", tab === "history");
  $("#tab-memory").classList.toggle("selected", tab === "memory");
  $("#tab-journal").classList.toggle("selected", tab === "journal");
  $("#tab-settings").classList.toggle("selected", tab === "settings");
  if (tab === "history") loadHistory();
  if (tab === "memory") loadMemories();
  if (tab === "journal") loadJournal();
  if (tab === "settings") loadPreferences();
}
function recordCard(title, subtitle, body) {
  const card = document.createElement("article"); card.className = "record-card";
  const h = document.createElement("h3"); h.textContent = title; card.append(h);
  const meta = document.createElement("p"); meta.className = "tiny"; meta.textContent = subtitle; card.append(meta);
  const p = document.createElement("p"); p.textContent = body || ""; card.append(p);
  return card;
}
async function loadHistory() {
  const list = $("#history-list"); list.replaceChildren();
  try {
    const data = await api("/api/conversations");
    if (!data.length) { list.textContent = "Todavía no hay conversaciones anteriores."; return; }
    for (const conversation of data) {
      const card = recordCard(conversation.title || "Conversación", new Date(conversation.updated_at).toLocaleString("es-ES"), "");
      const open = document.createElement("button"); open.className = "secondary small"; open.textContent = "Abrir conversación";
      open.addEventListener("click", async () => {
        try {
          const rows = await api(`/api/conversations/${conversation.id}/messages`);
          conversationId = conversation.id; messages.replaceChildren();
          for (const row of rows) addBubble(row.content, row.role);
          showTab("chat");
        } catch (e) { status(chatStatus, e.message); }
      });
      card.append(open); list.append(card);
    }
  } catch (e) { list.textContent = e.message; }
}
async function loadMemories() {
  const list = $("#memory-list"); list.replaceChildren();
  try {
    const data = await api("/api/memories");
    if (!data.length) { list.textContent = "Todavía no hay recuerdos guardados."; return; }
    for (const memory of data) {
      const current = memory.current;
      const card = recordCard(memory.title, `Versión vigente: ${memory.current_version_no} · ${memory.versions.length} versión(es)${current?.is_sensitive ? " · dato delicado" : ""}`, current?.content);
      const controls = document.createElement("div"); controls.className = "record-controls";
      const add = document.createElement("button"); add.className = "secondary small"; add.textContent = "Añadir versión";
      add.addEventListener("click", async () => {
        const value = window.prompt("Escribe la nueva versión. La anterior se conservará:");
        if (!value?.trim()) return;
        const sensitive = window.confirm("¿Esta versión contiene un dato delicado? Aceptar = sí.");
        const consent = !sensitive || window.confirm("¿Das tu consentimiento expreso para guardar ese dato delicado?");
        try { await api(`/api/memories/${memory.id}/versions`, { method: "POST", body: JSON.stringify({ content: value.trim(), sensitive, consent }) }); await loadMemories(); }
        catch (e) { status(chatStatus, e.message); }
      });
      controls.append(add);
      for (const version of memory.versions) {
        const choose = document.createElement("button"); choose.className = "secondary small";
        choose.textContent = `Hacer vigente v${version.version_no}`;
        choose.disabled = version.version_no === memory.current_version_no;
        choose.addEventListener("click", async () => {
          try { await api(`/api/memories/${memory.id}/current`, { method: "PUT", body: JSON.stringify({ version_no: version.version_no }) }); await loadMemories(); }
          catch (e) { status(chatStatus, e.message); }
        });
        controls.append(choose);
      }
      const del = document.createElement("button"); del.className = "secondary small"; del.textContent = "Eliminar";
      del.addEventListener("click", async () => {
        if (!window.confirm("Se eliminarán este recuerdo y todas sus versiones. ¿Continuar?")) return;
        try { await api(`/api/memories/${memory.id}`, { method: "DELETE" }); await loadMemories(); }
        catch (e) { status(chatStatus, e.message); }
      });
      controls.append(del); card.append(controls); list.append(card);
    }
  } catch (e) { list.textContent = e.message; }
}
async function loadJournal() {
  const list = $("#journal-list"); list.replaceChildren();
  const labels = {personal_chronicle:"Crónica personal",projects:"Proyectos",learning:"Aprendizajes",discoveries:"Descubrimientos",special_moments:"Momentos especiales"};
  try {
    const data = await api("/api/journal");
    if (!data.length) { list.textContent = "El diario todavía está en blanco. La primera página espera."; return; }
    for (const entry of data) {
      const current = entry.current;
      const card = recordCard(entry.title, `${labels[entry.category] || entry.category} · Versión vigente: ${entry.current_version_no}${current?.is_sensitive ? " · dato delicado" : ""}`, current?.body);
      const controls = document.createElement("div"); controls.className = "record-controls";
      const add = document.createElement("button"); add.className = "secondary small"; add.textContent = "Añadir versión";
      add.addEventListener("click", async () => {
        const body = window.prompt("Añade una nueva versión del relato. La anterior se conservará:");
        if (!body?.trim()) return;
        const sensitive = window.confirm("¿Esta versión contiene un dato delicado? Aceptar = sí.");
        const consent = !sensitive || window.confirm("¿Das tu consentimiento expreso para guardar ese dato delicado?");
        try { await api(`/api/journal/${entry.id}/versions`, { method: "POST", body: JSON.stringify({ body: body.trim(), sensitive, consent }) }); await loadJournal(); }
        catch (e) { status(chatStatus, e.message); }
      });
      controls.append(add);
      for (const version of entry.versions) {
        const choose = document.createElement("button"); choose.className = "secondary small";
        choose.textContent = `Hacer vigente v${version.version_no}`; choose.disabled = version.version_no === entry.current_version_no;
        choose.addEventListener("click", async () => {
          try { await api(`/api/journal/${entry.id}/current`, { method: "PUT", body: JSON.stringify({ version_no: version.version_no }) }); await loadJournal(); }
          catch (e) { status(chatStatus, e.message); }
        });
        controls.append(choose);
      }
      const del = document.createElement("button"); del.className = "secondary small"; del.textContent = "Eliminar entrada";
      del.addEventListener("click", async () => {
        if (!window.confirm("¿Eliminar esta entrada y sus versiones?")) return;
        try { await api(`/api/journal/${entry.id}`, { method: "DELETE" }); await loadJournal(); }
        catch (e) { status(chatStatus, e.message); }
      });
      controls.append(del); card.append(controls); list.append(card);
    }
  } catch (e) { list.textContent = e.message; }
}
async function start() {
  authForm.querySelectorAll("button, input").forEach(control => { control.disabled = true; });
  try {
    const response = await fetch("/api/config");
    if (!response.ok) throw new Error("La aplicación aún no está configurada en el servidor.");
    const config = await response.json();
    supabase = createClient(config.supabase_url, config.supabase_anon_key, { auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: true } });
    const { data: { session } } = await supabase.auth.getSession();
    showAuthenticated(Boolean(session));
    if (session) { loadPreferences(); loadRating(); }
    supabase.auth.onAuthStateChange((event, sessionNow) => {
      if (event === "PASSWORD_RECOVERY") {
        showAuthenticated(false);
        $("#recovery-form").classList.remove("hidden");
      } else {
        showAuthenticated(Boolean(sessionNow));
        if (sessionNow) { loadPreferences(); loadRating(); }
      }
    });
    if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
    authForm.querySelectorAll("button, input").forEach(control => { control.disabled = false; });
  } catch (error) { status(authStatus, error.message || "No se pudo iniciar la aplicación."); }
}
authForm.addEventListener("submit", async event => {
  event.preventDefault(); status(authStatus, "Comprobando acceso...");
  const { error } = await supabase.auth.signInWithPassword({ email: $("#email").value.trim(), password: $("#password").value });
  status(authStatus, error ? error.message : "Sesión iniciada.");
});
$("#recover-btn").addEventListener("click", async () => {
  const email = $("#email").value.trim();
  if (!email) { status(authStatus, "Escribe primero tu correo electrónico."); return; }
  const { error } = await supabase.auth.resetPasswordForEmail(email, { redirectTo: window.location.origin + "/" });
  status(authStatus, error ? error.message : "Te hemos enviado un enlace para restablecer la contraseña. Revisa tu correo.");
});
$("#save-password-btn").addEventListener("click", async () => {
  const password = $("#new-password").value;
  if (password.length < 8) { status(authStatus, "La nueva contraseña debe tener al menos 8 caracteres."); return; }
  const { error } = await supabase.auth.updateUser({ password });
  status(authStatus, error ? error.message : "Contraseña actualizada correctamente.");
  if (!error) $("#recovery-form").classList.add("hidden");
});
$("#signup-btn").addEventListener("click", async () => {
  status(authStatus, "Creando tu cuenta...");
  const email = $("#email").value.trim(), password = $("#password").value;
  if (!email || password.length < 8) { status(authStatus, "Introduce un correo y una contraseña de al menos 8 caracteres."); return; }
  const { data, error } = await supabase.auth.signUp({ email, password });
  status(authStatus, error ? error.message : (data.session ? "Cuenta creada. Ya puedes conversar." : "Cuenta creada. Revisa tu correo para confirmar el registro."));
});
logoutButton.addEventListener("click", async () => { await supabase.auth.signOut(); resetConversation(); showAuthenticated(false); });
$("#new-chat").addEventListener("click", () => { resetConversation(); showTab("chat"); });
$("#tab-chat").addEventListener("click", () => showTab("chat"));
$("#tab-history").addEventListener("click", () => showTab("history"));
$("#tab-memory").addEventListener("click", () => showTab("memory"));
$("#tab-journal").addEventListener("click", () => showTab("journal"));
$("#memory-refresh").addEventListener("click", loadMemories);
$("#memory-clear").addEventListener("click", async () => {
  if (!window.confirm("Se eliminarán todos tus recuerdos y todas sus versiones. Esta acción no se puede deshacer. ¿Continuar?")) return;
  try { await api("/api/memories", { method: "DELETE" }); await loadMemories(); status(chatStatus, "Tu memoria persistente está vacía."); }
  catch (e) { status(chatStatus, e.message); }
});
$("#journal-refresh").addEventListener("click", loadJournal);
$("#journal-clear").addEventListener("click", async () => {
  if (!window.confirm("Se eliminarán todas las entradas del Diario del príncipe y sus versiones. Esta acción no se puede deshacer. ¿Continuar?")) return;
  try { await api("/api/journal", { method: "DELETE" }); await loadJournal(); status(chatStatus, "El Diario del príncipe está vacío."); }
  catch (e) { status(chatStatus, e.message); }
});
$("#journal-export").addEventListener("click", async () => {
  try {
    const data = await api("/api/journal");
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob), link = document.createElement("a");
    link.href = url; link.download = "diario-del-principe.json"; link.click(); URL.revokeObjectURL(url);
  } catch (e) { status(chatStatus, e.message); }
});
$("#memory-form").addEventListener("submit", async event => {
  event.preventDefault();
  const sensitive = $("#memory-sensitive").checked, consent = $("#memory-consent").checked;
  if (sensitive && !consent) { status(chatStatus, "Para guardar un dato delicado debes marcar el consentimiento expreso."); return; }
  try {
    await api("/api/memories", { method: "POST", body: JSON.stringify({ title: $("#memory-title").value, content: $("#memory-content").value, sensitive, consent }) });
    $("#memory-form").reset(); status(chatStatus, "Recuerdo guardado con su primera versión."); await loadMemories();
  } catch (e) { status(chatStatus, e.message); }
});
$("#memory-export").addEventListener("click", async () => {
  try {
    const data = await api("/api/memories");
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob), a = document.createElement("a");
    a.href = url; a.download = "mis-recuerdos-alifonso.json"; a.click(); URL.revokeObjectURL(url);
  } catch (e) { status(chatStatus, e.message); }
});
$("#journal-form").addEventListener("submit", async event => {
  event.preventDefault();
  const sensitive = $("#journal-sensitive").checked, consent = $("#journal-consent").checked;
  if (sensitive && !consent) { status(chatStatus, "Para guardar un dato delicado debes marcar el consentimiento expreso."); return; }
  try {
    await api("/api/journal", { method: "POST", body: JSON.stringify({ category: $("#journal-category").value, title: $("#journal-title").value, body: $("#journal-body").value, sensitive, consent }) });
    $("#journal-form").reset(); status(chatStatus, "La entrada se ha añadido al Diario del príncipe."); await loadJournal();
  } catch (e) { status(chatStatus, e.message); }
});
chatForm.addEventListener("submit", async event => {
  event.preventDefault();
  const text = messageInput.value.trim(); if (!text || sendButton.disabled) return;
  const { data: { session } } = await supabase.auth.getSession();
  if (!session) { showAuthenticated(false); return; }
  addBubble(text, "user"); messageInput.value = ""; sendButton.disabled = true; status(chatStatus, "Alifonso está pensando y preparando sus acciones...");
  try {
    const response = await fetch("/api/agent", { method: "POST", headers: { "Content-Type": "application/json", "Authorization": `Bearer ${session.access_token}` }, body: JSON.stringify({ message: text, conversation_id: conversationId, mode: modeSelect.value }) });
    const result = await response.json(); if (!response.ok) throw new Error(result.detail || "No se pudo enviar el mensaje.");
    conversationId = result.conversation_id; conversationLanguage = responseLanguage(result.reply); addBubble(result.reply, "assistant"); speak(result.reply); if (conversationLanguage !== "an") status(chatStatus, "");
  } catch (error) { status(chatStatus, error.message || "Error de conexión."); }
  finally { sendButton.disabled = false; messageInput.focus(); }
});
if (micButton) {
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Recognition) { micButton.disabled = true; micButton.title = "El dictado no está disponible en este navegador."; }
  else {
    const recognition = new Recognition(); recognition.lang = "es-ES"; recognition.interimResults = false; recognition.maxAlternatives = 1;
    micButton.addEventListener("click", () => { if (languagePreference === "an" || (languagePreference === "auto" && conversationLanguage === "an")) { status(chatStatus, "El dictado del navegador no ofrece reconocimiento altoaragonés fiable todavía. Puedes escribir en aragonés y Alifonso te responderá en esa lengua."); return; } try { recognition.lang = "es-ES"; recognition.start(); status(chatStatus, "Te escucho..."); } catch { status(chatStatus, "El micrófono ya está activo."); } });
    recognition.addEventListener("result", event => { messageInput.value = [messageInput.value, event.results[0][0].transcript].filter(Boolean).join(" ").trim(); messageInput.focus(); status(chatStatus, "Dictado preparado. Pulsa Enviar cuando quieras."); });
    recognition.addEventListener("error", event => status(chatStatus, event.error === "not-allowed" ? "Da permiso al micrófono en el navegador." : "No se pudo reconocer la voz."));
    recognition.addEventListener("end", () => { if (chatStatus.textContent === "Te escucho...") status(chatStatus, ""); });
  }
}


let myShields = null;
function paintShields(active) {
  document.querySelectorAll(".shield-btn").forEach(btn => {
    btn.classList.toggle("filled", Number(btn.dataset.shields) <= (active || 0));
  });
}
function showRating(data) {
  myShields = data.my_shields;
  paintShields(myShields);
  const summary = $("#rating-summary");
  summary.textContent = data.count
    ? `Media: ${String(data.average).replace(".", ",")} escudos · ${data.count} valoración${data.count === 1 ? "" : "es"}${myShields ? ` · Tu voto: ${myShields}` : ""}`
    : "Todavía no hay valoraciones. ¡Sé la primera persona en votar!";
}
async function loadRating() {
  try { showRating(await api("/api/rating")); }
  catch (e) { status($("#rating-status"), e.message); }
}
document.querySelectorAll(".shield-btn").forEach(btn => {
  btn.addEventListener("mouseenter", () => paintShields(Number(btn.dataset.shields)));
  btn.addEventListener("mouseleave", () => paintShields(myShields));
  btn.addEventListener("click", async () => {
    const shields = Number(btn.dataset.shields);
    try {
      showRating(await api("/api/rating", { method: "PUT", body: JSON.stringify({ shields }) }));
      status($("#rating-status"), `¡Grazias! Has valorado a Alifonso con ${shields} escudo${shields === 1 ? "" : "s"}.`);
    } catch (e) { status($("#rating-status"), e.message); paintShields(myShields); }
  });
});

async function loadPreferences() {
  const node = $("#language-pref");
  try {
    const prefs = await api("/api/preferences");
    node.value = prefs.language || "auto";
    languagePreference = node.value;
    status($("#settings-status"), "");
  } catch (e) { status($("#settings-status"), e.message); }
}
$("#tab-settings").addEventListener("click", () => showTab("settings"));
$("#language-pref").addEventListener("change", async event => {
  const select = event.currentTarget;
  select.disabled = true;
  try {
    const prefs = await api("/api/preferences", { method: "PATCH", body: JSON.stringify({ language: select.value }) });
    select.value = prefs.language || "auto";
    languagePreference = select.value;
    status($("#settings-status"), "Preferencia guardada.");
  } catch (e) {
    status($("#settings-status"), e.message);
    await loadPreferences();
  } finally { select.disabled = false; }
});

start();
