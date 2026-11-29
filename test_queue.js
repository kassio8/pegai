const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {extractQueueIds} = require("./extension/popup/queue.js");
const {buildDownloadPayload} = require("./extension/popup/download.js");

test("manifests Chrome e Firefox têm a mesma versão", () => {
  const extension = path.join(__dirname, "extension");
  const chrome = JSON.parse(fs.readFileSync(path.join(extension, "manifest.chrome.json"), "utf8"));
  const firefox = JSON.parse(fs.readFileSync(path.join(extension, "manifest.firefox.json"), "utf8"));
  assert.equal(chrome.version, firefox.version);
});

function documentWith(selectors) {
  return {querySelectorAll(selector) {
    return (selectors[selector] || []).map((href) => ({
      href,
      getAttribute: () => href,
    }));
  }};
}

test("extractQueueIds keeps queue order and removes duplicates", () => {
  const doc = documentWith({
    'ytd-playlist-panel-video-renderer a#wc-endpoint': [
      "/watch?v=AAAAAAAAAAA", "/watch?v=BBBBBBBBBBB", "/watch?v=AAAAAAAAAAA",
    ],
  });
  assert.deepEqual(extractQueueIds(doc), ["AAAAAAAAAAA", "BBBBBBBBBBB"]);
});

test("extractQueueIds uses simulated global document without arguments", () => {
  globalThis.document = documentWith({
    'ytd-playlist-panel-video-renderer a#wc-endpoint': ["/watch?v=AAAAAAAAAAA"],
  });
  assert.deepEqual(extractQueueIds(), ["AAAAAAAAAAA"]);
  delete globalThis.document;
});

test("extractQueueIds falls back and rejects invalid IDs", () => {
  const doc = documentWith({
    'ytd-playlist-panel-video-renderer a#wc-endpoint': [],
    'ytd-playlist-panel-renderer a[href*=\"/watch?v=\"]': [
      "/watch?v=CCCCCCCCCCC", "/watch?v=short",
    ],
  });
  assert.deepEqual(extractQueueIds(doc), ["CCCCCCCCCCC"]);
});

test("extractQueueIds is self-contained when serialized", () => {
  const source = String(extractQueueIds);
  const isolated = new Function(`return (${source});`)();
  const doc = documentWith({
    'ytd-playlist-panel-video-renderer a#wc-endpoint': ["/watch?v=BBBBBBBBBBB"],
  });
  assert.deepEqual(isolated(doc), ["BBBBBBBBBBB"]);
});

for (const mode of ["video", "audio"]) {
  test(`payload vídeo sem ids (${mode})`, () => {
    const payload = buildDownloadPayload({id: "1", scope: "video", url: "https://youtu.be/AAAAAAAAAAA", mode, perfil: "compativel", formatId: "137"});
    assert.equal(payload.mode, mode);
    assert.equal(payload.playlist, false);
    assert.equal(payload.url, "https://youtu.be/AAAAAAAAAAA");
    assert.equal("ids" in payload, false);
  });

  test(`payload fila com ids (${mode})`, () => {
    const payload = buildDownloadPayload({id: "1", scope: "queue", mode, perfil: "compativel", ids: ["AAAAAAAAAAA", "BBBBBBBBBBB"], maxHeight: "1080"});
    assert.equal(payload.mode, mode);
    assert.deepEqual(payload.ids, ["AAAAAAAAAAA", "BBBBBBBBBBB"]);
    assert.equal("url" in payload, false);
    assert.equal("playlist" in payload, false);
  });

  test(`payload playlist sem ids (${mode})`, () => {
    const payload = buildDownloadPayload({id: "1", scope: "playlist", url: "https://youtube.com/playlist?list=PL123", mode, perfil: "compativel", maxHeight: "720"});
    assert.equal(payload.mode, mode);
    assert.equal(payload.playlist, true);
    assert.equal("ids" in payload, false);
  });
}
