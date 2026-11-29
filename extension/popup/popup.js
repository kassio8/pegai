const api = globalThis.browser ?? globalThis.chrome;

function promiseCall(method, context, ...args) {
  return new Promise((resolve, reject) => {
    let settled = false;
    const done = (value) => { if (!settled) { settled = true; resolve(value); } };
    const fail = (error) => { if (!settled) { settled = true; reject(error); } };
    try {
      const result = method.call(context, ...args, done);
      if (result && typeof result.then === "function") result.then(done, fail);
      else if (result !== undefined) done(result);
    } catch (firstError) {
      try {
        const result = method.call(context, ...args);
        if (result && typeof result.then === "function") result.then(done, fail);
        else done(result);
      } catch (secondError) { fail(secondError || firstError); }
    }
  });
}

const $ = (id) => document.getElementById(id);
$("version").textContent = `v${api.runtime.getManifest().version}`;
const port = api.runtime.connect({name: "popup"});
let currentUrl = "";
let currentTabId = null;
let currentInfo = null;
let scopeTouched = false;

function showError(message) { $("error").textContent = message; $("error").hidden = !message; }
function hide(id, value) { $(id).hidden = value; }
function isYouTube(url) { try { const host = new URL(url).hostname.toLowerCase(); return host === "youtu.be" || host === "youtube.com" || host.endsWith(".youtube.com"); } catch (_) { return false; } }

function renderState(state) {
  const running = state.status === "running" || state.status === "starting";
  hide("progress", !running);
  hide("done", state.status !== "done");
  if (state.error) showError(state.error);
  if (running) {
    const p = state.progress;
    $("progressText").textContent = p?.title || "Baixando…";
    $("progressPercent").textContent = p?.percent || "";
    const number = parseFloat(String(p?.percent || "").replace(",", "."));
    $("progressBar").value = Number.isFinite(number) ? number : 0;
    $("progressMeta").textContent = p ? `${p.item || 1}/${p.total || 1} · ${p.speed || "velocidade indisponível"} · ETA ${p.eta || "—"}` : "Preparando…";
  }
  if (state.status === "done" && state.summary) {
    const s = state.summary;
    const failures = s.failures?.length ? `Falhas:\n${s.failures.join("\n")}` : "Nenhuma falha.";
    const done = $("done");
    done.replaceChildren();
    const summary = document.createElement("p");
    summary.textContent = `Concluído: ${s.saved || 0} de ${s.total || 1}.`;
    done.append(summary);
    const failureText = document.createElement("pre");
    failureText.textContent = failures;
    done.append(failureText);
    if (s.failure_details?.length) {
      const details = document.createElement("details");
      details.innerHTML = "<summary>Detalhes</summary>";
      const full = document.createElement("pre");
      full.textContent = s.failure_details.map((item) => `${String(item.index).padStart(2, "0")} - ${item.title}: ${item.error}`).join("\n");
      details.append(full);
      done.append(details);
    }
  }
}

function renderInfo(info) {
  currentInfo = info;
  hide("loading", true); hide("info", false);
  $("title").textContent = info.title || "Vídeo sem título";
  $("channel").textContent = info.uploader ? `Canal: ${info.uploader}` : info.count != null ? `${info.count} itens na playlist` : "";
  const hasList = currentUrl.includes("list=");
  hide("playlistChoice", !hasList);
  const isMixWatch = /^https?:\/\/[^/]*youtube\.com\/watch\?/i.test(currentUrl) && /(?:^|&)list=RD/i.test(new URL(currentUrl).search);
  $("queueOption").hidden = !isMixWatch;
  if (!scopeTouched) {
    if (isMixWatch) $("scope").value = "queue";
    else if (hasList) $("scope").value = info.type === "playlist" ? "playlist" : "video";
  }
  $("mixNotice").textContent = `Mix do YouTube: a fila exata usa somente faixas já carregadas na página. A alternativa pelo YouTube pode diferir da fila exibida. Baixa até ${info.playlist_limit || 50} itens.`;
  $("mixNotice").hidden = !/list=RD/i.test(currentUrl);
  const quality = $("quality"); quality.replaceChildren();
  if (info.qualities?.length) {
    quality.append(new Option("Melhor qualidade", ""));
    for (const item of info.qualities) quality.append(new Option(item.description, item.format_id));
  } else quality.append(new Option("Melhor qualidade", ""));
  updateFields();
}

function updateFields() {
  const playlist = ["playlist", "queue"].includes($("scope").value) && !$("playlistChoice").hidden;
  const audio = $("mode").value === "audio";
  hide("profileField", audio);
  hide("qualityField", audio || playlist);
  hide("heightField", audio || !playlist);
}

function readDownloadState() {
  const scope = $("scope").value;
  return {
    id: `download-${Date.now()}`,
    scope,
    url: currentUrl,
    mode: $("mode").value,
    perfil: $("profile").value,
    formatId: scope === "video" ? $("quality").value : "",
    maxHeight: ["playlist", "queue"].includes(scope) ? $("height").value : "",
  };
}

function showDownloadSummary(state, count) {
  $("downloadSummary").textContent = describeDownload(state, count);
  hide("downloadSummary", false);
}

async function load() {
  try {
    const tabs = await promiseCall(api.tabs.query, api.tabs, {active: true, currentWindow: true});
    currentTabId = tabs?.[0]?.id;
    currentUrl = tabs?.[0]?.url || "";
    if (!isYouTube(currentUrl)) throw new Error("Abra um vídeo ou playlist do YouTube.");
    port.postMessage({type: "host", message: {id: `info-${Date.now()}`, action: "info", url: currentUrl}});
  } catch (error) { hide("loading", true); showError(error.message); }
}

port.onMessage.addListener((message) => {
  if (message.type === "state") { renderState(message.state); if (message.state.info) renderInfo(message.state.info); }
  if (message.type === "host" && message.message.action === "info") {
    if (message.message.ok) renderInfo(message.message); else showError(message.message.error);
  }
  if (message.type === "host" && message.message.event === "error") showError(message.message.error);
});

$("mode").addEventListener("change", () => { updateFields(); hide("downloadSummary", true); });
$("scope").addEventListener("change", () => { scopeTouched = true; updateFields(); hide("downloadSummary", true); });
$("download").addEventListener("click", () => {
  const state = readDownloadState();
  showError("");
  if (state.scope !== "queue") {
    showDownloadSummary(state);
    port.postMessage({type: "host", message: buildDownloadPayload(state)});
    return;
  }
  promiseCall(api.scripting.executeScript, api.scripting, {target: {tabId: currentTabId}, func: extractQueueIds})
    .then((results) => {
      const ids = results?.[0]?.result || [];
      if (!ids.length) throw new Error("Fila não carregada. O Mix será baixado pelo YouTube; a ordem pode diferir da fila exibida.");
      $("queueCount").textContent = `${ids.length} faixas na fila (somente faixas já carregadas).`;
      hide("queueCount", false);
      const queued = {...state, ids};
      showDownloadSummary(queued, ids.length);
      port.postMessage({type: "host", message: buildDownloadPayload(queued)});
    })
    .catch((error) => {
      const reason = error?.message || String(error);
      $("mixNotice").textContent = `Não foi possível ler a fila já carregada. Motivo: ${reason} O Mix será baixado pelo YouTube; a ordem pode diferir da fila exibida.`;
      $("mixNotice").hidden = false;
      const fallback = {...state, scope: "playlist"};
      showDownloadSummary(fallback);
      port.postMessage({type: "host", message: buildDownloadPayload(fallback)});
    });
});
$("cancel").addEventListener("click", () => port.postMessage({type: "host", message: {id: `cancel-${Date.now()}`, action: "cancel"}}));
load();
