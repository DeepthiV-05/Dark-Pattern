const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

class MockElement {
  constructor(tagName = "div") {
    this.tagName = tagName.toLowerCase();
    this.children = [];
    this.listeners = {};
    this.className = "";
    this.textContent = "";
    this.disabled = false;
    this.open = false;
    this.classList = {
      values: new Set(),
      add: value => this.classList.values.add(value),
      remove: value => this.classList.values.delete(value),
      contains: value => this.classList.values.has(value),
    };
  }

  append(...elements) { this.children.push(...elements); }
  replaceChildren(...elements) { this.children = [...elements]; }
  addEventListener(name, callback) { this.listeners[name] = callback; }
  querySelectorAll(selector) {
    const matches = [];
    const visit = element => {
      for (const child of element.children) {
        if (selector === "article.finding" && child.tagName === "article" && child.className === "finding") matches.push(child);
        visit(child);
      }
    };
    visit(this);
    return matches;
  }
}

async function runPopup({ findings, failure = null, categoriesOverride = null, extractedElements = [{ text: "test" }], diagnosticReport = null }) {
  const ids = ["scan", "status", "summary", "findings", "categories-status", "category-list", "diagnostics", "diagnostics-output"];
  const elements = Object.fromEntries(ids.map(id => [id, new MockElement(id === "scan" ? "button" : "div")]));
  elements.diagnostics.classList.add("hidden");
  elements.summary.classList.add("hidden");
  const categories = [
    { id: "fake_urgency", name: "Fake urgency" },
    { id: "false_scarcity", name: "False scarcity" },
    { id: "hidden_costs", name: "Hidden costs" },
    { id: "confirmshaming", name: "Confirmshaming" },
    { id: "misleading_information", name: "Misleading information" },
  ];
  const categoryResponse = categoriesOverride || categories;
  const chrome = {
    runtime: {
      getManifest: () => ({ version_name: "0.1.0-dev" }),
      sendMessage: async message => {
        if (message.type === "DARKGUARD_CATEGORIES") return { ok: true, data: { categories: categoryResponse } };
        if (failure) return { ok: false, error: failure };
        context.lastAnalyzePayload = message.payload;
        return {
          ok: true,
          data: {
            summary: { total_findings: findings.length, risk_level: findings.length ? "medium" : "low", mode: "rules_only", model_available: false },
            findings,
            diagnostics: { elements_received_by_backend: 3, findings_returned: findings.length },
          },
        };
      },
    },
    tabs: {
      query: async () => [{ id: 7, url: "https://shop.example/product" }],
      sendMessage: async () => ({ ok: true, payload: { page_url: "https://shop.example/product", page_title: "Product", elements: extractedElements, diagnostics: {}, diagnostic_report: diagnosticReport } }),
    },
  };
  const document = {
    getElementById: id => elements[id],
    createElement: tag => new MockElement(tag),
  };
  const context = { chrome, document, console: { info() {} }, Map, Array, Number, JSON, Error, Promise };
  vm.runInNewContext(fs.readFileSync("extension/popup/popup.js", "utf8"), context);
  await new Promise(resolve => setImmediate(resolve));
  await elements.scan.listeners.click();
  return { elements, payload: context.lastAnalyzePayload };
}

function allText(element) {
  return [element.textContent, ...element.children.map(allText)].join(" ");
}

(async () => {
  const finding = {
    category: "false_scarcity",
    risk_level: "low",
    evidence: ["Only 2 left", "Product options"],
    explanation: "A scarcity message was found.",
    recommendation: "Check stock details.",
  };
  const { elements: rendered } = await runPopup({ findings: [finding] });
  assert.deepEqual(rendered["category-list"].children.map(item => item.textContent), [
    "Fake urgency", "False scarcity", "Hidden costs", "Confirmshaming", "Misleading information",
  ]);
  assert.match(allText(rendered.findings), /False scarcity/);
  assert.match(allText(rendered.findings), /Only 2 left/);
  assert.match(allText(rendered.findings), /A scarcity message was found/);
  assert.match(allText(rendered.findings), /Check stock details/);
  assert.doesNotMatch(allText(rendered["category-list"]), /\[object Object\]/);
  assert.equal(JSON.parse(rendered["diagnostics-output"].textContent).backend.findings_rendered_in_popup, 1);
  assert.equal(rendered.status.textContent, "Scan complete.");

  const { elements: guarded, payload: guardedPayload } = await runPopup({ findings: [], extractedElements: [
    { element_id: "ok", tag: "P", text: "x".repeat(2000), context: "y".repeat(2000) },
    { element_id: "bad", tag: "DIV", text: "z".repeat(2001), context: "private" },
  ] });
  assert.equal(guarded.status.textContent, "Scan complete.");
  assert.equal(guarded.findings.children.length, 1);
  assert.equal(guardedPayload.elements.length, 1);
  assert.equal(guardedPayload.elements[0].text.length, 2000);
  assert.equal(guardedPayload.elements[0].context.length, 2000);
  assert.equal(guardedPayload.diagnostics.oversized_elements_excluded, 1);

  const report = { selected_by_tag: { P: 2 }, selected_by_priority: { semantic_text: 2 }, elements_omitted_by_300_cap: 0, selected_samples: [{ tag: "P", priority: "semantic_text", text: "Limited-time offer", context: "Weekend promotion" }] };
  const { elements: reported, payload: reportPayload } = await runPopup({ findings: [], diagnosticReport: report });
  assert.match(reported["diagnostics-output"].textContent, /Limited-time offer/);
  assert.equal(Object.hasOwn(reportPayload, "diagnostic_report"), false, "local samples must not be sent to the backend");

  const { elements: empty } = await runPopup({ findings: [] });
  assert.match(allText(empty.findings), /No matching rule signals/);

  const { elements: failed } = await runPopup({ findings: [], failure: "Backend unavailable" });
  assert.match(failed.status.textContent, /Scan failed: Backend unavailable/);
  assert.doesNotMatch(allText(failed.findings), /No matching rule signals/);

  const { elements: incomplete } = await runPopup({ findings: [{
    category: { id: "false_scarcity" },
    evidence: { text: "Only 2 left" },
    explanation: { detail: "not a string" },
  }] });
  const incompleteText = allText(incomplete.findings);
  assert.match(incompleteText, /False scarcity/);
  assert.match(incompleteText, /No explanation was provided/);
  assert.match(incompleteText, /Evidence: none provided/);
  assert.match(incompleteText, /Review the offer details/);
  assert.doesNotMatch(incompleteText, /\[object Object\]/);

  const { elements: badCategories } = await runPopup({ findings: [], categoriesOverride: [{ id: "bad", name: { value: "bad" } }, null] });
  assert.equal(badCategories["category-list"].children.length, 0);
  assert.match(badCategories["categories-status"].textContent, /no named categories/i);
  assert.doesNotMatch(allText(badCategories["category-list"]), /\[object Object\]/);
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
