"use strict";

// Página «Texto indexado»: filtra los fragmentos al escribir y resalta lo buscado.

const chunkFilter = document.getElementById("chunk-filter");
const chunkCount = document.getElementById("chunk-count");
const chunkNone = document.getElementById("chunk-none");
const toTop = document.getElementById("to-top");
const chunkCards = [...document.querySelectorAll("#chunks .chunk")];

function foldText(text) {
  return text.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

// Texto original de cada parte resaltable, para restaurarlo al cambiar la búsqueda.
const originals = new Map();
for (const card of chunkCards) {
  for (const node of card.querySelectorAll(".evidence-text, .context-block, .badge-heading")) {
    originals.set(node, node.textContent);
  }
}

// <mark> en cada aparición de q (sin distinguir tildes ni mayúsculas); el plegado NFD
// conserva la longitud salvo en las letras con tilde, así que se compara letra a letra.
function markText(node, text, q) {
  const folded = [...text].map((ch) => foldText(ch));
  const frag = document.createDocumentFragment();
  let i = 0;
  let plain = "";
  const chars = [...text];
  while (i < chars.length) {
    let j = i;
    let acc = "";
    while (j < chars.length && acc.length < q.length) acc += folded[j++];
    while (acc === q && j < chars.length && folded[j] === "") j++; // tildes combinadas
    if (acc === q) {
      if (plain) frag.append(plain);
      plain = "";
      frag.append(el("mark", "", chars.slice(i, j).join("")));
      i = j;
    } else {
      plain += chars[i++];
    }
  }
  if (plain) frag.append(plain);
  node.replaceChildren(frag);
}

function applyFilter() {
  const q = foldText(chunkFilter.value.trim());
  let shown = 0;
  for (const card of chunkCards) {
    let match = q === "";
    for (const node of card.querySelectorAll(".evidence-text, .context-block, .badge-heading")) {
      const text = originals.get(node);
      if (q && foldText(text).includes(q)) {
        match = true;
        markText(node, text, q);
      } else node.textContent = text;
    }
    card.hidden = !match;
    if (match) shown++;
  }
  chunkCount.textContent = `Mostrando ${shown} de ${chunkCards.length} fragmentos`;
  chunkNone.hidden = shown > 0;
}

let filterTimer = 0;
chunkFilter.addEventListener("input", () => {
  clearTimeout(filterTimer);
  filterTimer = setTimeout(applyFilter, 80);
});

window.addEventListener("scroll", () => {
  toTop.hidden = window.scrollY < 800;
}, { passive: true });
toTop.addEventListener("click", () => {
  window.scrollTo({ top: 0, behavior: "smooth" });
  chunkFilter.focus({ preventScroll: true });
});
