const API_BASE_URL = "http://127.0.0.1:8010";

function apiErrorMessage(data, status) {
  if (typeof data?.detail === "string") return data.detail;
  if (Array.isArray(data?.detail)) {
    const messages = data.detail
      .map(item => typeof item?.message === "string" ? item.message : typeof item?.msg === "string" ? item.msg : "")
      .filter(Boolean);
    if (messages.length) return messages.join("; ");
  }
  return `Backend returned ${status}`;
}

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message?.type !== "DARKGUARD_ANALYZE" && message?.type !== "DARKGUARD_CATEGORIES") return;
  const diagnosticsEnabled = /-dev\b/i.test(chrome.runtime.getManifest().version_name || "");
  const isCategoriesRequest = message.type === "DARKGUARD_CATEGORIES";
  if (!isCategoriesRequest && diagnosticsEnabled) console.info("DarkGuard extension request diagnostics", message.payload?.diagnostics || {});
  fetch(`${API_BASE_URL}/${isCategoriesRequest ? "categories" : "analyze"}`, {
    method: isCategoriesRequest ? "GET" : "POST",
    ...(isCategoriesRequest ? {} : {
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(message.payload),
    }),
    signal: AbortSignal.timeout(15000)
  }).then(async response => {
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(apiErrorMessage(data, response.status));
    if (!isCategoriesRequest && diagnosticsEnabled) console.info("DarkGuard API response diagnostics", data.diagnostics || {});
    sendResponse({ ok: true, data });
  }).catch(error => sendResponse({ ok: false, error: error.message || "Unable to reach DarkGuard AI backend" }));
  return true;
});
