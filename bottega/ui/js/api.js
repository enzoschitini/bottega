/* `api` is the only way to reach Python: Promises instead of callbacks, objects instead of
   JSON strings. It is filled when `apiReady` resolves. */
const api = {};
let bridgeObjects = null; /* raw channel (or mock) objects */

const apiReady = new Promise(resolve => {
  const connect = objects => {
    bridgeObjects = objects;
    const call = (object, name) => (...args) => new Promise(done => objects[object][name](...args, done));
    const parsed = (object, name) => (...args) => call(object, name)(...args).then(text => text ? JSON.parse(text) : null);
    const { terminal, store, http, project, windowApi, system, agent } = objects;
    Object.assign(api, {
      terminal: {
        start: call("terminal", "start"), /* (sid, shell, cwd, command, cols, rows) -> "" | error code */
        write: call("terminal", "write"),
        resize: call("terminal", "resize"),
        kill: call("terminal", "kill"),
        shells: parsed("terminal", "shells"), /* -> string[] */
        portHolder: parsed("terminal", "portHolder"), /* (port) -> {pid, name, sid} | null */
        stats: parsed("terminal", "stats"), /* -> {sid: {cpu, mem}} */
        output: terminal.output, /* connect((sid, data) => …) */
        exited: terminal.exited, /* connect((sid, code) => …) */
      },
      store: {
        load: parsed("store", "load"), /* -> {data, recovered} */
        save: data => call("store", "save")(JSON.stringify(data)),
        exportData: call("store", "exportData"),
        importData: call("store", "importData"),
        pickFolder: call("store", "pickFolder"), /* (current) -> path | "" */
      },
      http: {
        /* request: the saved request plus the project's `base` */
        send: (rid, request) => call("http", "send")(rid, JSON.stringify(request)),
        waitPort: call("http", "waitPort"), /* (rid, port, timeoutMs) */
        cancel: call("http", "cancel"), /* (rid): no answer is given for it */
        toCurl: request => call("http", "toCurl")(JSON.stringify(request)),
        fromCurl: parsed("http", "fromCurl"), /* -> {method, url, headers, body} | null */
        response: { connect: fn => http.response.connect((rid, text) => fn(rid, JSON.parse(text))) },
        portReady: http.portReady, /* connect((rid, ok) => …) */
      },
      project: {
        detect: parsed("project", "detect"), /* (path) -> [{name, cmd, file}] */
        readRepo: parsed("project", "readRepo"), /* (path) -> {commands, requests} | null */
        openFolder: call("project", "openFolder"), /* (path) -> "" | "cwd_missing" */
        writeRepo: call("project", "writeRepo"), /* (path, text) -> "" | error code */
      },
      agent: {
        load: parsed("agent", "load"), /* -> the saved agents */
        save: list => call("agent", "save")(JSON.stringify(list)),
        start: call("agent", "start"), /* (aid, cwd, session) -> "" | error code */
        send: (aid, text, images) => call("agent", "send")(aid, text, JSON.stringify(images)),
        configure: call("agent", "configure"), /* (aid, "mode" | "model" | "effort", value) */
        files: parsed("agent", "files"), /* (folder, query) -> string[] */
        answer: call("agent", "answer"), /* (aid, request, allow) */
        interrupt: call("agent", "interrupt"),
        close: call("agent", "close"),
        event: { connect: fn => agent.event.connect((aid, text) => fn(aid, JSON.parse(text))) },
      },
      system: {
        stats: parsed("system", "stats"), /* -> {cpu, mem, gpu}: 0 to 100, or null if unknown */
        keepAwake: call("system", "keepAwake"), /* (on) -> whether the screen is being kept on */
      },
      windowApi: {
        ...Object.fromEntries(["minimize", "close", "toggleMaximize", "startDrag", "startResize", "quit", "flushed", "notify"]
          .map(name => [name, call("windowApi", name)])),
        applySettings: settings => call("windowApi", "applySettings")(JSON.stringify(settings)),
      },
    });
    resolve(api);
  };
  /* The mock is only for an ordinary browser. Inside the app (window.qt) it would look as if
     everything worked while nothing is run or saved: fail where it can be seen instead. */
  if (!window.qt) return connect(createMockBridge());
  if (!window.QWebChannel) return bridgeFailed();
  new QWebChannel(qt.webChannelTransport, channel => {
    const missing = ["terminal", "store", "http", "project", "windowApi", "system", "agent"].some(name => !channel.objects[name]);
    if (missing) return bridgeFailed();
    connect(channel.objects);
  });
});
function bridgeFailed() {
  const message = document.createElement("div");
  message.id = "bridgeError";
  message.setAttribute("role", "alert");
  message.style.cssText = "position:fixed;inset:0;z-index:100;display:grid;place-content:center;padding:32px;white-space:pre-line;text-align:center;background:var(--chrome);color:var(--text)";
  message.textContent = "Bottega could not connect to the application. Quit it from the tray icon and open it again.\n\n"
    + "Bottega non riesce a collegarsi all'applicazione. Chiudilo dall'icona nella barra e riaprilo.\n\n"
    + "O Bottega não conseguiu se conectar ao aplicativo. Saia pelo ícone da bandeja e abra de novo.";
  document.body.append(message);
}
