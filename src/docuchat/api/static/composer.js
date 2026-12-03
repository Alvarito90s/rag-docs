"use strict";

// Composer de «Preguntar»: estado ocupado, altura automática, documento anclado,
// sugerencias y copiar la respuesta. Usa las constantes de app.js (se ejecuta después).

function setBusy(busy) {
  button.disabled = busy;
  button.classList.toggle("is-busy", busy);
  askLabel.textContent = busy ? "Pensando…" : "Preguntar";
  result.setAttribute("aria-busy", String(busy));
}

function autosize() {
  question.style.height = "auto";
  question.style.height = `${Math.min(question.scrollHeight + 2, 220)}px`;
  questionClear.hidden = question.value === "";
}

function initComposer() {
  question.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      form.requestSubmit();
    }
  });
  question.addEventListener("input", autosize);
  questionClear.addEventListener("click", () => {
    question.value = "";
    autosize();
    question.focus();
  });

  function syncPin() {
    if (!pin) return;
    pinControl.classList.toggle("pinned", pin.value !== "");
    pinClear.hidden = pin.value === "";
  }
  pin?.addEventListener("change", syncPin);
  pinClear?.addEventListener("click", () => {
    pin.value = "";
    syncPin();
    pin.focus();
  });

  suggestions?.addEventListener("click", (e) => {
    const chipButton = e.target.closest("button.chip");
    if (!chipButton) return;
    question.value = chipButton.textContent.trim();
    autosize();
    question.focus();
    question.setSelectionRange(question.value.length, question.value.length);
  });

  let copyTimer = 0;
  copyButton.addEventListener("click", async () => {
    if (!lastDone) return;
    let ok = true;
    try {
      await navigator.clipboard.writeText(lastDone.text);
    } catch (err) {
      const tmp = el("textarea");
      tmp.value = lastDone.text;
      document.body.appendChild(tmp);
      tmp.select();
      ok = document.execCommand("copy");
      tmp.remove();
    }
    if (!ok) return;
    copyButton.classList.add("done");
    copyButton.querySelector("span").textContent = "Copiado";
    clearTimeout(copyTimer);
    copyTimer = setTimeout(() => {
      copyButton.classList.remove("done");
      copyButton.querySelector("span").textContent = "Copiar respuesta";
    }, 2000);
  });
  syncPin();
  autosize();
}
