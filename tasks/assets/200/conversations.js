"use strict";

// Modo conversación (specs 160 y 161): hilo, conversaciones guardadas y panel lateral.
// Se carga antes que app.js y usa sus constantes en tiempo de ejecución.

const conversation = document.getElementById("conversation");
const thread = document.getElementById("thread");
const newConversation = document.getElementById("new-conversation");
const saved = document.getElementById("saved");
const savedList = document.getElementById("saved-list");
const savedEmpty = document.getElementById("saved-empty");
const sidebar = document.getElementById("sidebar");
const sidebarToggle = document.getElementById("sidebar-toggle");
const sidebarBackdrop = document.getElementById("sidebar-backdrop");

// Las citas de turnos anteriores ya no enlazan a nada: se quitan del hilo.
function stripCitations(text) {
  return text.replace(/\s*\[\d+(?:\s*[,;]\s*\d+)*\]/g, "");
}

function renderThread() {
  thread.innerHTML = "";
  for (const turn of history) {
    const li = el("li", "turn");
    const a = el("div", "turn-a prose");
    a.innerHTML = renderMarkdown(stripCitations(turn.answer));
    li.append(el("p", "turn-q", turn.question), a);
    thread.appendChild(li);
  }
  syncThreadLayout();
}

// Con hilo, el composer baja y queda fijo abajo para encadenar preguntas.
function syncThreadLayout() {
  layout.classList.toggle("has-thread", conversationOn && (history.length > 0 || !result.hidden));
}

function finishTurn(text) {
  history.push({ question: text, answer: lastDone.text });
  conversation.hidden = false;
  question.value = "";
  autosize();
  if (lastDone.conversation_id) {
    setConversationId(lastDone.conversation_id);
    refreshSaved();
  }
}

function setConversationId(id) {
  conversationId = id;
  window.history.replaceState(null, "", id ? `/?c=${encodeURIComponent(id)}` : "/");
  for (const li of savedList.children) li.classList.toggle("current", li.dataset.id === id);
}

function formatWhen(iso) {
  const date = new Date(iso);
  return date.toLocaleString("es-ES", { dateStyle: "short", timeStyle: "short" });
}

function savedRow(c) {
  const li = el("li", "saved-row");
  li.dataset.id = c.id;
  li.classList.toggle("current", c.id === conversationId);
  const open = el("button", "saved-open");
  open.type = "button";
  open.title = c.title;
  const when = `${formatWhen(c.updated_at)} · ${c.turns} ${c.turns === 1 ? "turno" : "turnos"}`;
  open.append(el("span", "saved-title", c.title), el("span", "saved-when", when));
  open.addEventListener("click", () => openConversation(c.id));
  const actions = el("div", "saved-actions");
  const del = el("button", "saved-del");
  del.type = "button";
  del.setAttribute("aria-label", `Borrar «${c.title}»`);
  del.title = "Borrar";
  del.append(icon("trash"), el("span", "", "Borrar"));
  del.addEventListener("click", () => askDelete(li, actions, c));
  actions.appendChild(del);
  li.append(open, actions);
  return li;
}

// Confirmación en dos pasos dentro de la propia fila (sin diálogo nativo).
function askDelete(li, actions, c) {
  const original = [...actions.childNodes];
  const yes = el("button", "confirm-yes", "Sí");
  const no = el("button", "confirm-no", "No");
  yes.type = no.type = "button";
  yes.setAttribute("aria-label", `Sí, borrar «${c.title}»`);
  actions.replaceChildren(el("span", "confirm-q", "¿Borrar?"), yes, no);
  li.classList.add("confirming");
  no.focus();
  no.addEventListener("click", () => {
    actions.replaceChildren(...original);
    li.classList.remove("confirming");
    original[0].focus();
  });
  yes.addEventListener("click", () => deleteConversation(c.id));
}

async function refreshSaved() {
  const response = await fetch("/api/conversations");
  if (!response.ok) return;
  const list = await response.json();
  savedList.replaceChildren(...list.map(savedRow));
  saved.hidden = list.length === 0;
  savedEmpty.hidden = list.length > 0;
}

async function openConversation(id) {
  errorBox.hidden = true;
  const response = await fetch(`/api/conversations/${encodeURIComponent(id)}`);
  if (!response.ok) {
    showError(response.status === 404 ? "la conversación ya no existe" : `HTTP ${response.status}`);
    setConversationId(null);
    return;
  }
  const data = await response.json();
  history = data.turns.map((t) => ({ question: t.question, answer: t.answer }));
  if (suggestions) suggestions.hidden = true;
  conversation.hidden = history.length === 0;
  result.hidden = true;
  renderThread();
  hideEvidence();
  setConversationId(id);
  closeDrawer();
  question.value = "";
  autosize();
  question.focus();
}

async function deleteConversation(id) {
  const response = await fetch(`/api/conversations/${encodeURIComponent(id)}`, { method: "DELETE" });
  if (!response.ok && response.status !== 404) {
    showError(`HTTP ${response.status}`);
    return;
  }
  if (id === conversationId) resetConversation();
  await refreshSaved();
}

function resetConversation() {
  history = [];
  setConversationId(null);
  renderThread();
  conversation.hidden = true;
  result.hidden = true;
  errorBox.hidden = true;
  queryLine.hidden = true;
  currentQuestionLine.hidden = true;
  hideEvidence();
  syncThreadLayout();
  if (suggestions) suggestions.hidden = false;
  closeDrawer();
  question.value = "";
  autosize();
  question.focus();
}

// Panel lateral: fijo a la izquierda si hay sitio; si no (móvil, o evidencia abierta
// por debajo de 1360 px), cajón flotante que se abre con el botón de la cabecera.
function sidebarRoomy() {
  const w = window.innerWidth;
  return w > 960 && !(document.body.classList.contains("evidence-open") && w < 1360);
}

function syncSidebar() {
  if (!conversationOn || !sidebarToggle) return;
  const body = document.body.classList;
  const roomy = sidebarRoomy();
  if (roomy) body.remove("drawer-open");
  const visible = roomy ? !body.contains("sidebar-collapsed") : body.contains("drawer-open");
  sidebarToggle.setAttribute("aria-expanded", String(visible));
  sidebarBackdrop.hidden = roomy || !visible;
  sidebar.inert = !visible;
}

function toggleSidebar() {
  if (sidebarRoomy()) document.body.classList.toggle("sidebar-collapsed");
  else if (document.body.classList.contains("drawer-open")) return closeDrawer(true);
  else document.body.classList.add("drawer-open");
  syncSidebar();
  if (document.body.classList.contains("drawer-open")) newConversation.focus();
}

// returnFocus: al cerrar con Esc, el fondo o el botón, el foco vuelve al botón de la cabecera.
function closeDrawer(returnFocus = false) {
  if (!document.body.classList.contains("drawer-open")) return;
  document.body.classList.remove("drawer-open");
  syncSidebar();
  if (returnFocus) sidebarToggle.focus();
}

function initConversations() {
  newConversation.addEventListener("click", resetConversation);
  if (!conversationOn) return;
  sidebarToggle.addEventListener("click", toggleSidebar);
  sidebarBackdrop.addEventListener("click", () => closeDrawer(true));
  window.addEventListener("resize", syncSidebar);
  syncSidebar();
  // Al cargar: lista de conversaciones guardadas y, con /?c=<id>, la conversación abierta.
  const initial = new URLSearchParams(window.location.search).get("c");
  if (initial) openConversation(initial).then(refreshSaved);
  else refreshSaved();
}
