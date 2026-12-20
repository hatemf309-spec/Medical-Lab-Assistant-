"use strict";

(function () {
  const API_URL = "/chat"; // same origin as the FastAPI server that serves this page
  const MAX_HISTORY = 12; // number of previous messages sent for context

  const messagesEl = document.getElementById("messages");
  const form = document.getElementById("chat-form");
  const input = document.getElementById("input");
  const sendBtn = document.getElementById("send-btn");
  const clearBtn = document.getElementById("clear-btn");
  const counter = document.getElementById("counter");
  const exampleButtons = document.querySelectorAll(".example");

  let history = []; // [{role: "user"|"assistant", content: string}]
  let busy = false;

  const WELCOME =
    "Hello! I'm the Medical Lab Assistant. I can explain common lab tests such as CBC, " +
    "hemoglobin, glucose, ESR, vitamin D and cholesterol, define medical terms in simple English, " +
    "and compare two tests.\n\n" +
    "**Important:** I give educational information only. I can't diagnose conditions or advise on treatment. " +
    "Please talk to a healthcare professional about your own results.";

  // ---- safe rendering: escape first, then apply a tiny subset of markdown ----
  function escapeHtml(s) {
    return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function inline(s) {
    return escapeHtml(s)
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/(^|[^*])\*(?!\s)(.+?)\*(?!\*)/g, "$1<em>$2</em>");
  }

  function renderMarkdownLite(text) {
    const lines = text.replace(/\r\n/g, "\n").split("\n");
    let html = "";
    let inList = false;
    let para = [];
    const flushPara = () => {
      if (para.length) { html += "<p>" + para.join("<br>") + "</p>"; para = []; }
    };
    for (const raw of lines) {
      const line = raw.trimEnd();
      const bullet = line.match(/^\s*(?:[-*\u2022]|\d+\.)\s+(.*)$/);
      if (bullet) {
        flushPara();
        if (!inList) { html += "<ul>"; inList = true; }
        html += "<li>" + inline(bullet[1]) + "</li>";
      } else if (line.trim() === "") {
        flushPara();
        if (inList) { html += "</ul>"; inList = false; }
      } else {
        if (inList) { html += "</ul>"; inList = false; }
        para.push(inline(line.replace(/^#{1,6}\s+/, "")));
      }
    }
    flushPara();
    if (inList) html += "</ul>";
    return html;
  }

  // ---- DOM helpers ----
  function scrollToBottom() { messagesEl.scrollTop = messagesEl.scrollHeight; }

  function addMessage(kind, text, references) {
    const div = document.createElement("div");
    div.className = "msg " + kind;
    if (kind === "user" || kind === "error") {
      div.textContent = text;
    } else {
      div.innerHTML = renderMarkdownLite(text);
      if (references && references.length) {
        const refs = document.createElement("div");
        refs.className = "refs";
        const title = document.createElement("div");
        title.className = "refs-title";
        title.textContent = "Educational references (MedlinePlus):";
        refs.appendChild(title);
        references.forEach((r) => {
          if (typeof r.url !== "string" || !/^https:\/\//.test(r.url)) return;
          const a = document.createElement("a");
          a.href = r.url;
          a.target = "_blank";
          a.rel = "noopener noreferrer";
          a.textContent = r.title;
          const row = document.createElement("div");
          row.appendChild(a);
          refs.appendChild(row);
        });
        div.appendChild(refs);
      }
    }
    messagesEl.appendChild(div);
    scrollToBottom();
    return div;
  }

  function addTyping() {
    const div = document.createElement("div");
    div.className = "msg ai";
    div.id = "typing";
    div.setAttribute("aria-label", "Assistant is typing");
    div.innerHTML = '<span class="typing"><span></span><span></span><span></span></span>';
    messagesEl.appendChild(div);
    scrollToBottom();
  }

  function removeTyping() {
    const t = document.getElementById("typing");
    if (t) t.remove();
  }

  function setBusy(state) {
    busy = state;
    sendBtn.disabled = state;
    input.disabled = state;
    exampleButtons.forEach((b) => (b.disabled = state));
    sendBtn.textContent = state ? "Thinking..." : "Send";
    if (!state) input.focus();
  }

  function autoGrow() {
    input.style.height = "auto";
    input.style.height = Math.min(input.scrollHeight, 140) + "px";
    counter.textContent = input.value.length + " / " + input.maxLength;
  }

  function showWelcome() {
    messagesEl.innerHTML = "";
    addMessage("ai", WELCOME);
  }

  // ---- networking ----
  async function sendMessage(text) {
    text = (text || "").trim();
    if (!text || busy) return;

    addMessage("user", text);
    input.value = "";
    autoGrow();
    setBusy(true);
    addTyping();

    try {
      const res = await fetch(API_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: text, history: history.slice(-MAX_HISTORY) }),
      });

      let data = null;
      try { data = await res.json(); } catch (_) { /* non-JSON error body */ }

      if (!res.ok) {
        const detail = data && typeof data.detail === "string" ? data.detail : "Request failed (HTTP " + res.status + ").";
        throw new Error(detail);
      }

      removeTyping();
      addMessage("ai", data.reply, data.references);
      history.push({ role: "user", content: text });
      history.push({ role: "assistant", content: data.reply });
    } catch (err) {
      removeTyping();
      const offline = err && err.name === "TypeError"; // fetch network failure
      addMessage("error", offline
        ? "Could not reach the server. Make sure the backend is running and try again."
        : err.message);
    } finally {
      setBusy(false);
    }
  }

  // ---- events ----
  form.addEventListener("submit", (e) => { e.preventDefault(); sendMessage(input.value); });

  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      sendMessage(input.value);
    }
  });
  input.addEventListener("input", autoGrow);

  exampleButtons.forEach((b) => b.addEventListener("click", () => sendMessage(b.dataset.q)));

  clearBtn.addEventListener("click", () => {
    if (busy) return;
    history = [];
    showWelcome();
  });

  showWelcome();
  autoGrow();
})();
