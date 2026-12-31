const API_BASE = window.location.origin.startsWith("http")
  ? ""
  : "http://127.0.0.1:1863";

const DEMO_PRESETS = {
  bakery:
    "Hey! I need a modern bakery website with a contact form and menu page by Friday. Budget is $600. I'll send our logo and photos tomorrow.",
  fitness:
    "Hi team, we want to build a mobile app for iOS and Android to track workouts. Must support offline mode. Target launch is June 15. Final approver is Sarah (CEO).",
  negation:
    "Need a Python script to scrape product prices into CSV by next Monday. No payment needed upfront, and skip login/auth. Must run on Python 3.",
};

let currentData = null;

const requestTextEl = document.getElementById("requestText");
const fileInputEl = document.getElementById("fileInput");
const fileNameEl = document.getElementById("fileName");
const analyzeBtnEl = document.getElementById("analyzeBtn");
const errorBannerEl = document.getElementById("errorBanner");
const originalTextViewEl = document.getElementById("originalTextView");
const itemsListEl = document.getElementById("itemsList");
const briefEditorEl = document.getElementById("briefEditor");
const questionsListEl = document.getElementById("questionsList");
const typeBadgeWrapEl = document.getElementById("typeBadgeWrap");
const detectedTypeBadgeEl = document.getElementById("detectedTypeBadge");
const manualTypeSelectEl = document.getElementById("manualTypeSelect");

// Demo preset buttons
if (requestTextEl) {
  document.querySelectorAll(".preset-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const key = btn.getAttribute("data-preset");
      if (DEMO_PRESETS[key]) {
        requestTextEl.value = DEMO_PRESETS[key];
        fileInputEl.value = "";
        fileNameEl.textContent = "No file selected";
        manualTypeSelectEl.value = "";
      }
    });
  });

  // Reset manual override when user edits text or picks a new file
  requestTextEl.addEventListener("input", () => {
    manualTypeSelectEl.value = "";
  });
}

if (fileInputEl) {
  // File picker display
  fileInputEl.addEventListener("change", () => {
    const file = fileInputEl.files[0];
    fileNameEl.textContent = file ? file.name : "No file selected";
    manualTypeSelectEl.value = "";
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

async function runAnalyze() {
  hideError();
  analyzeBtnEl.disabled = true;
  analyzeBtnEl.textContent = "Analyzing…";

  try {
    const formData = new FormData();
    const file = fileInputEl.files[0];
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

    currentData = data;
    renderResults(data);
  } catch (err) {
    showError(err.message || "Could not reach Quicklance API.");
  } finally {
    analyzeBtnEl.disabled = false;
    analyzeBtnEl.textContent = "Analyze Request";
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
      rebuildBriefFromItems();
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
        document.querySelectorAll(".item-card").forEach((c) => c.classList.remove("selected"));
        card.classList.add("selected");
        renderOriginalText(currentData.original_text, item.span);
      });
    }

    itemsListEl.appendChild(card);
  });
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
  }, 260);

  const finishLoading = () => {
    setTimeout(() => {
      clearInterval(stepTimer);
      bar.style.width = "100%";
      preloader.classList.add("done");
    }, 900);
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

// Analyzer page: 10 examples per project category
const exampleCategorySelectEl = document.getElementById("exampleCategorySelect");
const examplePillsEl = document.getElementById("examplePills");

function renderExamplePills(category) {
  if (!examplePillsEl || !window.CATEGORY_EXAMPLES) return;
  const list = window.CATEGORY_EXAMPLES[category] || [];
  examplePillsEl.innerHTML = "";
  list.forEach((item, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "example-num-btn";
    btn.textContent = String(idx + 1);
    btn.title = item.title;
    btn.addEventListener("click", () => {
      examplePillsEl.querySelectorAll(".example-num-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      requestTextEl.value = item.text;
      fileInputEl.value = "";
      fileNameEl.textContent = "No file selected";
      if (manualTypeSelectEl) {
        manualTypeSelectEl.value = category;
      }
      runAnalyze();
    });
    examplePillsEl.appendChild(btn);
  });
}

if (exampleCategorySelectEl) {
  exampleCategorySelectEl.addEventListener("change", () => {
    renderExamplePills(exampleCategorySelectEl.value);
  });
}

// Analyzer page: hydrate query params (?type=... & ?q=...) on load
(function hydrateAnalyzerParams() {
  if (!requestTextEl) return;
  const params = new URLSearchParams(window.location.search);
  const typeParam = params.get("type");
  const queryParam = params.get("q");

  const activeCategory = typeParam && window.CATEGORY_EXAMPLES && window.CATEGORY_EXAMPLES[typeParam]
    ? typeParam
    : "Website";

  if (exampleCategorySelectEl) {
    exampleCategorySelectEl.value = activeCategory;
    renderExamplePills(activeCategory);
  }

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

// Auto-change / live-reload watcher for local development
(function initAutoReload() {
  const host = window.location.hostname;
  if (host && host !== "127.0.0.1" && host !== "localhost") {
    return;
  }

  let knownVersion = null;
  let serverWasDown = false;

  setInterval(async () => {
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
  }, 1500);
})();
