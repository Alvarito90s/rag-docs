"use strict";

// Utilidades compartidas por todas las páginas: tema, iconos y fechas.

const THEME_KEY = "docuchat-theme";
const THEME_ORDER = ["auto", "light", "dark"];
const THEME_LABEL = { auto: "automático", light: "claro", dark: "oscuro" };

function currentTheme() {
  const t = document.documentElement.dataset.theme;
  return t === "light" || t === "dark" ? t : "auto";
}

function applyTheme(theme) {
  if (theme === "auto") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = theme;
  try {
    if (theme === "auto") localStorage.removeItem(THEME_KEY);
    else localStorage.setItem(THEME_KEY, theme);
  } catch (e) {
    /* sin almacenamiento: el tema dura hasta recargar */
  }
  const toggle = document.getElementById("theme-toggle");
  if (toggle) {
    const next = THEME_ORDER[(THEME_ORDER.indexOf(theme) + 1) % THEME_ORDER.length];
    const label = `Tema: ${THEME_LABEL[theme]} (pulsa para ${THEME_LABEL[next]})`;
    toggle.setAttribute("aria-label", label);
    toggle.title = label;
    toggle.dataset.choice = theme;
  }
}

// <svg class="icon"><use href="#i-name"></svg> para elementos creados desde JS.
// El parser HTML pone el espacio de nombres SVG solo; name y cls son siempre literales.
function icon(name, cls = "") {
  const tpl = document.createElement("template");
  const klass = cls ? `icon ${cls}` : "icon";
  tpl.innerHTML = `<svg class="${klass}" aria-hidden="true" focusable="false"><use href="#i-${name}"></use></svg>`;
  return tpl.content.firstChild;
}

function el(tag, cls, text) {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
}

// Extensión → clase de la micro-etiqueta de formato (ft-pdf, ft-web…).
function fileKind(source) {
  if (source.startsWith("web/")) return "web";
  const dot = source.lastIndexOf(".");
  return dot === -1 ? "txt" : source.slice(dot + 1).toLowerCase();
}

function fileBadge(source) {
  const kind = fileKind(source);
  const badge = el("span", `ft ft-${kind}`);
  badge.setAttribute("aria-hidden", "true");
  if (kind === "web") badge.appendChild(icon("globe"));
  else badge.textContent = kind;
  return badge;
}

const DATE_FORMAT = new Intl.DateTimeFormat("es-ES", { dateStyle: "medium", timeStyle: "short" });

// <time datetime="ISO"> → «23 nov 2026, 14:55» en la zona local; el ISO queda en title.
function formatTimes(root = document) {
  for (const t of root.querySelectorAll("time[datetime]")) {
    const date = new Date(t.getAttribute("datetime"));
    if (!Number.isNaN(date.getTime())) t.textContent = DATE_FORMAT.format(date);
  }
}

document.getElementById("theme-toggle")?.addEventListener("click", () => {
  const theme = currentTheme();
  applyTheme(THEME_ORDER[(THEME_ORDER.indexOf(theme) + 1) % THEME_ORDER.length]);
});
applyTheme(currentTheme());
formatTimes();
