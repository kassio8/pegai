function extractQueueIds(doc = document) {
  const validId = /^[A-Za-z0-9_-]{11}$/;
  const selectors = [
    'ytd-playlist-panel-video-renderer a#wc-endpoint',
    'ytd-playlist-panel-renderer a[href*="/watch?v="]',
  ];
  const ids = [];
  const seen = new Set();
  for (const selector of selectors) {
    for (const anchor of doc.querySelectorAll(selector)) {
      const href = anchor.getAttribute("href") || anchor.href;
      if (!href) continue;
      let id;
      try {
        id = new URL(href, "https://www.youtube.com").searchParams.get("v");
      } catch (_) {
        continue;
      }
      if (validId.test(id || "") && !seen.has(id)) {
        seen.add(id);
        ids.push(id);
      }
    }
    if (ids.length) break;
  }
  return ids;
}

globalThis.extractQueueIds = extractQueueIds;
if (typeof module !== "undefined") module.exports = {extractQueueIds};
