(() => {
"use strict";
const el = id => document.getElementById(id);
let pending = null;
let busy = false;

function state(message) {
  el("status").textContent = message;
}
function working(flag) {
  busy = flag;
  el("start").disabled = flag;
  el("approve").disabled = flag;
}
function display(text) {
  const output = el("output");
  output.replaceChildren();
  const regex = /https:\/\/github\.com\/[^\s)]+/g;
  let offset = 0;
  for (const match of text.matchAll(regex)) {
    output.append(document.createTextNode(text.slice(offset, match.index)));
    const a = document.createElement("a");
    a.href = match[0];
    a.textContent = match[0];
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    output.append(a);
    offset = match.index + match[0].length;
  }
  output.append(document.createTextNode(text.slice(offset)));
}
async function post(url, data) {
  const response = await fetch(url, {
    method: "POST",
    headers: {"Content-Type":"application/json"},
    body: JSON.stringify(data),
    credentials: "same-origin"
  });
  const result = await response.json();
  if (!response.ok) {
    throw new Error(typeof result.detail === "string"
      ? result.detail : "HTTP " + response.status);
  }
  return result;
}
el("start").addEventListener("click", async () => {
  if (busy) return;
  pending = null;
  el("approval").classList.add("hidden");
  const question = el("question").value.trim();
  if (!question) { state("Enter a question."); return; }
  working(true);
  try {
    if (el("mode").value === "fast") {
      state("Preparing GitHub request...");
      const data = await post("/github-fast/prepare", {question});
      pending = data;
      el("approval-question").textContent = data.question;
      el("approval").classList.remove("hidden");
      state("Approval required. No GitHub analysis has run yet.");
    } else {
      state("Waiting for Ollama...");
      const data = await post("/chat", {message:question});
      display(String(data.response ?? ""));
      el("metadata").textContent = "Ollama response / Not source verified";
      state("Chat completed");
    }
  } catch (error) {
    state("Error: " + error.message);
  } finally {
    working(false);
  }
});
el("approve").addEventListener("click", async () => {
  if (busy || !pending) return;
  const task = pending;
  pending = null;
  el("approval").classList.add("hidden");
  working(true);
  state("Reading GitHub and analyzing AST...");
  try {
    const data = await post("/github-fast/execute", {
      task_id:task.task_id,
      confirmation:task.confirmation,
      language:document.getElementById("site-language").value
    });
    display(String(data.answer ?? data.reason ?? data.error ?? ""));
    el("metadata").textContent =
      "Status: " + data.status +
      " / Model called: " + String(data.model_called) +
      " / Duration: " + String(data.elapsed_ms ?? "?") + " ms" +
      " / Static analysis only";
    state(data.status === "success" ? "Analysis completed" : "Analysis not completed");
  } catch (error) {
    state("Error: " + error.message);
  } finally {
    working(false);
  }
});
el("deny").addEventListener("click", () => {
  pending = null;
  el("approval").classList.add("hidden");
  state("Request cancelled. No GitHub analysis executed.");
});
el("clear").addEventListener("click", () => {
  pending = null;
  el("approval").classList.add("hidden");
  display("");
  el("metadata").textContent = "No analysis executed";
  state("Ready");
});
})();


/* HEADER_LANGUAGE_SELECTOR_V1 */
(() => {
  "use strict";

  const translations = {
    ko: {
      language: "\uC5B8\uC5B4",
      workspace: "AI Agent \uC791\uC5C5 \uACF5\uAC04",
      mode: "\uBD84\uC11D \uBAA8\uB4DC",
      question: "\uC9C8\uBB38 \uC785\uB825",
      fast: "\uBE60\uB978 GitHub \uBD84\uC11D (AST)",
      chat: "Ollama AI \uCC44\uD305",
      start: "\uBD84\uC11D \uC2DC\uC791",
      clear: "\uACB0\uACFC \uCD08\uAE30\uD654",
      result: "\uBD84\uC11D \uACB0\uACFC",
      approval: "GitHub \uC870\uD68C \uC2B9\uC778",
      approve: "\uC2B9\uC778 \uBC0F \uC2E4\uD589",
      deny: "\uCDE8\uC18C",
      ready: "\uC900\uBE44 \uC644\uB8CC"
    },
    en: {
      language: "Language",
      workspace: "AI Agent Workspace",
      mode: "Analysis mode",
      question: "Your question",
      fast: "GitHub Fast Path (AST)",
      chat: "Ollama AI Chat",
      start: "Start analysis",
      clear: "Clear results",
      result: "Analysis result",
      approval: "GitHub access approval",
      approve: "Approve and execute",
      deny: "Cancel",
      ready: "Ready"
    },
    ja: {
      language: "\u8A00\u8A9E",
      workspace: "AI Agent \u30EF\u30FC\u30AF\u30B9\u30DA\u30FC\u30B9",
      mode: "\u89E3\u6790\u30E2\u30FC\u30C9",
      question: "\u8CEA\u554F\u5165\u529B",
      fast: "GitHub \u9AD8\u901F\u89E3\u6790 (AST)",
      chat: "Ollama AI \u30C1\u30E3\u30C3\u30C8",
      start: "\u89E3\u6790\u958B\u59CB",
      clear: "\u7D50\u679C\u3092\u30AF\u30EA\u30A2",
      result: "\u89E3\u6790\u7D50\u679C",
      approval: "GitHub \u30A2\u30AF\u30BB\u30B9\u627F\u8A8D",
      approve: "\u627F\u8A8D\u3057\u3066\u5B9F\u884C",
      deny: "\u30AD\u30E3\u30F3\u30BB\u30EB",
      ready: "\u6E96\u5099\u5B8C\u4E86"
    }
  };

  const $ = id => document.getElementById(id);
  const picker = $("site-language");
  if (!picker) return;

  function setText(selector, value) {
    const node = document.querySelector(selector);
    if (node) node.textContent = value;
  }

  function applyLanguage(language) {
    const t = translations[language];
    if (!t) return;

    document.documentElement.lang = language;

    $("language-label").textContent = t.language;
    $("start").textContent = t.start;
    $("clear").textContent = t.clear;
    $("approve").textContent = t.approve;
    $("deny").textContent = t.deny;

    setText("main section:first-child h2", t.workspace);
    setText('label[for="mode"]', t.mode);
    setText('label[for="question"]', t.question);
    setText('option[value="fast"]', t.fast);
    setText('option[value="chat"]', t.chat);
    setText("main section:nth-child(2) h2", t.result);
    setText("#approval h2", t.approval);

    if ($("status").textContent === "Ready" ||
        $("status").textContent === "\uC900\uBE44 \uC644\uB8CC" ||
        $("status").textContent === "\u6E96\u5099\u5B8C\u4E86") {
      $("status").textContent = t.ready;
    }

    picker.value = language;
  }

  picker.addEventListener("change", () => {
    applyLanguage(picker.value);
  });

  applyLanguage("ko");
})();

/* GITHUB_RESULT_LANGUAGE_V2 */
