"use strict";

// Página «Documentos»: zona de arrastre, archivos elegidos, filtro y orden de la tabla,
// y botones de ingesta desactivados mientras hay una en marcha.

const fileInput = document.getElementById("upload-files");
const dropzone = document.querySelector(".dropzone");
const chosen = document.getElementById("upload-chosen");
const webForm = document.getElementById("web-form");
const docFilter = document.getElementById("doc-filter");
const docTable = document.getElementById("doc-table");
const docCount = document.getElementById("doc-count");
const docNone = document.getElementById("doc-none");

function formatSize(bytes) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1024 / 1024).toFixed(1).replace(".", ",")} MB`;
}

function showChosen() {
  const files = [...fileInput.files];
  chosen.hidden = files.length === 0;
  if (files.length === 0) return chosen.replaceChildren();
  const title = files.length === 1 ? "1 archivo listo para subir" : `${files.length} archivos listos para subir`;
  const list = el("ul", "chosen-list");
  for (const f of files) {
    const li = el("li", "chosen-item");
    li.append(fileBadge(f.name), el("span", "chosen-name", f.name), el("span", "chosen-size", formatSize(f.size)));
    list.appendChild(li);
  }
  chosen.replaceChildren(el("p", "chosen-title", title), list);
}

fileInput.addEventListener("change", showChosen);
for (const type of ["dragenter", "dragover"]) {
  dropzone.addEventListener(type, (e) => {
    e.preventDefault();
    dropzone.classList.add("dragging");
  });
}
// dragleave también salta al pasar sobre un hijo de la zona: solo cuenta si sale de ella.
dropzone.addEventListener("dragleave", (e) => {
  if (!dropzone.contains(e.relatedTarget)) dropzone.classList.remove("dragging");
});
dropzone.addEventListener("drop", () => dropzone.classList.remove("dragging"));
dropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  if (!e.dataTransfer?.files.length) return;
  fileInput.files = e.dataTransfer.files;
  showChosen();
});

// Ingesta en marcha: el fragmento #job lleva hx-trigger; mientras tanto, botones desactivados.
function syncIngestButtons() {
  const running = document.querySelector("#job[hx-trigger]") !== null;
  for (const b of document.querySelectorAll(".ingest-actions button")) b.disabled = running;
}

document.body.addEventListener("htmx:afterSwap", (e) => {
  syncIngestButtons();
  formatTimes(e.target);
});
document.body.addEventListener("htmx:afterRequest", (e) => {
  const form = e.detail.elt;
  if (!e.detail.successful || !(form instanceof HTMLFormElement)) return;
  // /ui/web y /ui/upload responden 200 también al fallar: se vacía solo si algo se guardó.
  if (!e.detail.xhr.responseText.includes("callout-ok")) return;
  form.reset();
  if (form !== webForm) showChosen();
});
syncIngestButtons();

// Tabla: filtro instantáneo y orden por columna.
function filterRows() {
  const rows = [...docTable.tBodies[0].rows];
  const q = docFilter.value.trim().toLowerCase();
  let shown = 0;
  for (const row of rows) {
    const visible = q === "" || row.dataset.name.includes(q) || fileKind(row.dataset.name).startsWith(q);
    row.hidden = !visible;
    if (visible) shown++;
  }
  docCount.textContent = `${shown} de ${rows.length}`;
  docNone.hidden = shown > 0;
}

function sortRows(key, th) {
  const asc = th.getAttribute("aria-sort") !== "ascending";
  for (const other of docTable.tHead.rows[0].cells) other.removeAttribute("aria-sort");
  th.setAttribute("aria-sort", asc ? "ascending" : "descending");
  const value = (row) => (key === "chunks" ? Number(row.dataset.chunks) : row.dataset[key]);
  const rows = [...docTable.tBodies[0].rows].sort((a, b) => {
    const [x, y] = [value(a), value(b)];
    const cmp = typeof x === "number" ? x - y : String(x).localeCompare(String(y), "es");
    return asc ? cmp : -cmp;
  });
  docTable.tBodies[0].append(...rows);
}

if (docTable) {
  docFilter.addEventListener("input", filterRows);
  for (const b of docTable.querySelectorAll("button.sort")) {
    b.addEventListener("click", () => sortRows(b.dataset.sort, b.closest("th")));
  }
}
