function buildDownloadPayload(estado) {
  const payload = {id: estado.id, action: "download", mode: estado.mode, perfil: estado.perfil};
  if (!["video", "audio"].includes(payload.mode)) throw new Error("Formato inválido.");
  if (!["compativel", "maxima"].includes(payload.perfil)) throw new Error("Perfil inválido.");
  if (estado.scope === "video") {
    payload.url = estado.url;
    payload.playlist = false;
    if (estado.formatId) payload.format_id = estado.formatId;
  } else if (estado.scope === "queue") {
    if (!Array.isArray(estado.ids) || !estado.ids.length) throw new Error("Fila vazia.");
    payload.ids = [...estado.ids];
    if (estado.maxHeight) payload.max_height = Number(estado.maxHeight);
  } else if (estado.scope === "playlist") {
    payload.url = estado.url;
    payload.playlist = true;
    if (estado.maxHeight) payload.max_height = Number(estado.maxHeight);
  } else throw new Error("Escopo inválido.");
  return payload;
}

function describeDownload(estado, count) {
  const format = estado.mode === "audio" ? "MP3" : "MP4";
  if (estado.scope === "video") return `Vai baixar: 1 vídeo (${format})`;
  if (estado.scope === "queue") return `Vai baixar: ${count || estado.ids?.length || 0} faixas da fila (${format})`;
  return `Vai baixar: playlist inteira (${format})`;
}

globalThis.buildDownloadPayload = buildDownloadPayload;
globalThis.describeDownload = describeDownload;
if (typeof module !== "undefined") module.exports = {buildDownloadPayload, describeDownload};
