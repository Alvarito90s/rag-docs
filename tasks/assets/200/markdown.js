"use strict";

// Markdown → HTML seguro y sin dependencias (respuestas del LLM e historial).
// Todo el texto se escapa ANTES de aplicar el formato: el resultado nunca contiene
// HTML que venga del modelo. Soporta encabezados, negritas, cursivas, tachado,
// código en línea y cercado, citas, reglas, tablas GFM, enlaces http(s) y listas anidadas.

const MD_LIST_RE = /^(\s*)([-*+]|\d{1,9}[.)])\s+(.*)$/;
const MD_FENCE_RE = /^\s*(```|~~~)\s*([\w+-]*)/;
const MD_HEADING_RE = /^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$/;
const MD_HR_RE = /^\s{0,3}([-*_])(\s*\1){2,}\s*$/;
const MD_QUOTE_RE = /^\s{0,3}>\s?/;
const MD_TABLE_SEP_RE = /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/;

function mdEscape(text) {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function mdIndent(line) {
  return line.match(/^\s*/)[0].replace(/\t/g, "    ").length;
}

function mdInline(text) {
  // Código y enlaces se apartan antes del formato para que * y _ de dentro no se toquen.
  const held = [];
  const hold = (html) => {
    held.push(html);
    return `\u0000${held.length - 1}\u0000`;
  };
  const link = (url, label) => hold(`<a href="${url}" target="_blank" rel="noopener noreferrer">${label}</a>`);
  let html = mdEscape(text)
    .replace(/`([^`\n]+)`/g, (_, code) => hold(`<code>${code}</code>`))
    .replace(/\[([^\]\n]+)\]\((https?:\/\/[^\s)]+)\)/g, (_, label, url) => link(url, label))
    .replace(/(^|[\s(])(https?:\/\/(?:[^\s<&]|&amp;)*(?:[^\s<&.,;:!?)\]]|&amp;))/g, (_, pre, url) => pre + link(url, url));
  html = html
    .replace(/\*\*\*(?=\S)([^\n]*?\S)\*\*\*/g, "<strong><em>$1</em></strong>")
    .replace(/\*\*(?=\S)([^\n]*?\S)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^\w])__(?=\S)([^\n]*?\S)__(?!\w)/g, "$1<strong>$2</strong>")
    .replace(/(^|[^*\w])\*(?=[^\s*])([^*\n]*?[^\s*])?\*(?!\*)/g, (m, pre, body) =>
      body === undefined ? m : `${pre}<em>${body}</em>`,
    )
    .replace(/(^|[^\w])_(?=\S)([^_\n]*?\S)_(?!\w)/g, "$1<em>$2</em>")
    .replace(/~~(?=\S)([^\n]*?\S)~~/g, "<del>$1</del>")
    .replace(/\n/g, "<br>");
  // Dos pasadas: un enlace puede contener código apartado antes.
  for (let k = 0; k < 2; k++) html = html.replace(/\u0000(\d+)\u0000/g, (_, i) => held[Number(i)]);
  return html;
}

function mdCells(line) {
  let row = line.trim();
  if (row.startsWith("|")) row = row.slice(1);
  if (row.endsWith("|") && !row.endsWith("\\|")) row = row.slice(0, -1);
  return row.split(/(?<!\\)\|/).map((c) => c.trim().replace(/\\\|/g, "|"));
}

function mdTable(lines, i) {
  const head = mdCells(lines[i]);
  const aligns = mdCells(lines[i + 1]).map((c) =>
    c.startsWith(":") && c.endsWith(":") ? "center" : c.endsWith(":") ? "right" : "",
  );
  const cell = (tag, text, k) => {
    const align = aligns[k] ? ` style="text-align:${aligns[k]}"` : "";
    return `<${tag}${align}>${mdInline(text)}</${tag}>`;
  };
  let html = `<div class="table-wrap"><table><thead><tr>${head.map((c, k) => cell("th", c, k)).join("")}</tr></thead><tbody>`;
  i += 2;
  while (i < lines.length && lines[i].includes("|") && lines[i].trim() !== "") {
    const cells = mdCells(lines[i]);
    html += `<tr>${head.map((_, k) => cell("td", cells[k] || "", k)).join("")}</tr>`;
    i++;
  }
  return [`${html}</tbody></table></div>`, i];
}

function mdList(lines, i) {
  const first = MD_LIST_RE.exec(lines[i]);
  const indent = mdIndent(first[1]);
  const ordered = /\d/.test(first[2]);
  const items = [];
  while (i < lines.length) {
    const m = MD_LIST_RE.exec(lines[i]);
    if (!m || mdIndent(m[1]) !== indent || /\d/.test(m[2]) !== ordered) break;
    const body = [m[3]];
    let loose = false;
    i++;
    while (i < lines.length) {
      const line = lines[i];
      if (line.trim() === "") {
        let j = i + 1;
        while (j < lines.length && lines[j].trim() === "") j++;
        const sibling = j < lines.length ? MD_LIST_RE.exec(lines[j]) : null;
        const sameList = sibling && mdIndent(sibling[1]) === indent && /\d/.test(sibling[2]) === ordered;
        if (sameList) {
          i = j; // línea en blanco entre elementos: la lista sigue
          break;
        }
        if (j < lines.length && mdIndent(lines[j]) > indent) {
          loose = true;
          body.push("");
          i++;
          continue;
        }
        break;
      }
      const inner = MD_LIST_RE.exec(line);
      if (inner && mdIndent(inner[1]) <= indent) break;
      if (!inner && mdIndent(line) <= indent && mdIsBlockStart(lines, i)) break;
      body.push(line);
      i++;
    }
    const rest = body.slice(1);
    const pad = Math.min(...rest.filter((l) => l.trim()).map(mdIndent), 99);
    const dedented = rest.map((l) => l.replace(/\t/g, "    ").slice(pad === 99 ? 0 : pad));
    let html = mdBlocks([body[0], ...dedented]);
    if (!loose) html = html.replace(/^<p>([\s\S]*?)<\/p>/, "$1");
    items.push(`<li>${html}</li>`);
  }
  const tag = ordered ? "ol" : "ul";
  const start = ordered && Number.parseInt(first[2], 10) !== 1 ? ` start="${Number.parseInt(first[2], 10)}"` : "";
  return [`<${tag}${start}>${items.join("")}</${tag}>`, i];
}

function mdIsBlockStart(lines, i) {
  const line = lines[i];
  return (
    MD_FENCE_RE.test(line) ||
    MD_HEADING_RE.test(line) ||
    MD_HR_RE.test(line) ||
    MD_QUOTE_RE.test(line) ||
    MD_LIST_RE.test(line) ||
    (line.includes("|") && i + 1 < lines.length && MD_TABLE_SEP_RE.test(lines[i + 1]))
  );
}

function mdBlocks(lines) {
  const out = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (line.trim() === "") {
      i++;
      continue;
    }
    const fence = MD_FENCE_RE.exec(line);
    if (fence) {
      const code = [];
      i++;
      while (i < lines.length && !lines[i].trim().startsWith(fence[1])) code.push(lines[i++]);
      i++;
      const lang = fence[2] ? ` class="language-${fence[2]}"` : "";
      out.push(`<pre><code${lang}>${mdEscape(code.join("\n"))}</code></pre>`);
      continue;
    }
    const heading = MD_HEADING_RE.exec(line);
    if (heading) {
      const level = Math.min(6, heading[1].length + 2); // el h1/h2 de la página van antes
      out.push(`<h${level}>${mdInline(heading[2])}</h${level}>`);
      i++;
    } else if (MD_HR_RE.test(line)) {
      out.push("<hr>");
      i++;
    } else if (MD_QUOTE_RE.test(line)) {
      const quote = [];
      while (i < lines.length && MD_QUOTE_RE.test(lines[i])) quote.push(lines[i++].replace(MD_QUOTE_RE, ""));
      out.push(`<blockquote>${mdBlocks(quote)}</blockquote>`);
    } else if (line.includes("|") && i + 1 < lines.length && MD_TABLE_SEP_RE.test(lines[i + 1])) {
      const [html, next] = mdTable(lines, i);
      out.push(html);
      i = next;
    } else if (MD_LIST_RE.test(line)) {
      const [html, next] = mdList(lines, i);
      out.push(html);
      i = next;
    } else {
      const para = [line.trim()];
      i++;
      while (i < lines.length && lines[i].trim() !== "" && !mdIsBlockStart(lines, i)) para.push(lines[i++].trim());
      out.push(`<p>${mdInline(para.join("\n"))}</p>`);
    }
  }
  return out.join("");
}

// streaming=true cierra marcas a medio escribir (** o ```) para no enseñar asteriscos sueltos.
function renderMarkdown(text, streaming = false) {
  let src = String(text || "").replace(/\r\n?/g, "\n");
  if (streaming) {
    if (((src.match(/```/g) || []).length & 1) === 1) src += "\n```";
    else if (((src.match(/\*\*/g) || []).length & 1) === 1) src = src.replace(/\*\*(?![\s\S]*\*\*)/, "");
  }
  return mdBlocks(src.split("\n"));
}
