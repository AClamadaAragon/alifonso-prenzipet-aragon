import { createClient } from "https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2/+esm";

const authPanel = document.querySelector("#auth-panel");
const chatPanel = document.querySelector("#chat-panel");
const authForm = document.querySelector("#auth-form");
const authStatus = document.querySelector("#auth-status");
const chatStatus = document.querySelector("#chat-status");
const logoutButton = document.querySelector("#logout");
const messages = document.querySelector("#messages");
const chatForm = document.querySelector("#chat-form");
const messageInput = document.querySelector("#message");
const sendButton = document.querySelector("#send-btn");
const micButton = document.querySelector("#mic-btn");
const modeSelect = document.querySelector("#mode");
let supabase;
let conversationId = null;

function status(node, text) { node.textContent = text || ""; }
function showAuthenticated(isAuthenticated) {
  authPanel.classList.toggle("hidden", isAuthenticated);
  chatPanel.classList.toggle("hidden", !isAuthenticated);
  logoutButton.classList.toggle("hidden", !isAuthenticated);
}
function addBubble(text, role) {
  const item = document.createElement("div");
  item.className = `bubble ${role}`;
  item.textContent = text;
  messages.append(item);
  messages.scrollTop = messages.scrollHeight;
}
function speak(text) {
  if (!("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = "es-ES";
  utterance.rate = 0.96;
  utterance.pitch = 1.04;
  const spanish = window.speechSynthesis.getVoices().find(v => /^es(-|_)/i.test(v.lang));
  if (spanish) utterance.voice = spanish;
  window.speechSynthesis.speak(utterance);
}

function resetConversation() {
  conversationId = null;
  messages.replaceChildren();
  addBubble("¡Buenas! Soy Alifonso. ¿De qué hablamos hoy?", "assistant");
}

async function start() {
  try {
    const response = await fetch("/api/config");
    if (!response.ok) throw new Error("La aplicación aún no está configurada en el servidor.");
    const config = await response.json();
    supabase = createClient(config.supabase_url, config.supabase_anon_key, {
      auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: true }
    });
    const { data: { session } } = await supabase.auth.getSession();
    showAuthenticated(Boolean(session));
    supabase.auth.onAuthStateChange((_event, sessionNow) => showAuthenticated(Boolean(sessionNow)));
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/static/sw.js").catch(() => {});
    }
  } catch (error) {
    status(authStatus, error.message || "No se pudo iniciar la aplicación.");
  }
}

authForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  status(authStatus, "Comprobando acceso...");
  const email = document.querySelector("#email").value.trim();
  const password = document.querySelector("#password").value;
  const { error } = await supabase.auth.signInWithPassword({ email, password });
  status(authStatus, error ? error.message : "Sesión iniciada.");
});

document.querySelector("#signup-btn").addEventListener("click", async () => {
  status(authStatus, "Creando tu cuenta...");
  const email = document.querySelector("#email").value.trim();
  const password = document.querySelector("#password").value;
  if (!email || password.length < 8) {
    status(authStatus, "Introduce un correo y una contraseña de al menos 8 caracteres.");
    return;
  }
  const { data, error } = await supabase.auth.signUp({ email, password });
  status(authStatus, error ? error.message :
    (data.session ? "Cuenta creada. Ya puedes conversar." : "Cuenta creada. Revisa tu correo para confirmar el registro."));
});

logoutButton.addEventListener("click", async () => {
  await supabase.auth.signOut();
  resetConversation();
  showAuthenticated(false);
});

document.querySelector("#new-chat").addEventListener("click", resetConversation);

chatForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = messageInput.value.trim();
  if (!text || sendButton.disabled) return;
  const { data: { session } } = await supabase.auth.getSession();
  if (!session) { showAuthenticated(false); return; }

  addBubble(text, "user");
  messageInput.value = "";
  sendButton.disabled = true;
  status(chatStatus, "Alifonso está pensando...");
  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Authorization": `Bearer ${session.access_token}`
      },
      body: JSON.stringify({ message: text, conversation_id: conversationId, mode: modeSelect.value })
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.detail || "No se pudo enviar el mensaje.");
    conversationId = result.conversation_id;
    addBubble(result.reply, "assistant");
    speak(result.reply);
    status(chatStatus, "");
  } catch (error) {
    status(chatStatus, error.message || "Error de conexión.");
  } finally {
    sendButton.disabled = false;
    messageInput.focus();
  }
});

if (micButton) {
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Recognition) {
    micButton.disabled = true;
    micButton.title = "El dictado no está disponible en este navegador.";
  } else {
    const recognition = new Recognition();
    recognition.lang = "es-ES";
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    micButton.addEventListener("click", () => {
      try { recognition.start(); status(chatStatus, "Te escucho..."); }
      catch { status(chatStatus, "El micrófono ya está activo."); }
    });
    recognition.addEventListener("result", event => {
      const transcript = event.results[0][0].transcript;
      messageInput.value = [messageInput.value, transcript].filter(Boolean).join(" ").trim();
      messageInput.focus();
      status(chatStatus, "Dictado preparado. Pulsa Enviar cuando quieras.");
    });
    recognition.addEventListener("error", event => {
      status(chatStatus, event.error === "not-allowed" ? "Da permiso al micrófono en el navegador." : "No se pudo reconocer la voz.");
    });
    recognition.addEventListener("end", () => {
      if (chatStatus.textContent === "Te escucho...") status(chatStatus, "");
    });
  }
}

start();
