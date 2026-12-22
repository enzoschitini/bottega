/* `api` is the only way to reach Python: Promises instead of callbacks, objects instead of
   JSON strings. It is filled when `apiReady` resolves. */
const api = {};
let bridgeObjects = null; /* raw channel (or mock) objects */

const apiReady = new Promise(resolve => {
  const connect = objects => {
    bridgeObjects = objects;
    const call = (object, name) => (...args) => new Promise(done => objects[object][name](...args, done));
    const parsed = (object, name) => (...args) => call(object, name)(...args).then(text => text ? JSON.parse(text) : null);
    const { terminal, store, http, windowApi } = objects;
    Object.assign(api, {
      terminal: {
        start: call("terminal", "start"), /* (sid, shell, cwd, command, cols, rows) -> "" | error code */
        write: call("terminal", "write"),
        resize: call("terminal", "resize"),
        kill: call("terminal", "kill"),
        shells: parsed("terminal", "shells"), /* -> string[] */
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
        toCurl: request => call("http", "toCurl")(JSON.stringify(request)),
        fromCurl: parsed("http", "fromCurl"), /* -> {method, url, headers, body} | null */
        response: { connect: fn => http.response.connect((rid, text) => fn(rid, JSON.parse(text))) },
        portReady: http.portReady, /* connect((rid, ok) => …) */
      },
      windowApi: {
        ...Object.fromEntries(["minimize", "close", "toggleMaximize", "startDrag", "startResize", "quit"]
          .map(name => [name, call("windowApi", name)])),
        applySettings: settings => call("windowApi", "applySettings")(JSON.stringify(settings)),
      },
    });
    resolve(api);
  };
  if (window.qt && window.QWebChannel) new QWebChannel(qt.webChannelTransport, channel => connect(channel.objects));
  else connect(createMockBridge());
});
