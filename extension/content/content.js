const MAX_ELEMENTS = 300;
const MAX_TEXT = 2000;
const CHUNK_OVERLAP = 200;
const MAX_CHUNKS_PER_SOURCE = 20;
const MAX_CONTEXT = 800;
const DIAGNOSTICS_ENABLED = /-dev\b/i.test(chrome.runtime.getManifest().version_name || "");
const GENERIC_CONTAINERS = new Set(["DIV", "SECTION", "ARTICLE", "MAIN", "NAV", "HEADER", "FOOTER", "UL", "OL", "ASIDE"]);
const SKIP_TAGS = /^(INPUT|TEXTAREA|SELECT|OPTION|SCRIPT|STYLE|NOSCRIPT|TEMPLATE)$/;

function isVisible(el) {
  const style = window.getComputedStyle(el);
  if (style.display === "none" || style.visibility === "hidden" || Number(style.opacity) === 0) return false;
  const rect = el.getBoundingClientRect();
  return rect.width > 0 && rect.height > 0;
}

function selectorFor(el) {
  if (el.id) return `#${CSS.escape(el.id)}`.slice(0, 500);
  const tag = el.tagName.toLowerCase();
  const cls = [...el.classList].slice(0, 2).map(c => `.${CSS.escape(c)}`).join("");
  return `${tag}${cls}`.slice(0, 500);
}

function normalize(value) {
  return String(value || "").replace(/[\s\u00a0]+/gu, " ").trim();
}

function directText(el) {
  if (!el?.childNodes) return "";
  return normalize([...el.childNodes]
    .filter(node => node.nodeType === 3)
    .map(node => node.textContent || "")
    .join(" "));
}

function ownVisibleText(el) {
  return normalize(directText(el) || el.innerText || el.getAttribute("aria-label") || el.getAttribute("title") || "");
}

function waitForDomToSettle() {
  return new Promise(resolve => {
    const root = document.body || document.documentElement;
    if (!root || !window.MutationObserver) return setTimeout(resolve, 500);
    let settledTimer;
    let hardTimer;
    const finish = () => {
      clearTimeout(settledTimer);
      clearTimeout(hardTimer);
      observer.disconnect();
      resolve();
    };
    const observer = new MutationObserver(() => {
      clearTimeout(settledTimer);
      settledTimer = setTimeout(finish, 300);
    });
    observer.observe(root, { subtree: true, childList: true, characterData: true, attributes: true });
    hardTimer = setTimeout(finish, 1600);
    settledTimer = setTimeout(finish, 500);
  });
}

function splitBoundedText(raw, stats) {
  if (raw.length <= MAX_TEXT) return [raw];
  stats.oversized_elements_detected += 1;

  const chunks = [];
  let start = 0;
  while (start < raw.length && chunks.length < MAX_CHUNKS_PER_SOURCE) {
    const chunkStart = start;
    let end = Math.min(start + MAX_TEXT, raw.length);
    if (end < raw.length) {
      const boundary = raw.lastIndexOf(" ", end);
      if (boundary > start + Math.floor(MAX_TEXT * 0.7)) end = boundary;
    }
    const chunk = raw.slice(start, end).trim();
    if (chunk) chunks.push(chunk.slice(0, MAX_TEXT));
    if (end >= raw.length) break;
    start = Math.max(chunkStart + 1, end - CHUNK_OVERLAP);
  }
  stats.oversized_elements_normalized += 1;
  if (start < raw.length && chunks.length >= MAX_CHUNKS_PER_SOURCE) stats.oversized_elements_excluded += 1;
  return chunks;
}

function siblingSnippet(el, direction) {
  const sibling = direction === "previous" ? el.previousElementSibling : el.nextElementSibling;
  if (!sibling) return "";
  return ownVisibleText(sibling).slice(0, 220);
}

function contextFor(el) {
  const parentCopy = directText(el.parentElement).slice(0, 300);
  const nearby = [siblingSnippet(el, "previous"), parentCopy, siblingSnippet(el, "next")]
    .filter(Boolean)
    .join(" ");
  return normalize(nearby).slice(0, MAX_CONTEXT);
}

function priorityFor(el) {
  if (/^(BUTTON|A|DIALOG)$/.test(el.tagName)) return 0;
  if (/^(P|H1|H2|H3|H4|LI|LABEL|STRONG|SMALL)$/.test(el.tagName)) return 1;
  if (/(price|stock|availability|deal|offer|promo)/i.test(`${el.id || ""} ${el.className || ""}`)) return 1;
  if (el.children.length === 0) return 2;
  return 3;
}

function diagnosticPriorityName(priority) {
  return ["actionable", "semantic_text", "leaf_text", "container_text"][priority] || "unknown";
}

function redactDiagnosticText(value) {
  return normalize(value)
    .replace(/[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}/gu, "[email redacted]")
    .replace(/\b(?:\+?\d[\s().-]*){10,}\b/gu, "[number redacted]")
    .replace(/\b(?:deliver(?:y)? to|ship to|account holder|customer name|phone|mobile|email|order id)\b[^.;,]{0,80}/giu, "[personal detail redacted]")
    .slice(0, 140);
}

function isSensitiveDiagnosticSample(text, context) {
  const combined = `${text} ${context}`;
  return /[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|(?:\+?\d[\s().-]*){10,}|\b(?:deliver(?:y)? to|ship to|account holder|customer name|phone|mobile|email|order id)\b/i.test(combined);
}

function extractPage() {
  const candidates = [...document.querySelectorAll("body *")];
  const stats = {
    dom_elements_examined: candidates.length,
    visible_elements: 0,
    text_bearing_elements: 0,
    elements_excluded: 0,
    elements_truncated: 0,
    total_extracted_text_length: 0,
    elements_sent_to_backend: 0,
    oversized_elements_detected: 0,
    oversized_elements_normalized: 0,
    oversized_elements_excluded: 0,
    parent_containers_skipped: 0,
    duplicate_text_elements_removed: 0,
    elements_sent_after_validation: 0,
  };
  const eligible = [];
  const seen = new Set();
  let sourceIndex = 0;

  for (const el of candidates) {
    if (SKIP_TAGS.test(el.tagName) || el.isContentEditable || el.closest?.("form")) continue;
    if (!isVisible(el)) continue;
    stats.visible_elements += 1;

    const renderedText = normalize(el.innerText || el.getAttribute("aria-label") || el.getAttribute("title") || "");
    if (renderedText.length < 3) continue;
    stats.text_bearing_elements += 1;

    const hasChildren = el.children.length > 0;
    let candidateText = renderedText;
    if (hasChildren) {
      stats.parent_containers_skipped += 1;
      const direct = directText(el);
      const childText = el.children.length <= 12
        ? normalize([...el.children].map(child => child.innerText || "").join(" "))
        : "";
      if (childText && childText === renderedText) {
        stats.duplicate_text_elements_removed += 1;
        continue;
      }

      if (GENERIC_CONTAINERS.has(el.tagName)) {
        // Generic layout containers can aggregate the whole page. Keep only
        // copy authored directly in that container; descendants are scanned
        // as their own elements below.
        candidateText = direct;
      } else {
        // Semantic parents (for example product cards) can still aggregate
        // all descendant labels. Keep only text owned by the parent or an
        // explicit accessibility/title label; descendants are emitted once.
        candidateText = direct || normalize(el.getAttribute("aria-label") || el.getAttribute("title") || "");
      }
    }

    candidateText = normalize(candidateText);
    if (candidateText.length < 3) {
      if (hasChildren && renderedText.length > MAX_TEXT) stats.oversized_elements_excluded += 1;
      continue;
    }

    const chunks = splitBoundedText(candidateText, stats);
    if (!chunks.length) {
      stats.elements_excluded += 1;
      continue;
    }
    const context = contextFor(el);
    sourceIndex += 1;
    chunks.forEach((chunk, chunkIndex) => {
      // Last line of defence inside extraction; popup validates again before
      // serialization and messaging.
      if (chunk.length > MAX_TEXT || context.length > MAX_TEXT) {
        stats.oversized_elements_excluded += 1;
        stats.elements_excluded += 1;
        return;
      }
      const key = `${chunk}\u0000${context}`;
      if (seen.has(key)) {
        stats.duplicate_text_elements_removed += 1;
        return;
      }
      seen.add(key);
      eligible.push({
        element_id: `source-${sourceIndex}${chunks.length > 1 ? `-chunk-${chunkIndex + 1}` : ""}`,
        tag: el.tagName.slice(0, 40),
        text: chunk,
        context,
        visible: true,
        selector: selectorFor(el),
        ...(chunks.length > 1 ? { metadata: { chunk_index: chunkIndex + 1, chunk_count: chunks.length } } : {}),
        _priority: priorityFor(el),
        _order: eligible.length,
      });
    });
  }

  eligible.sort((a, b) => a._priority - b._priority || a._order - b._order);
  const selected = eligible.slice(0, MAX_ELEMENTS).map(({ _priority, _order, ...item }, index) => ({
    ...item,
    element_id: `el-${index + 1}`,
  }));
  stats.elements_sent_to_backend = selected.length;
  stats.elements_sent_after_validation = selected.length;
  stats.elements_excluded += Math.max(0, eligible.length - selected.length);
  stats.total_extracted_text_length = selected.reduce((sum, item) => sum + item.text.length + item.context.length, 0);

  const selectedWithPriority = eligible.slice(0, MAX_ELEMENTS);
  const selectedByTag = {};
  const selectedByPriority = {};
  const textLengthDistribution = { "0-49": 0, "50-99": 0, "100-199": 0, "200-499": 0, "500-999": 0, "1000-1999": 0, "2000": 0 };
  const samples = [];
  const samplesByPriority = {};
  for (const item of selectedWithPriority) {
    selectedByTag[item.tag] = (selectedByTag[item.tag] || 0) + 1;
    const priorityName = diagnosticPriorityName(item._priority);
    selectedByPriority[priorityName] = (selectedByPriority[priorityName] || 0) + 1;
    const length = item.text.length;
    const bucket = length === 2000 ? "2000" : length < 50 ? "0-49" : length < 100 ? "50-99" : length < 200 ? "100-199" : length < 500 ? "200-499" : length < 1000 ? "500-999" : "1000-1999";
    textLengthDistribution[bucket] += 1;
    if (samples.length < 8 && (samplesByPriority[priorityName] || 0) < 2 && !isSensitiveDiagnosticSample(item.text, item.context)) {
      samples.push({
        tag: item.tag,
        priority: priorityName,
        text: redactDiagnosticText(item.text),
        context: redactDiagnosticText(item.context),
      });
      samplesByPriority[priorityName] = (samplesByPriority[priorityName] || 0) + 1;
    }
  }
  const diagnosticReport = DIAGNOSTICS_ENABLED ? {
    selected_by_tag: selectedByTag,
    selected_by_priority: selectedByPriority,
    text_length_distribution: textLengthDistribution,
    elements_omitted_by_300_cap: Math.max(0, eligible.length - selected.length),
    selected_samples: samples,
  } : undefined;

  return {
    page_url: location.href.slice(0, 2048),
    page_title: document.title.slice(0, 500),
    elements: selected,
    diagnostics: stats,
    ...(diagnosticReport ? { diagnostic_report: diagnosticReport } : {}),
  };
}

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message?.type !== "DARKGUARD_EXTRACT") return;
  (async () => {
    try {
      await waitForDomToSettle();
      const payload = extractPage();
      if (DIAGNOSTICS_ENABLED) console.info("DarkGuard extraction diagnostics", payload.diagnostics);
      sendResponse({ ok: true, payload });
    } catch (error) {
      sendResponse({ ok: false, error: error.message || "Page extraction failed." });
    }
  })();
  return true;
});
