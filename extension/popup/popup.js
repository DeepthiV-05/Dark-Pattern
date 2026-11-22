const scanButton = document.getElementById("scan");
const statusEl = document.getElementById("status");
const summaryEl = document.getElementById("summary");
const findingsEl = document.getElementById("findings");
const categoriesStatusEl = document.getElementById("categories-status");
const categoryListEl = document.getElementById("category-list");
const diagnosticsEl = document.getElementById("diagnostics");
const diagnosticsOutput = document.getElementById("diagnostics-output");
const diagnosticsEnabled = /-dev\b/i.test(chrome.runtime.getManifest().version_name || "");
const categoryNames = new Map();
const fallbackNames = {
  fake_urgency: "Time pressure signal",
  false_scarcity: "Scarcity signal",
  hidden_costs: "Possible late-cost disclosure",
  confirmshaming: "Confirmshaming signal",
  misleading_information: "Absolute promotional claim",
};

if (diagnosticsEnabled) diagnosticsEl.classList.remove("hidden");

function safeString(value, fallback = "") {
  return typeof value === "string" ? value : fallback;
}

function text(tag, value, className) {
  const el = document.createElement(tag);
  el.textContent = safeString(value);
  if (className) el.className = className;
  return el;
}

function categoryLabel(value) {
  if (typeof value === "string") {
    return categoryNames.get(value) || fallbackNames[value] || value || "Unknown category";
  }
  if (value && typeof value === "object") {
    if (typeof value.name === "string" && value.name.trim()) return value.name.trim();
    if (typeof value.id === "string") return categoryNames.get(value.id) || fallbackNames[value.id] || value.id;
  }
  return "Unknown category";
}

async function loadCategories() {
  categoriesStatusEl.textContent = "Loading categories…";
  try {
    const result = await chrome.runtime.sendMessage({ type: "DARKGUARD_CATEGORIES" });
    if (!result?.ok) throw new Error(safeString(result?.error, "Category request failed."));
    const categories = result.data?.categories;
    if (!Array.isArray(categories)) throw new Error("The categories response was not a list.");

    const validCategories = categories.filter(category =>
      category && typeof category === "object" && typeof category.name === "string" && category.name.trim()
    );
    categoryListEl.replaceChildren();
    categoryNames.clear();
    for (const category of validCategories) {
      const name = category.name.trim();
      if (typeof category.id === "string" && category.id) categoryNames.set(category.id, name);
      categoryListEl.append(text("li", name));
    }
    categoriesStatusEl.textContent = validCategories.length
      ? `${validCategories.length} categories available.`
      : "The API returned no named categories.";
  } catch (error) {
    categoryListEl.replaceChildren();
    categoriesStatusEl.textContent = `Could not load categories: ${safeString(error?.message, "request failed")}. Scanning is still available.`;
  }
}

function safeDiagnostics(value, findingsRendered) {
  const result = {};
  if (value && typeof value === "object" && !Array.isArray(value)) {
    for (const [key, count] of Object.entries(value)) {
      if (typeof count === "number" && Number.isFinite(count)) result[key] = Math.trunc(count);
    }
  }
  result.findings_rendered_in_popup = findingsRendered;
  return result;
}

function validateAnalyzePayload(payload) {
  const diagnostics = safeDiagnostics(payload?.diagnostics, 0);
  const elements = [];
  const source = Array.isArray(payload?.elements) ? payload.elements : [];
  for (let index = 0; index < source.length; index += 1) {
    const element = source[index];
    if (!element || typeof element !== "object" || Array.isArray(element)) {
      diagnostics.elements_excluded = (diagnostics.elements_excluded || 0) + 1;
      continue;
    }
    const rawText = safeString(element.text);
    const rawContext = safeString(element.context);
    if (rawText.length > 2000 || rawContext.length > 2000) {
      diagnostics.oversized_elements_detected = (diagnostics.oversized_elements_detected || 0) + 1;
      diagnostics.oversized_elements_excluded = (diagnostics.oversized_elements_excluded || 0) + 1;
      diagnostics.elements_excluded = (diagnostics.elements_excluded || 0) + 1;
      continue;
    }
    const metadata = {};
    if (element.metadata && typeof element.metadata === "object" && !Array.isArray(element.metadata)) {
      for (const [key, value] of Object.entries(element.metadata)) {
        if (!key || key.length > 100) continue;
        if (value === null || ["string", "number", "boolean"].includes(typeof value)) {
          if (typeof value !== "number" || Number.isFinite(value)) metadata[key] = typeof value === "string" ? value.slice(0, 2000) : value;
        }
      }
    }
    elements.push({
      element_id: safeString(element.element_id, "").slice(0, 100),
      tag: safeString(element.tag, "UNKNOWN").slice(0, 40),
      text: rawText,
      context: rawContext,
      visible: typeof element.visible === "boolean" ? element.visible : true,
      ...(typeof element.selector === "string" ? { selector: element.selector.slice(0, 500) } : {}),
      metadata,
    });
    if (elements.length >= 300) {
      const omitted = source.length - index - 1;
      diagnostics.elements_excluded = (diagnostics.elements_excluded || 0) + omitted;
      break;
    }
  }
  diagnostics.elements_sent_after_validation = elements.length;
  diagnostics.elements_sent_to_backend = elements.length;
  return {
    page_url: safeString(payload?.page_url).slice(0, 2048),
    page_title: safeString(payload?.page_title).slice(0, 500),
    elements,
    diagnostics,
  };
}

loadCategories();

scanButton.addEventListener("click", async () => {
  scanButton.disabled = true;
  statusEl.textContent = "Extracting page context…";
  findingsEl.replaceChildren();
  summaryEl.replaceChildren();
  summaryEl.classList.add("hidden");
  diagnosticsEl.open = false;
  diagnosticsOutput.textContent = "";

  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab?.id || !/^https?:/.test(tab.url || "")) {
      throw new Error("This page cannot be scanned. Open a regular HTTP or HTTPS webpage.");
    }

    let extracted;
    try {
      extracted = await chrome.tabs.sendMessage(tab.id, { type: "DARKGUARD_EXTRACT" });
    } catch {
      throw new Error("Could not reach the page scanner. Reload this webpage and try again.");
    }
    if (!extracted?.ok) throw new Error(safeString(extracted?.error, "Could not extract page content."));
    if (!Array.isArray(extracted.payload?.elements)) throw new Error("The page scanner returned incomplete data.");

    const validatedPayload = validateAnalyzePayload(extracted.payload);
    const extractionReport = diagnosticsEnabled && extracted.payload.diagnostic_report
      && typeof extracted.payload.diagnostic_report === "object"
      ? extracted.payload.diagnostic_report
      : null;
    statusEl.textContent = `Analyzing ${validatedPayload.elements.length} visible text elements…`;
    const result = await chrome.runtime.sendMessage({ type: "DARKGUARD_ANALYZE", payload: validatedPayload });
    if (!result?.ok) throw new Error(safeString(result?.error, "Backend request failed."));

    const data = result.data;
    if (!data?.summary || !Array.isArray(data.findings)) {
      throw new Error("The backend returned incomplete scan data; results were not displayed.");
    }
    const totalFindings = Number.isFinite(data.summary.total_findings)
      ? data.summary.total_findings
      : data.findings.length;
    const riskLevel = safeString(data.summary.risk_level, "unknown").toUpperCase();
    const mode = safeString(data.summary.mode, "unknown").replaceAll("_", " ");

    summaryEl.classList.remove("hidden");
    summaryEl.append(text("strong", `${totalFindings} potential finding(s) · ${riskLevel} overall risk`));
    summaryEl.append(text("p", `Mode: ${mode}. Model available: ${data.summary.model_available === true ? "yes" : data.summary.model_available === false ? "no" : "unknown"}.`));

    let renderedFindings = 0;
    for (const finding of data.findings) {
      if (!finding || typeof finding !== "object") continue;
      const card = document.createElement("article");
      card.className = "finding";
      card.append(text("span", safeString(finding.risk_level, "unknown").toUpperCase(), "pill"));
      card.append(text("h3", categoryLabel(finding.category)));
      card.append(text("p", safeString(finding.explanation, "No explanation was provided.")));
      const evidence = Array.isArray(finding.evidence)
        ? finding.evidence.filter(item => typeof item === "string" && item.trim()).join(" · ")
        : "";
      card.append(text("div", evidence ? `Evidence: ${evidence}` : "Evidence: none provided", "evidence"));
      card.append(text("p", `Suggested action: ${safeString(finding.recommendation, "Review the offer details.")}`));
      findingsEl.append(card);
      renderedFindings += 1;
    }

    if (totalFindings === 0 && renderedFindings === 0) {
      findingsEl.append(text("p", "No matching rule signals were found in the extracted text. This does not guarantee the page is free of dark patterns.", "finding"));
    } else if (totalFindings > 0 && renderedFindings === 0) {
      findingsEl.append(text("p", `The backend reported ${totalFindings} finding(s), but did not return displayable finding details.`, "finding"));
    }

    const diagnostics = safeDiagnostics(data.diagnostics, renderedFindings);
    if (diagnosticsEnabled) {
      diagnosticsOutput.textContent = JSON.stringify({
        extraction: extractionReport,
        backend: diagnostics,
      }, null, 2);
      console.info("DarkGuard popup diagnostics", diagnostics);
    }
    statusEl.textContent = "Scan complete.";
  } catch (error) {
    statusEl.textContent = `Scan failed: ${safeString(error?.message, "Unexpected error.")}`;
  } finally {
    scanButton.disabled = false;
  }
});
