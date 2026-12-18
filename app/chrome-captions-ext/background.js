// background.js — Service Worker MV3: reenvía subtítulos a Casa Z sin bloqueos de Mixed Content.
const ENDPOINT = "http://127.0.0.1:7777/api/captions";

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || msg.type !== "casa_z_caption") return;
  fetch(ENDPOINT, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(msg.payload || {}),
  })
    .then((r) => r.json().catch(() => ({ ok: r.ok })))
    .then((data) => sendResponse({ ok: true, data }))
    .catch((err) => sendResponse({ ok: false, error: String(err) }));
  return true;
});
