/* Stand-in for the bridge objects when the interface is opened in an ordinary browser.
   Same shape as QWebChannel objects: the last argument of a slot call receives the result,
   compound values are JSON strings and signals have connect(). Nothing is executed or sent. */
function createMockBridge() {
  const signal = () => {
    const listeners = [];
    return { connect: fn => listeners.push(fn), emit: (...args) => listeners.forEach(fn => fn(...args)) };
  };
  /* wraps a plain function into a slot */
  const slot = fn => (...args) => {
    const done = typeof args.at(-1) === "function" ? args.pop() : null;
    const result = fn(...args);
    if (done) setTimeout(done, 0, result);
  };
  let data = { version: 1, settings: { lang: "en", theme: "dark", shell: "PowerShell", size: "13", onClose: "quit", controls: "mac", radius: "12", cpu: "on", mem: "on", gpu: "on", awake: "on", agentMode: "manual", agentModel: "default", agentEffort: "default", agentSound: "chime", agentVolume: "60", agentNotify: "on", agentMarkdown: "off" }, projects: [] };
  const output = signal(), exited = signal(), response = signal(), portReady = signal();
  return {
    terminal: {
      output, exited,
      start: slot((sid, shell, cwd, command) => {
        setTimeout(() => {
          output.emit(sid, `(mock ${shell}) ${command}\r\n`);
          if (command) exited.emit(sid, 0);
        }, 50);
        return "";
      }),
      write: slot((sid, text) => { setTimeout(output.emit, 0, sid, text); }),
      resize: slot(() => {}),
      kill: slot(sid => { setTimeout(exited.emit, 0, sid, 1); }),
      shells: slot(() => JSON.stringify(["PowerShell", "CMD", "Git Bash"])),
      portHolder: slot(() => ""),
      stats: slot(() => "{}"),
    },
    store: {
      load: slot(() => JSON.stringify({ data, recovered: false, lost: false })),
      save: slot(text => { data = JSON.parse(text); return ""; }),
      exportData: slot(() => "cancelled"),
      importData: slot(() => "cancelled"),
      pickFolder: slot(() => ""),
    },
    http: {
      response, portReady,
      send: slot(rid => {
        setTimeout(response.emit, 50, rid, JSON.stringify({ status: 200, ms: 12, size: 2, headers: "content-type: application/json", body: "{}" }));
      }),
      waitPort: slot(rid => { setTimeout(portReady.emit, 50, rid, true); }),
      cancel: slot(() => {}),
      toCurl: slot(text => { const r = JSON.parse(text); return `curl -X ${r.method} '${r.url.replaceAll("{{base}}", r.base)}'`; }),
      fromCurl: slot(() => ""),
    },
    project: {
      detect: slot(() => "[]"),
      readRepo: slot(() => ""),
      openFolder: slot(() => ""),
      writeRepo: slot(() => ""),
    },
    agent: {
      load: slot(() => "[]"),
      save: slot(() => ""),
      start: slot(() => "agent_missing"), /* a browser cannot run anything */
      send: slot(() => "agent_gone"),
      configure: slot(() => ""),
      files: slot(() => "[]"),
      answer: slot(() => ""),
      interrupt: slot(() => ""),
      close: slot(() => {}),
      event: signal(),
    },
    system: {
      stats: slot(() => JSON.stringify({ cpu: 12, mem: 48, gpu: null })),
      keepAwake: slot(on => on),
    },
    windowApi: Object.fromEntries(
      ["minimize", "close", "toggleMaximize", "startDrag", "startResize", "applySettings", "quit", "flushed", "notify"].map(name => [name, slot(() => {})])),
  };
}
