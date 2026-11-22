# Detection pipeline audit

## Request and result path

| Stage | Input and transformation | Filters, failures, and possible signal loss |
|---|---|---|
| Page DOM | The top frame's `body *` descendants are inspected. Visible text comes from `innerText`, then `aria-label` or `title`. | Browser-only pages are rejected by the popup. Hidden nodes, form controls, contenteditable areas, scripts, styles, and nodes with no useful text are excluded. Shadow roots are not traversed. The content script does not scan child frames. |
| Content script | Waits up to 1.6 seconds for the DOM to settle, collects visible text and nearby context, deduplicates exact text/context pairs, prioritizes actionable and text-bearing nodes, and sends at most 300 elements. Text longer than 2,000 characters is shortened at both ends rather than discarded. | Delayed content inserted after the settle window can still be missed. The 300 item cap still excludes content on very large pages; diagnostics show this. Truncation can omit a phrase located in the middle of a long single node. |
| Popup | Requires an active HTTP(S) tab, requests extraction, then forwards the page payload to the service worker. | Missing content script (often a page not reloaded after extension load) and inaccessible pages produce visible errors. A failed content message is translated into a reload instruction. |
| Service worker | POSTs JSON to `http://127.0.0.1:8001/analyze`, waits at most 15 seconds, and returns response JSON. | Backend down, timeout, invalid response, or non-2xx status returns an error to the popup. Host permission is limited to localhost. |
| FastAPI and Pydantic | Validates `AnalyzeRequest`; each element permits up to 2,000 text and context characters, and the request permits up to 300 elements. Extra fields are ignored except the count-only diagnostics map. | Validation errors return 422; more than configured `MAX_ELEMENTS` returns 413. Pydantic rejects oversized strings rather than silently shortening them. |
| Detection engine | Calls the optional binary BERT predictor for context, then `evaluate_element` for category-specific rules. | The binary classifier does not create any of the five category findings. Hidden or blank elements produce no rule checks. |
| Rule matching | Every applicable element is checked against each of five case-insensitive regex rules over `text + context`. One finding per category per element is produced on a match. | No semantic inference, image/OCR scan, CSS/layout analysis, inventory verification, or advertised-to-checkout price comparison exists. Wording not represented in the patterns is a false-negative route. |
| Finding and summary | Pydantic validates each finding. Risk summary is the highest assigned severity (`high`, then `medium`, else `low`). | A matched phrase is only a potential signal. Severity is not a probability or a claim that deception is verified. |
| Popup rendering | Findings are inserted with `textContent`, evidence and explanation are rendered, and a no-match message is shown for an empty list. | A valid empty response is shown as “No matching rule signals”; API errors are shown in status. Popup diagnostics count rendered result cards. |

### Most likely paths to zero findings

Before the latest fix, [content.js](../extension/content/content.js) silently discarded an element when its `innerText` exceeded 500 characters, stopped after 300 candidates, grouped candidates by tag family, and did not wait for late hydration. After extraction, [rules.py](../backend/app/detection/rules.py) only matched a small phrase set. The BERT binary prediction was never mapped to these five categories, so it could not rescue a missed rule match. These are the exact stages where potential findings were lost.

The extraction code now truncates long text rather than discarding it, ranks candidates and awaits a short DOM settle window. The regex rules were adjusted to avoid treating ordinary sale-end dates, neutral opt-outs, transparent fee breakdowns, or conditional free-shipping promotions as findings. These changes improve known coverage but do not prove broad real-world detection accuracy.

## Rule audit

| Category | Objective and matching conditions | Context requirements | False-positive risks | False-negative risks and structural signals unavailable |
|---|---|---|---|---|
| Urgency (`fake_urgency`) | Match pressure language such as “hurry”, “act now”, “last chance”, short countdowns, “order within N”, and “while the offer lasts”. Case-insensitive, text plus nearest context. | No required context; nearby text is searched with the element. | A real limited promotion can still create pressure; a match does not establish a fake deadline. | Novel euphemisms, visual countdown timers, timer resets, or deadlines rendered only as images. No repeated-visit/timer state is collected. |
| Scarcity (`false_scarcity`) | Match “only N left/in stock”, “few left”, “selling fast”, “almost sold out”, and “limited stock”. | No required context. A phrase in adjacent context can match. | Stock may be accurate. The extension cannot verify inventory or distinguish a real count from an invented one. | “Popular choice”, stock bars, availability widgets, and wording outside the list. No inventory source or historic sampling. |
| Hidden costs | Match a fee/charge/tax/duty disclosed at checkout or added later, or a cost explicitly excluded from the displayed price. A fee noun alone no longer triggers. | Requires the fee/cost wording and late-addition/disclosure wording in the same element plus context, within bounded regex spans. | A seller may transparently disclose a later fee in the scanned context. | Fees shown on an unscanned checkout step or in an image; deciding whether advertised price omitted a mandatory fee requires checkout state and price comparison. |
| Confirmshaming | Match opt-out text that explicitly frames declining as not wanting savings, preferring to pay more/full price, or not caring about discounts. | No required context, though context is included in the search. | A quote or discussion of the phrase could match; inspect the dialog and paired opt-in wording. | Shame language with different wording, emoji/icon-only choices, or layout that makes the neutral choice hard to find. No DOM relationship analysis of paired buttons. |
| Misleading promotional claims | Match absolute claims such as “100% risk-free”, “lowest price you’ll find”, “always the cheapest”, or “guaranteed lowest prices”. | No required context. | An absolute claim may be substantiated or covered by terms; no truth verification is performed. | Claims expressed indirectly or as graphics. No competitor price, terms, or product data source is checked. |

All matching is Unicode-aware and case-insensitive through Python `re.IGNORECASE` and Unicode word boundaries. Text and context are whitespace-normalized by the extension; API clients receive the same backend normalization only as trimming/truncation, not Unicode punctuation folding.

## Diagnostics and privacy

The development extension is marked `0.1.0-dev`; it reports count-only metrics in the popup’s **Developer scan diagnostics** section and extension console. It never logs page text, URL, selectors, field values, or the request body. Backend count logs are off by default; enable them with `DARKGUARD_DIAGNOSTICS=1`. Backend logs contain only a random scan ID and numeric counts. Remove `-dev` from `version_name` in a production package and leave backend diagnostics disabled.

The scan counters include DOM descendants examined, visible eligible nodes, text-bearing nodes, excluded nodes, text/context characters sent, elements sent/received/processed, rules evaluated, rule matches, findings returned, and findings rendered. `elements_excluded` includes unsupported, hidden, blank, duplicate, and over-budget nodes; it is an aggregate rather than a per-reason breakdown.

## Test evaluation and real-world protocol

`backend/tests/fixtures/rule_benchmark.json` is a curated synthetic fixture set with four positive and four negative examples per category, including text/context combinations. The benchmark script reports TP, FP, FN, TN, precision, recall, and F1 for this set only. These numbers are rule-fixture behavior, not real-world performance estimates.

For real-world evaluation, label representative pages independently and save the exact visible text/context snippets and expected category labels. Keep pages partitioned by site in any future train/evaluation split. Manual Chrome protocol:

1. Product listing: scan after filters and product cards finish loading; record extraction counters and findings.
2. Product detail: scan once immediately after load and once after variant/availability updates; compare counters and evidence.
3. Cart: add a test item manually, scan before any checkout action; compare displayed subtotal, shipping, tax, and totals.
4. Checkout: use a test environment or stop before placing an order; scan each visible step and compare the fee/price disclosure with the cart. Never complete payment as part of verification.
5. For each page, inspect DevTools console for count-only diagnostics and note iframe, shadow-root, or late-loaded content that is absent. Reload the extension and page after unpacked extension changes.
