const api = globalThis.browser ?? globalThis.chrome;

const HOST_NAME = "br.pegai.host";
const popupPorts = new Set();
let nativePort = null;
let state = {
  status: "idle",
  info: null,
  progress: null,
  summary: null,
  error: null
};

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

function broadcast(message) {
  for (const port of popupPorts) {
    try { port.postMessage(message); } catch (_) { popupPorts.delete(port); }
  }
}

function setState(patch) {
  state = {...state, ...patch};
  broadcast({type: "state", state});
}

function connectNative() {
  if (nativePort) return nativePort;
  try {
    nativePort = api.runtime.connectNative(HOST_NAME);
    nativePort.onMessage.addListener(handleNativeMessage);
    nativePort.onDisconnect.addListener(() => {
      nativePort = null;
      if (state.status === "running") setState({status: "error", error: "Host desconectado durante o download."});
    });
    return nativePort;
  } catch (_) {
    setState({status: "error", error: "Host não instalado. Execute install.py e reinicie o navegador."});
    return null;
  }
}

function sendNative(message) {
  const port = connectNative();
  if (!port) return false;
  try {
    port.postMessage(message);
    return true;
  } catch (_) {
    setState({status: "error", error: "Não foi possível comunicar com o host. Execute install.py."});
    return false;
  }
}

function handleNativeMessage(message) {
  if (message.event === "started") setState({status: "running", progress: null, summary: null, error: null});
  else if (message.event === "progress") setState({progress: message});
  else if (message.event === "item_error") setState({lastItemError: message});
  else if (message.event === "done") setState({status: "done", progress: null, summary: message.summary, error: null});
  else if (message.event === "error") setState({status: "error", error: message.error});
  else if (message.action === "info" && message.ok) setState({info: message, error: null});
  else if (message.ok === false) setState({status: "error", error: message.error});
  broadcast({type: "host", message});
}

api.runtime.onConnect.addListener((port) => {
  if (port.name !== "popup") return;
  popupPorts.add(port);
  port.postMessage({type: "state", state});
  port.onDisconnect.addListener(() => popupPorts.delete(port));
  port.onMessage.addListener((message) => {
    if (message.type !== "host") return;
    if (message.message.action === "download") setState({status: "starting", error: null, summary: null});
    sendNative(message.message);
  });
});
