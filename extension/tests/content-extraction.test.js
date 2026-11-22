const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

class MockElement {
  constructor(tagName, text = "", children = []) {
    this.tagName = tagName.toUpperCase();
    this.innerText = text;
    this.children = children;
    this.childNodes = text ? [{ nodeType: 3, textContent: text }] : [];
    this.children.forEach(child => { child.parentElement = this; });
    this.parentElement = null;
    this.previousElementSibling = null;
    this.nextElementSibling = null;
    this.classList = [];
    this.className = "";
    this.id = "";
    this.isContentEditable = false;
  }
  getAttribute(name) { return name === "aria-label" || name === "title" ? "" : null; }
  closest() { return null; }
  getBoundingClientRect() { return { width: 20, height: 20 }; }
}

function extract(elements) {
  const document = { querySelectorAll: () => elements, title: "Amazon-style catalog" };
  const context = {
    document,
    location: { href: "https://shop.example/" },
    window: { getComputedStyle: () => ({ display: "block", visibility: "visible", opacity: "1" }) },
    chrome: { runtime: { getManifest: () => ({ version_name: "0.1.0-dev" }), onMessage: { addListener() {} } } },
    CSS: { escape: value => value },
    console: { info() {} },
    setTimeout,
    clearTimeout,
    Set,
    Map,
    Promise,
  };
  vm.runInNewContext(fs.readFileSync("extension/content/content.js", "utf8"), context);
  return context.extractPage();
}

function assertBounded(payload) {
  for (const element of payload.elements) {
    assert.ok(element.text.length <= 2000, `text was ${element.text.length} chars`);
    assert.ok(element.context.length <= 2000, `context was ${element.context.length} chars`);
  }
}

const short = extract([new MockElement("P", "Only 2 items left")]);
assert.equal(short.elements[0].text, "Only 2 items left");
assertBounded(short);

const exact = extract([new MockElement("P", "a".repeat(2000))]);
assert.equal(exact.elements.length, 1);
assert.equal(exact.elements[0].text.length, 2000);

const longWithMiddleSignal = `start ${"ordinary copy ".repeat(100)} Hurry, only 2 items left! ${"more ordinary copy ".repeat(100)}`;
const chunks = extract([new MockElement("P", longWithMiddleSignal)]);
assert.ok(chunks.elements.length > 1);
assert.ok(chunks.elements.every(item => item.text.length <= 2000));
assert.ok(chunks.elements.some(item => item.text.includes("Hurry, only 2 items left")));

const nav = new MockElement("NAV", "", [new MockElement("A", "Shop by category"), new MockElement("A", "Today's deals")]);
nav.innerText = `Amazon navigation ${"Departments Account Orders Cart ".repeat(300)}`;
const promo = new MockElement("SECTION", "", [new MockElement("P", "Extra 30% off selected products")]);
promo.innerText = `Great deals today ${"banner offer discount description ".repeat(100)}`;
const productA = new MockElement("ARTICLE", "", [new MockElement("SPAN", "Wireless headphones"), new MockElement("STRONG", "$49.99")]);
productA.innerText = "Wireless headphones $49.99";
const productB = new MockElement("ARTICLE", "", [new MockElement("SPAN", "USB charger"), new MockElement("STRONG", "$9.99")]);
productB.innerText = "USB charger $9.99";
const amazon = extract([nav, ...nav.children, promo, ...promo.children, productA, ...productA.children, productB, ...productB.children]);
assertBounded(amazon);
assert.ok(amazon.diagnostics.parent_containers_skipped > 0);
assert.ok(amazon.elements.some(item => item.text.includes("Extra 30% off")));
assert.ok(amazon.elements.some(item => item.text.includes("Wireless headphones")));
assert.ok(amazon.elements.some(item => item.text.includes("USB charger")));
assert.ok(!amazon.elements.some(item => item.text.includes("Departments Account Orders Cart")));

const repeatedParent = new MockElement("DIV", "", [new MockElement("SPAN", "Only 2 items left")]);
repeatedParent.innerText = "Only 2 items left";
const repeated = extract([repeatedParent, ...repeatedParent.children, new MockElement("SPAN", "Only 2 items left")]);
assert.ok(repeated.diagnostics.duplicate_text_elements_removed >= 1);
assert.equal(repeated.elements.filter(item => item.text === "Only 2 items left").length, 1);

const crowdedLinks = Array.from({ length: 305 }, (_, index) => new MockElement("A", `Navigation option ${index}`));
const crowdedPage = extract([...crowdedLinks, new MockElement("P", "Only 2 items left")]);
assert.equal(crowdedPage.elements.length, 300);
assert.equal(crowdedPage.diagnostic_report.selected_by_tag.A, 300);
assert.equal(crowdedPage.diagnostic_report.elements_omitted_by_300_cap, 6);
assert.equal(crowdedPage.diagnostic_report.selected_by_priority.actionable, 300);
assert.equal(crowdedPage.elements.some(item => item.text === "Only 2 items left"), false);
assert.ok(crowdedPage.diagnostic_report.selected_samples.length <= 8);

const privateSample = extract([new MockElement("P", "Limited-time offer contact user@example.com")]);
assert.equal(privateSample.diagnostic_report.selected_samples.length, 0);

console.log("content extraction regressions passed");
