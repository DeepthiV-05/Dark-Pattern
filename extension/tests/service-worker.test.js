const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

async function createWorker(fetchImpl) {
  let listener;
  const chrome = {
    runtime: {
      getManifest: () => ({ version_name: "0.1.0-dev" }),
      onMessage: { addListener: callback => { listener = callback; } },
    },
  };
  vm.runInNewContext(fs.readFileSync("extension/background/service-worker.js", "utf8"), {
    chrome,
    fetch: fetchImpl,
    AbortSignal,
    console: { info() {} },
    Error,
    JSON,
  });
  return async message => {
    let response;
    const returned = listener(message, {}, value => { response = value; });
    assert.equal(returned, true, "service worker must keep the response channel open");
    await new Promise(resolve => setImmediate(resolve));
    return response;
  };
}

(async () => {
  const requests = [];
  const respond = await createWorker(async (url, options) => {
    requests.push({ url, options });
    return { ok: true, json: async () => ({ categories: [{ id: "fake_urgency", name: "Fake urgency" }] }) };
  });

  const categories = await respond({ type: "DARKGUARD_CATEGORIES" });
  assert.equal(categories.ok, true);
  assert.equal(requests[0].url, "http://127.0.0.1:8010/categories");
  assert.equal(requests[0].options.method, "GET");

  const analyze = await respond({ type: "DARKGUARD_ANALYZE", payload: { elements: [] } });
  assert.equal(analyze.ok, true);
  assert.equal(requests[1].url, "http://127.0.0.1:8010/analyze");
  assert.equal(requests[1].options.method, "POST");
  assert.equal(JSON.parse(requests[1].options.body).elements.length, 0);

  const reject = await createWorker(async () => ({
    ok: false,
    status: 422,
    json: async () => ({ detail: [{ msg: "field required" }, { msg: "invalid type" }] }),
  }));
  const failed = await reject({ type: "DARKGUARD_ANALYZE", payload: { elements: [] } });
  assert.equal(failed.ok, false);
  assert.equal(failed.error, "field required; invalid type");
  assert.doesNotMatch(failed.error, /\[object Object\]/);
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
