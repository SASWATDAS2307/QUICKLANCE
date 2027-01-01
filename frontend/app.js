const API_BASE = window.location.origin.startsWith("http")
  ? ""
  : "http://127.0.0.1:1863";

let currentData = null;

const requestTextEl = document.getElementById("requestText");
const fileInputEl = document.getElementById("fileInput");
const fileNameEl = document.getElementById("fileName");
const analyzeBtnEl = document.getElementById("analyzeBtn");
const errorBannerEl = document.getElementById("errorBanner");
const originalTextViewEl = document.getElementById("originalTextView");
const itemsListEl = document.getElementById("itemsList");
const briefEditorEl = document.getElementById("briefEditor");
const aiReplyEditorEl = document.getElementById("aiReplyEditor");
const questionsListEl = document.getElementById("questionsList");
const typeBadgeWrapEl = document.getElementById("typeBadgeWrap");
const detectedTypeBadgeEl = document.getElementById("detectedTypeBadge");
const manualTypeSelectEl = document.getElementById("manualTypeSelect");

// Reset manual override when user edits text or picks a new file
if (requestTextEl) {
  requestTextEl.addEventListener("input", () => {
    manualTypeSelectEl.value = "";
  });
}

if (fileInputEl) {
  // File picker display + immediate visual feedback & auto-analyze
  fileInputEl.addEventListener("change", () => {
    const file = fileInputEl.files[0];
    fileNameEl.textContent = file ? `${file.name} (${Math.max(1, Math.round(file.size / 1024))} KB)` : "No file selected";
    manualTypeSelectEl.value = "";
    if (file) {
      runAnalyze();
    }
  });
}

// Drag-and-drop .pdf / .txt support on input bar
const inputBarEl = document.querySelector(".input-bar");
if (inputBarEl && fileInputEl) {
  ["dragenter", "dragover"].forEach((evt) => {
    inputBarEl.addEventListener(evt, (e) => {
      e.preventDefault();
      inputBarEl.classList.add("drag-over");
    });
  });
  ["dragleave", "drop"].forEach((evt) => {
    inputBarEl.addEventListener(evt, (e) => {
      e.preventDefault();
      inputBarEl.classList.remove("drag-over");
    });
  });
  inputBarEl.addEventListener("drop", (e) => {
    const dropped = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (!dropped) return;
    const dt = new DataTransfer();
    dt.items.add(dropped);
    fileInputEl.files = dt.files;
    fileNameEl.textContent = `${dropped.name} (${Math.max(1, Math.round(dropped.size / 1024))} KB)`;
    manualTypeSelectEl.value = "";
    runAnalyze();
  });
}

// Tabs
document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    const tabId = btn.getAttribute("data-tab");
    document.getElementById(`tab-${tabId}`).classList.add("active");
  });
});

if (manualTypeSelectEl) {
  // Manual type override triggers re-analyze if text exists
  manualTypeSelectEl.addEventListener("change", () => {
    if (requestTextEl.value.trim() || fileInputEl.files[0]) {
      runAnalyze();
    }
  });
}

if (analyzeBtnEl) {
  analyzeBtnEl.addEventListener("click", runAnalyze);
}

const analysisLoaderEl = document.getElementById("analysisLoader");
const loaderVisualEl = document.getElementById("loaderVisual");
const loaderStepsEl = document.getElementById("loaderSteps");
const analysisLoaderTextEl = document.getElementById("analysisLoaderText");
const loaderProgressBarEl = document.getElementById("loaderProgressBar");

function setLoaderStage(stage, pct, message) {
  if (loaderVisualEl) loaderVisualEl.setAttribute("data-stage", stage);
  if (loaderProgressBarEl) loaderProgressBarEl.style.width = `${pct}%`;
  if (analysisLoaderTextEl && message) analysisLoaderTextEl.textContent = message;
  if (loaderStepsEl) {
    const order = ["upload", "scan", "analyze"];
    const activeIdx = order.indexOf(stage);
    loaderStepsEl.querySelectorAll(".loader-step").forEach((el) => {
      const idx = order.indexOf(el.getAttribute("data-step"));
      el.classList.toggle("active", idx === activeIdx);
      el.classList.toggle("done", idx < activeIdx);
    });
  }
}

async function runAnalyze() {
  hideError();
  analyzeBtnEl.disabled = true;
  analyzeBtnEl.textContent = "Analyzing…";
  if (analysisLoaderEl) analysisLoaderEl.hidden = false;

  const file = fileInputEl.files[0];
  let stageTimers = [];

  if (file) {
    setLoaderStage("upload", 28, `Uploading ${file.name}…`);
    stageTimers.push(
      setTimeout(() => setLoaderStage("scan", 62, "Scanning document pages & extracting text…"), 320),
      setTimeout(() => setLoaderStage("analyze", 86, "Running rule engine, Quote Gate & AI reply…"), 750)
    );
  } else {
    setLoaderStage("scan", 45, "Scanning request text…");
    stageTimers.push(
      setTimeout(() => setLoaderStage("analyze", 84, "Analyzing scope & generating verified questions…"), 260)
    );
  }

  try {
    const formData = new FormData();
    if (file) {
      formData.append("file", file);
    } else {
      formData.append("text", requestTextEl.value);
    }
    if (manualTypeSelectEl.value) {
      formData.append("manual_type", manualTypeSelectEl.value);
    }

    const res = await fetch(`${API_BASE}/api/analyze`, {
      method: "POST",
      body: formData,
    });

    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "Analysis failed.");
    }

    setLoaderStage("analyze", 100, "Complete!");
    currentData = data;
    renderResults(data);
  } catch (err) {
    showError(err.message || "Could not reach Quicklance API.");
  } finally {
    stageTimers.forEach(clearTimeout);
    analyzeBtnEl.disabled = false;
    analyzeBtnEl.textContent = "Analyze Request";
    if (analysisLoaderEl) analysisLoaderEl.hidden = true;
  }
}

function showError(msg) {
  errorBannerEl.textContent = msg;
  errorBannerEl.hidden = false;
}

function hideError() {
  errorBannerEl.hidden = true;
  errorBannerEl.textContent = "";
}

// XSS-safe rendering of original text with optional [start, end] highlight
function renderOriginalText(rawText, span) {
  originalTextViewEl.textContent = "";
  if (
    span &&
    Array.isArray(span) &&
    span.length === 2 &&
    span[0] >= 0 &&
    span[1] <= rawText.length &&
    span[0] < span[1]
  ) {
    const before = document.createTextNode(rawText.slice(0, span[0]));
    const mark = document.createElement("mark");
    mark.appendChild(document.createTextNode(rawText.slice(span[0], span[1])));
    const after = document.createTextNode(rawText.slice(span[1]));

    originalTextViewEl.appendChild(before);
    originalTextViewEl.appendChild(mark);
    originalTextViewEl.appendChild(after);
    mark.scrollIntoView({ behavior: "smooth", block: "center" });
  } else {
    originalTextViewEl.appendChild(document.createTextNode(rawText));
  }
}

function renderResults(data) {
  typeBadgeWrapEl.hidden = false;
  detectedTypeBadgeEl.textContent = data.needs_manual_type
    ? `${data.detected_type} (Confirm type)`
    : data.detected_type;

  renderOriginalText(data.original_text, null);
  renderItems(data.items);
  briefEditorEl.value = data.brief;
  if (aiReplyEditorEl) aiReplyEditorEl.value = data.ai_reply_draft || "";
  renderQuestions(data.questions);
}

function statusClass(status) {
  if (status.startsWith("Confirmed")) return "status-confirmed";
  if (status === "Unclear") return "status-unclear";
  return "status-missing";
}

function renderItems(items) {
  itemsListEl.textContent = "";
  if (!items.length) {
    const p = document.createElement("p");
    p.className = "empty-state";
    p.textContent = "No items found.";
    itemsListEl.appendChild(p);
    return;
  }

  const confirmedCount = items.filter((i) => i.status.startsWith("Confirmed")).length;
  const unclearCount = items.filter((i) => i.status === "Unclear").length;
  const missingCount = items.filter((i) => i.status === "Missing").length;

  const summaryStrip = document.createElement("div");
  summaryStrip.className = "review-summary-strip";
  [
    { cls: "status-confirmed", text: `Confirmed: ${confirmedCount}` },
    { cls: "status-unclear", text: `Unclear: ${unclearCount}` },
    { cls: "status-missing", text: `Missing: ${missingCount}` },
  ].forEach((entry) => {
    const chip = document.createElement("span");
    chip.className = `summary-chip ${entry.cls}`;
    chip.textContent = entry.text;
    summaryStrip.appendChild(chip);
  });
  const frag = document.createDocumentFragment();
  frag.appendChild(summaryStrip);

  let selectedCardEl = null;
  let briefRafId = 0;

  items.forEach((item, idx) => {
    const card = document.createElement("div");
    const hasSpan = Array.isArray(item.span) && item.span.length === 2;
    card.className = hasSpan ? "item-card clickable" : "item-card";

    const top = document.createElement("div");
    top.className = "item-top";

    const labelWrap = document.createElement("div");
    labelWrap.className = "item-label-wrap";

    const labelEl = document.createElement("span");
    labelEl.className = "item-label";
    labelEl.textContent = item.label;

    const catTag = document.createElement("span");
    const cat = item.category || "Core";
    const catClass =
      cat === "Technical Requirement"
        ? "cat-technical"
        : cat === "Feature"
        ? "cat-feature"
        : "cat-core";
    catTag.className = `category-tag ${catClass}`;
    catTag.textContent = cat === "Technical Requirement" ? "Technical" : cat;

    labelWrap.appendChild(labelEl);
    labelWrap.appendChild(catTag);

    const pill = document.createElement("span");
    pill.className = `status-pill ${statusClass(item.status)}`;
    pill.textContent = item.status;

    top.appendChild(labelWrap);
    top.appendChild(pill);
    card.appendChild(top);

    const editRow = document.createElement("div");
    editRow.className = "item-edit-row";

    const valInput = document.createElement("input");
    valInput.type = "text";
    valInput.value = item.value;
    valInput.addEventListener("input", () => {
      currentData.items[idx].value = valInput.value;
      if (briefRafId) cancelAnimationFrame(briefRafId);
      briefRafId = requestAnimationFrame(() => {
        briefRafId = 0;
        rebuildBriefFromItems();
      });
    });

    const statusSelect = document.createElement("select");
    ["Confirmed", "Confirmed (Excluded)", "Unclear", "Missing"].forEach((st) => {
      const opt = document.createElement("option");
      opt.value = st;
      opt.textContent = st;
      if (st === item.status) opt.selected = true;
      statusSelect.appendChild(opt);
    });
    statusSelect.addEventListener("change", () => {
      currentData.items[idx].status = statusSelect.value;
      pill.className = `status-pill ${statusClass(statusSelect.value)}`;
      pill.textContent = statusSelect.value;
      rebuildBriefFromItems();
      syncQuestionsFromItems();
    });

    // Prevent card click-to-highlight when editing controls
    valInput.addEventListener("click", (e) => e.stopPropagation());
    statusSelect.addEventListener("click", (e) => e.stopPropagation());

    editRow.appendChild(valInput);
    editRow.appendChild(statusSelect);
    card.appendChild(editRow);

    if (item.quote) {
      const quoteEl = document.createElement("div");
      quoteEl.className = "item-quote";
      quoteEl.textContent = `Evidence: "${item.quote}"`;
      card.appendChild(quoteEl);
    }

    if (hasSpan) {
      card.addEventListener("click", () => {
        if (selectedCardEl) selectedCardEl.classList.remove("selected");
        selectedCardEl = card;
        card.classList.add("selected");
        renderOriginalText(currentData.original_text, item.span);
      });
    }

    frag.appendChild(card);
  });

  itemsListEl.appendChild(frag);
}

function rebuildBriefFromItems() {
  if (!currentData) return;
  const coreItems = currentData.items.filter((i) => (i.category || "Core") === "Core");
  const typeItems = currentData.items.filter((i) => (i.category || "Core") !== "Core");

  const lines = [
    `Project Type: ${currentData.detected_type}`,
    "",
    "--- Core Scope ---",
  ];
  coreItems.forEach((item) => {
    lines.push(
      item.status.startsWith("Confirmed")
        ? `${item.label}: ${item.value}`
        : `${item.label}: To be confirmed`
    );
  });

  if (typeItems.length) {
    lines.push("", `--- Type-Specific Requirements & Features (${currentData.detected_type}) ---`);
    typeItems.forEach((item) => {
      lines.push(
        item.status.startsWith("Confirmed")
          ? `[${item.category}] ${item.label}: ${item.value}`
          : `[${item.category}] ${item.label}: To be confirmed`
      );
    });
  }

  lines.push("", "--- Deliverables Checklist (Core Scope) ---");
  coreItems.forEach((item) => {
    const mark = item.status.startsWith("Confirmed") ? "[x]" : "[ ]";
    lines.push(`${mark} ${item.label}: ${item.value}`);
  });

  if (typeItems.length) {
    lines.push("", `--- Deliverables Checklist (${currentData.detected_type} Requirements & Features) ---`);
    typeItems.forEach((item) => {
      const mark = item.status.startsWith("Confirmed") ? "[x]" : "[ ]";
      lines.push(`${mark} [${item.category}] ${item.label}: ${item.value}`);
    });
  }
  briefEditorEl.value = lines.join("\n");
}

function syncQuestionsFromItems() {
  if (!currentData) return;
  const existingById = new Map(currentData.questions.map((q) => [q.item_id, q]));
  const updated = [];

  currentData.items.forEach((item) => {
    if (item.status === "Missing" || item.status === "Unclear") {
      if (existingById.has(item.id)) {
        updated.push(existingById.get(item.id));
      } else {
        updated.push({
          priority: item.status === "Unclear" ? 5 : 3,
          item_id: item.id,
          question: item.tailored_question || `Could you clarify the ${item.label.toLowerCase()}?`,
          reason: item.tailored_reason || `${item.label} is marked as ${item.status}.`,
        });
      }
    }
  });

  updated.sort((a, b) => a.priority - b.priority);
  currentData.questions = updated;
  renderQuestions(currentData.questions);
}

function renderQuestions(questions) {
  questionsListEl.textContent = "";
  if (!questions.length) {
    const p = document.createElement("p");
    p.className = "empty-state";
    p.textContent = "All items confirmed — no follow-up questions needed!";
    questionsListEl.appendChild(p);
    return;
  }

  const itemById = new Map(
    (currentData && currentData.items ? currentData.items : []).map((i) => [i.id, i])
  );

  questions.forEach((q, idx) => {
    const card = document.createElement("div");
    card.className = "question-card";

    const header = document.createElement("div");
    header.className = "item-top";
    const matchedItem = itemById.get(q.item_id);
    const displayLabel = matchedItem ? matchedItem.label : q.item_id;
    const title = document.createElement("span");
    title.className = "item-label";
    title.textContent = `P${q.priority} — ${displayLabel}`;
    header.appendChild(title);

    if (matchedItem && matchedItem.category && matchedItem.category !== "Core") {
      const catTag = document.createElement("span");
      catTag.className = `category-tag ${
        matchedItem.category === "Technical Requirement" ? "cat-technical" : "cat-feature"
      }`;
      catTag.textContent =
        matchedItem.category === "Technical Requirement" ? "Technical" : matchedItem.category;
      header.appendChild(catTag);
    }

    card.appendChild(header);

    const textarea = document.createElement("textarea");
    textarea.rows = 2;
    textarea.value = q.question;
    textarea.addEventListener("input", () => {
      currentData.questions[idx].question = textarea.value;
    });
    card.appendChild(textarea);

    const reason = document.createElement("div");
    reason.className = "question-reason";
    reason.textContent = q.reason;
    card.appendChild(reason);

    questionsListEl.appendChild(card);
  });
}

// One-click Copy buttons
const copyBriefBtnEl = document.getElementById("copyBriefBtn");
if (copyBriefBtnEl) {
  copyBriefBtnEl.addEventListener("click", async () => {
    await navigator.clipboard.writeText(briefEditorEl.value);
    flashButton("copyBriefBtn", "Copied!");
  });
}

const copyAiReplyBtnEl = document.getElementById("copyAiReplyBtn");
if (copyAiReplyBtnEl) {
  copyAiReplyBtnEl.addEventListener("click", async () => {
    if (!aiReplyEditorEl) return;
    await navigator.clipboard.writeText(aiReplyEditorEl.value);
    flashButton("copyAiReplyBtn", "Copied!");
  });
}

const copyQuestionsBtnEl = document.getElementById("copyQuestionsBtn");
if (copyQuestionsBtnEl) {
  copyQuestionsBtnEl.addEventListener("click", async () => {
    if (!currentData) return;
    const text = currentData.questions
      .map((q, i) => `${i + 1}. [P${q.priority}] ${q.question}`)
      .join("\n");
    await navigator.clipboard.writeText(text);
    flashButton("copyQuestionsBtn", "Copied!");
  });
}

function flashButton(id, label) {
  const btn = document.getElementById(id);
  const orig = btn.textContent;
  btn.textContent = label;
  setTimeout(() => {
    btn.textContent = orig;
  }, 1500);
}

const replyLoopBoxEl = document.getElementById("replyLoopBox");
const replyTextEl = document.getElementById("replyText");
const applyReplyBtnEl = document.getElementById("applyReplyBtn");
const replyStatusEl = document.getElementById("replyStatus");

const origRenderResults = renderResults;
renderResults = function (data) {
  origRenderResults(data);
  replyLoopBoxEl.hidden = false;
  replyStatusEl.textContent = "";
};

if (applyReplyBtnEl) {
  applyReplyBtnEl.addEventListener("click", async () => {
  if (!currentData) return;
  const replyText = replyTextEl.value.trim();
  if (!replyText) {
    showError("Please paste a client reply first.");
    return;
  }

  hideError();
  applyReplyBtnEl.disabled = true;
  applyReplyBtnEl.textContent = "Updating…";

  try {
    const res = await fetch(`${API_BASE}/api/reply-loop`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        detected_type: currentData.detected_type,
        items: currentData.items,
        reply_text: replyText,
      }),
    });

    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || "Reply loop failed.");
    }

    const prefix = "\n\n--- Client Reply ---\n";
    const baseOffset = currentData.original_text.length + prefix.length;
    const prevIds = new Set(
      currentData.items
        .filter((i) => i.status.startsWith("Confirmed"))
        .map((i) => i.id)
    );

    const updatedItems = data.items.map((item) => {
      if (!prevIds.has(item.id) && item.status.startsWith("Confirmed") && Array.isArray(item.span)) {
        return {
          ...item,
          span: [item.span[0] + baseOffset, item.span[1] + baseOffset],
        };
      }
      return item;
    });

    currentData.original_text = currentData.original_text + prefix + replyText;
    currentData.items = updatedItems;
    currentData.brief = data.brief;
    currentData.questions = data.questions;

    renderOriginalText(currentData.original_text, null);
    renderItems(currentData.items);
    briefEditorEl.value = currentData.brief;
    if (aiReplyEditorEl && data.ai_reply_draft) aiReplyEditorEl.value = data.ai_reply_draft;
    renderQuestions(currentData.questions);

    replyTextEl.value = "";
    replyStatusEl.textContent = `Updated ${data.updated_count} item(s) from client reply.`;
  } catch (err) {
    showError(err.message || "Could not process client reply.");
    } finally {
      applyReplyBtnEl.disabled = false;
      applyReplyBtnEl.textContent = "Apply Client Reply";
    }
  });
}

// Preloader / Loading Sequence -> Reveal Home Page
(function initPreloader() {
  const preloader = document.getElementById("preloader");
  const bar = document.getElementById("preloaderBar");
  const status = document.getElementById("preloaderStatus");
  if (!preloader || !bar || !status) return;

  const steps = [
    { pct: 35, text: "Initializing Rule Engine…" },
    { pct: 72, text: "Arming Quote Check Gate…" },
    { pct: 100, text: "Preparing Glass Workspace…" },
  ];

  let idx = 0;
  const stepTimer = setInterval(() => {
    if (idx < steps.length) {
      bar.style.width = `${steps[idx].pct}%`;
      status.textContent = steps[idx].text;
      idx += 1;
    }
  }, 90);

  const finishLoading = () => {
    setTimeout(() => {
      clearInterval(stepTimer);
      bar.style.width = "100%";
      preloader.classList.add("done");
    }, 180);
  };

  if (document.readyState === "complete") {
    finishLoading();
  } else {
    window.addEventListener("load", finishLoading, { once: true });
  }
})();

// Hero quick-pill form -> navigate to dedicated analyzer page
const heroQuickFormEl = document.getElementById("heroQuickForm");
const heroQuickInputEl = document.getElementById("heroQuickInput");
if (heroQuickFormEl && heroQuickInputEl) {
  heroQuickFormEl.addEventListener("submit", (e) => {
    e.preventDefault();
    const val = heroQuickInputEl.value.trim();
    if (val) {
      window.location.href = `analyzer.html?q=${encodeURIComponent(val)}`;
    } else {
      window.location.href = "analyzer.html";
    }
  });
}

// Project-type cards -> navigate to dedicated analyzer page with pre-selected category
document.querySelectorAll(".type-card-cta").forEach((btn) => {
  btn.addEventListener("click", () => {
    const selectedType = btn.getAttribute("data-type");
    if (selectedType) {
      window.location.href = `analyzer.html?type=${encodeURIComponent(selectedType)}`;
    } else {
      window.location.href = "analyzer.html";
    }
  });
});

// Analyzer page: hydrate query params (?type=... & ?q=...) on load
(function hydrateAnalyzerParams() {
  if (!requestTextEl) return;
  const params = new URLSearchParams(window.location.search);
  const typeParam = params.get("type");
  const queryParam = params.get("q");

  if (typeParam && manualTypeSelectEl) {
    manualTypeSelectEl.value = typeParam;
    if (typeBadgeWrapEl && detectedTypeBadgeEl) {
      typeBadgeWrapEl.hidden = false;
      detectedTypeBadgeEl.textContent = `Selected: ${typeParam}`;
    }
  }

  if (queryParam) {
    requestTextEl.value = queryParam;
    runAnalyze();
  }
})();

// Theme Toggle (Moon / Sun) with Circular Wipe-Out Animation
(function initThemeToggle() {
  const root = document.documentElement;
  const saved = localStorage.getItem("quicklance-theme");
  if (saved === "dark") {
    root.setAttribute("data-theme", "dark");
  }

  const toggleBtn = document.getElementById("themeToggleBtn");
  if (!toggleBtn) return;

  toggleBtn.addEventListener("click", () => {
    const isDark = root.getAttribute("data-theme") === "dark";
    const nextTheme = isDark ? "light" : "dark";
    const rect = toggleBtn.getBoundingClientRect();
    const x = rect.left + rect.width / 2;
    const y = rect.top + rect.height / 2;
    const maxRadius = Math.hypot(
      Math.max(x, window.innerWidth - x),
      Math.max(y, window.innerHeight - y)
    );

    const applyTheme = () => {
      if (nextTheme === "dark") {
        root.setAttribute("data-theme", "dark");
      } else {
        root.removeAttribute("data-theme");
      }
      localStorage.setItem("quicklance-theme", nextTheme);
    };

    if (typeof document.startViewTransition === "function") {
      const transition = document.startViewTransition(applyTheme);
      transition.ready.then(() => {
        document.documentElement.animate(
          {
            clipPath: [
              `circle(0px at ${x}px ${y}px)`,
              `circle(${maxRadius}px at ${x}px ${y}px)`,
            ],
          },
          {
            duration: 620,
            easing: "cubic-bezier(0.22, 1, 0.36, 1)",
            pseudoElement: "::view-transition-new(root)",
          }
        );
      });
    } else {
      const wipe = document.createElement("div");
      wipe.className = "theme-wipe-circle";
      document.body.appendChild(wipe);
      applyTheme();
      wipe.animate(
        {
          clipPath: [
            `circle(0px at ${x}px ${y}px)`,
            `circle(${maxRadius}px at ${x}px ${y}px)`,
          ],
          opacity: [0.9, 0],
        },
        { duration: 550, easing: "cubic-bezier(0.22, 1, 0.36, 1)" }
      ).onfinish = () => wipe.remove();
    }
  });
})();

// Scroll-Triggered Stage Animations (different per stage, cohesive inside each box)
(function initScrollReveals() {
  const stages = document.querySelectorAll("[data-reveal]");
  if (!stages.length) return;

  // Reveal hero immediately so above-the-fold content is always visible
  const hero = document.querySelector('[data-reveal="hero"]');
  if (hero) hero.classList.add("is-visible");

  if (!("IntersectionObserver" in window)) {
    stages.forEach((s) => s.classList.add("is-visible"));
    return;
  }

  document.documentElement.classList.add("reveal-ready");

  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.04, rootMargin: "0px 0px -20px 0px" }
  );

  stages.forEach((stage) => {
    const rect = stage.getBoundingClientRect();
    if (rect.top < window.innerHeight * 0.95) {
      stage.classList.add("is-visible");
    } else {
      observer.observe(stage);
    }
  });
})();

// Protect brand logos from right-click save, drag, or copy
document.addEventListener("contextmenu", (e) => {
  if (e.target.closest(".brand, .brand-link, .preloader-card")) {
    e.preventDefault();
  }
});
document.addEventListener("dragstart", (e) => {
  if (e.target.closest(".brand, .brand-link, .preloader-card")) {
    e.preventDefault();
  }
});

// Auto-change / live-reload watcher for local development
(function initAutoReload() {
  const host = window.location.hostname;
  if (host && host !== "127.0.0.1" && host !== "localhost") {
    return;
  }

  let knownVersion = null;
  let serverWasDown = false;

  setInterval(async () => {
    if (document.hidden) return;
    try {
      const res = await fetch(`${API_BASE}/api/dev/version`, { cache: "no-store" });
      if (!res.ok) return;
      const data = await res.json();
      if (knownVersion === null) {
        knownVersion = data.version;
      } else if (data.version !== knownVersion || serverWasDown) {
        window.location.reload();
      }
      serverWasDown = false;
    } catch {
      // Backend is restarting during auto-reload
      serverWasDown = true;
    }
  }, 3000);
})();
