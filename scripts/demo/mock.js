/* Stands in for the Python bridges in the demo of the landing page: nothing is run, sent or saved. */
function createMockBridge() {
  const signal = () => {
    const listeners = [];
    return { connect: fn => listeners.push(fn), emit: (...args) => listeners.forEach(fn => fn(...args)) };
  };
  const slot = fn => (...args) => {
    const done = typeof args.at(-1) === "function" ? args.pop() : null;
    const result = fn(...args);
    if (done) setTimeout(done, 0, result);
  };

  /* --- dados de exemplo --- */
  let seq = 0;
  const command = (name, cmd, extra = {}) => ({ id: "c" + ++seq, name, cmd, shell: "PowerShell", fav: false, boot: false, port: null, sub: "", folder: null, ...extra });
  const request = (name, method, url, extra = {}) => ({ id: "r" + ++seq, name, method, url, headers: "", body: "", folder: null, ...extra });
  const project = (id, name, extra) => ({ id, name, path: "C:\\repos\\" + name, base: "http://127.0.0.1:8000", open: true, folders: [], commands: [], requests: [], ...extra });
  const sample = () => ({
    version: 1,
    settings: { lang: "en", theme: "dark", shell: "PowerShell", size: "13", onClose: "quit", controls: "mac", radius: "12", cpu: "on", mem: "on", gpu: "on", awake: "on", agentMode: "manual", agentModel: "default", agentEffort: "default",
      agentSound: "none", agentVolume: "60", agentNotify: "off", agentMarkdown: "on" },
    ui: { view: "processes", grouped: false },
    projects: [
      project("p1", "online-store", { dash: true, commands: [
        command("Start the API", "uv run uvicorn app.main:app --reload", { fav: true, port: 8000, boot: true }),
        command("Run the worker", "uv run python -m app.worker", { boot: true }),
        command("Start the web app", "npm run dev", { port: 5173, boot: true }),
        command("Run the tests", "uv run pytest -q", { fav: true }),
        command("Migrate the database", "uv run alembic upgrade head"),
        command("Project shell", "", { terminal: true }),
      ], requests: [
        request("List users", "GET", "{{base}}/users"),
        request("Create user", "POST", "{{base}}/users", { headers: "Content-Type: application/json", body: '{\n  "name": "Grace"\n}' }),
        request("My profile", "GET", "{{base}}/me"),
      ] }),
      project("p2", "company-blog", { commands: [
        command("Serve the site", "uv run python -m http.server 8080", { fav: true, port: 8080, boot: true }),
        command("Build the pages", "uv run python build.py"),
      ], requests: [request("Latest post", "GET", "{{base}}/posts/latest")] }),
      project("p3", "mobile-app", { open: false, commands: [command("Start the app", "npx expo start", { shell: "CMD" })] }),
    ],
  });
  let data = sample();

  /* --- agents: a scripted conversation, no model is called --- */
  const agentSignal = signal();
  const tell = (aid, event, ms = 0) => setTimeout(() => agentSignal.emit(aid, JSON.stringify(event)), ms);
  const meters = (aid, ms) => {
    tell(aid, { type: "usage", five: { percent: 38, resets: null }, week: { percent: 12, resets: null } }, ms);
    tell(aid, { type: "context", percent: 14 }, ms);
  };
  const chat = (id, project, title, status, lines = [], changes = []) => ({ id, project, title, status, lines, changes, session: "", mode: "manual", model: "default", effort: "", fav: false, context: null, draft: "" });
  const fix = { type: "change", file: "app/auth.py", lines: [[" ", "def current_user(token):"], [" ", "    data = decode(token)"], ["+", "    if data['exp'] < time.time():"], ["+", "        raise HTTPException(401, 'Token expired')"], [" ", "    return load_user(data['sub'])"]] };
  const sampleAgents = [
    chat("g1", "p1", "Fix the expired token test", "review", [["info", "> Fix the expired token test", []], ["dim", "● Read  app/auth.py"],
      ["md", "## Fixed\nThe token **expiry** was never checked.\n\n- `app/auth.py` now rejects expired tokens\n- the 28 tests pass"]], [fix]),
    chat("g2", "p1", "Paginate the user list", "stopped", [["info", "> Paginate the user list", []], ["dim", "● Read  app/users.py"]]),
    chat("g3", "p2", "Add an RSS feed", "idle"),
  ];
  let asked = false;
  const pending = new Set();
  function reply(aid, text) {
    if (text === "/compact") {
      tell(aid, { type: "compacted" }, 500);
      return tell(aid, { type: "done", ok: true }, 600);
    }
    tell(aid, { type: "text", text: "I will look at the project first." }, 600);
    tell(aid, { type: "tool", name: "Read", detail: "app/auth.py" }, 1100);
    pending.add(aid);
    tell(aid, { type: "ask", request: "r-" + aid, name: "Bash", detail: "uv run pytest -q" }, 1700);
  }
  const agent = {
    event: agentSignal,
    load: slot(() => {
      if (!asked) { asked = true; tell("g2", { type: "ask", request: "r-g2", name: "Bash", detail: "uv run alembic upgrade head" }, 900); pending.add("g2"); }
      return JSON.stringify(sampleAgents);
    }),
    save: slot(() => ""),
    start: slot(aid => { meters(aid, 300); return ""; }),
    send: slot((aid, text) => { reply(aid, text); return ""; }),
    answer: slot((aid, request, allow) => {
      tell(aid, { type: "text", text: allow ? "**Done.** 28 tests passed (simulated)." : "Understood, I did not run it." }, 700);
      tell(aid, { type: "done", ok: true }, 800);
      meters(aid, 900);
      return "";
    }),
    interrupt: slot(aid => { tell(aid, { type: "done", ok: false }, 200); return ""; }),
    close: slot(() => {}),
    configure: slot(() => ""),
    files: slot((folder, query) => JSON.stringify(["app/auth.py", "app/main.py", "app/users.py", "tests/test_auth.py", "pyproject.toml", "README.md"]
      .filter(path => path.toLowerCase().includes(query.toLowerCase())))),
  };

  /* --- terminais --- */
  const output = signal(), exited = signal(), response = signal(), portReady = signal();
  const dim = text => `\x1b[90m${text}\x1b[0m`, ok = text => `\x1b[32m${text}\x1b[0m`, bad = text => `\x1b[31m${text}\x1b[0m`, info = text => `\x1b[36m${text}\x1b[0m`;
  const server = port => [dim("loading dependencies…"), info("INFO:     Will watch for changes"), ok(`INFO:     Uvicorn running on http://127.0.0.1:${port}`), "INFO:     Application startup complete."];
  /* comando -> linhas; keep: continua rodando; code: código de saída */
  const SCRIPTS = {
    "uv run uvicorn app.main:app --reload": { lines: server(8000), keep: true, port: 8000 },
    "uv run python -m app.worker": { lines: [ok("worker ready, waiting for jobs")], keep: true },
    "npm run dev": { lines: [ok("VITE ready, local: http://localhost:5173/")], keep: true, port: 5173 },
    "uv run pytest -q": { lines: ["........................F...", "def test_token_expired(client):", ">       assert response.status_code == 401", bad("E       assert 200 == 401"), dim("DATABASE_URL=postgresql://app:hunter2@localhost:5432/store"), bad("FAILED tests/test_auth.py::test_token_expired - assert 200 == 401"), bad("1 failed, 27 passed in 4.81s")], code: 1 },
    "uv run alembic upgrade head": { lines: [info("Running upgrade 3f1a -> 9bc2, add index"), ok("Database up to date.")] },
    "uv run python -m http.server 8080": { lines: [ok("Serving HTTP on 0.0.0.0 port 8080 (http://localhost:8080/) …")], keep: true, port: 8080 },
    "uv run python build.py": { lines: ["Reading 42 posts…", ok("58 pages built in 2.4s")] },
    "npx expo start": { lines: [ok("Metro waiting on port 8081")], keep: true, port: 8081 },
  };
  const runs = new Map(); /* sid -> {timers, port, shell, cwd, line, interactive} */
  const promptText = run => run.shell === "Git Bash" ? `${run.cwd} $ ` : run.shell === "CMD" ? `${run.cwd}>` : `PS ${run.cwd}> `;
  const end = (sid, code) => {
    const run = runs.get(sid);
    if (!run) return;
    run.timers.forEach(clearTimeout);
    runs.delete(sid);
    exited.emit(sid, code);
  };
  function start(sid, shell, cwd, text) {
    const run = { shell, cwd, timers: [], port: null, line: "", interactive: !text };
    runs.set(sid, run);
    const later = (fn, ms) => run.timers.push(setTimeout(fn, ms));
    if (!text) {
      later(() => output.emit(sid, dim(`${shell} (simulado). Experimente: dir, python --version, help, cls`) + "\r\n" + promptText(run)), 60);
      return "";
    }
    const script = SCRIPTS[text] || { lines: [ok("command ran (simulated output)")] };
    run.port = script.port || null;
    script.lines.forEach((line, i) => later(() => output.emit(sid, line + "\r\n"), 250 + i * 350));
    if (!script.keep) later(() => end(sid, script.code || 0), 350 + script.lines.length * 350);
    return "";
  }
  const ANSWERS = { dir: "app/   tests/   pyproject.toml   README.md", "python --version": "Python 3.15.2", help: "This terminal is simulated: it is here to try the screen." };
  function write(sid, text) {
    const run = runs.get(sid);
    if (!run) return;
    if (!run.interactive) {
      if (text === "\x03") end(sid, 1);
      return;
    }
    for (const key of text) {
      if (key === "\r") {
        const typed = run.line.trim();
        run.line = "";
        if (typed === "cls" || typed === "clear") output.emit(sid, "\x1b[2J\x1b[3J\x1b[H" + promptText(run));
        else output.emit(sid, "\r\n" + (typed ? (ANSWERS[typed] || bad(`${typed}: command not simulated`)) + "\r\n" : "") + promptText(run));
      } else if (key === "\x7f") {
        if (run.line) { run.line = run.line.slice(0, -1); output.emit(sid, "\b \b"); }
      } else if (key === "\x03") { run.line = ""; output.emit(sid, "^C\r\n" + promptText(run)); }
      else if (key >= " ") { run.line += key; output.emit(sid, key); }
    }
  }
  const listening = port => [...runs].find(([, run]) => run.port === port);
  const external = { 8080: { pid: 18244, name: "node.exe", sid: null } };

  /* --- requisições --- */
  const REPLIES = { "GET /users": [200, [{ id: 1, name: "Ada" }, { id: 2, name: "Alan" }]], "POST /users": [201, { id: 3, name: "Grace" }], "GET /me": [200, { id: 1, name: "Ada" }], "GET /posts/latest": [200, { id: 42, title: "Hello, world" }] };
  const waiting = new Map();
  const later = (rid, fn, ms) => waiting.set(rid, setTimeout(fn, ms));
  function send(rid, text) {
    const req = JSON.parse(text), url = req.url.replaceAll("{{base}}", req.base);
    const local = url.match(/\/\/(?:localhost|127\.0\.0\.1):(\d+)/), port = local ? Number(local[1]) : null;
    later(rid, () => {
      if (port && !listening(port)) return response.emit(rid, JSON.stringify({ error: "connection refused", port }));
      const path = url.replace(/^\w+:\/\/[^/]+/, "").split("?")[0] || "/";
      const denied = path === "/me" && !/^authorization:/im.test(req.headers);
      const [status, reply] = denied ? [401, { detail: "Missing Authorization header" }] : REPLIES[`${req.method} ${path}`] || [200, { message: "simulated response" }];
      const body = JSON.stringify(reply, null, 2);
      response.emit(rid, JSON.stringify({ status, ms: 18 + body.length % 40, size: body.length, headers: `content-type: application/json\ncontent-length: ${body.length}\nserver: uvicorn`, body }));
    }, 450);
  }
  const quote = text => `'${text.replaceAll("'", "'\\''")}'`;
  const toCurl = text => {
    const r = JSON.parse(text);
    return [`curl -X ${r.method} ${quote(r.url.replaceAll("{{base}}", r.base))}`, ...r.headers.split("\n").filter(h => h.trim()).map(h => `-H ${quote(h.trim())}`), ...(r.body ? [`-d ${quote(r.body)}`] : [])].join(" \\\n  ");
  };
  function fromCurl(text) {
    const words = [...text.replace(/[\\^`]\r?\n/g, " ").matchAll(/'([^']*)'|"((?:\\.|[^"\\])*)"|(\S+)/g)].map(m => m[1] ?? m[2]?.replace(/\\(["\\])/g, "$1") ?? m[3]);
    const out = { method: "", url: "", headers: [], body: "" };
    for (let i = 1; i < words.length; i++) {
      const w = words[i];
      if (w === "-X" || w === "--request") out.method = words[++i];
      else if (w === "-H" || w === "--header") out.headers.push(words[++i]);
      else if (["-d", "--data", "--data-raw", "--data-binary"].includes(w)) out.body = words[++i];
      else if (w === "--url") out.url = words[++i];
      else if (/^(https?:\/\/|localhost|\{\{)/.test(w)) out.url = w;
    }
    return JSON.stringify({ method: (out.method || (out.body ? "POST" : "GET")).toUpperCase(), url: out.url, headers: out.headers.join("\n"), body: out.body });
  }

  /* números que oscilam, para as medidas parecerem vivas */
  const wave = (base, spread) => Math.round(base + Math.sin(Date.now() / 3000 + base) * spread);
  return {
    agent,
    terminal: {
      output, exited,
      start: slot(start),
      write: slot(write),
      resize: slot(() => {}),
      kill: slot(sid => { setTimeout(end, 0, sid, 1); }),
      shells: slot(() => JSON.stringify(["PowerShell", "CMD", "Git Bash"])),
      portHolder: slot(port => {
        const mine = listening(port);
        const holder = mine ? { pid: 4200, name: "python.exe", sid: mine[0] } : external[port];
        return holder ? JSON.stringify(holder) : "";
      }),
      stats: slot(() => JSON.stringify(Object.fromEntries([...runs.keys()].map((sid, i) => [sid, { cpu: wave(3 + i, 2), mem: wave(42 + i * 17, 6) * 1048576 }])))),
    },
    store: {
      load: slot(() => JSON.stringify({ data, recovered: false, lost: false })),
      save: slot(text => { data = JSON.parse(text); return ""; }),
      exportData: slot(() => "cancelled"),
      importData: slot(() => "cancelled"),
      pickFolder: slot(() => "C:\\repos\\new-project"),
    },
    http: {
      response, portReady,
      send: slot(send),
      waitPort: slot((rid, port) => {
        let tries = 0;
        const check = () => listening(port) ? portReady.emit(rid, true) : ++tries > 20 ? portReady.emit(rid, false) : later(rid, check, 300);
        later(rid, check, 600);
      }),
      cancel: slot(rid => clearTimeout(waiting.get(rid))),
      toCurl: slot(toCurl),
      fromCurl: slot(fromCurl),
    },
    project: {
      detect: slot(() => JSON.stringify([{ name: "Install dependencies", cmd: "uv sync", file: "pyproject.toml" }, { name: "Lint", cmd: "uv run ruff check .", file: "pyproject.toml" }, { name: "Web: build", cmd: "npm run build", file: "package.json" }])),
      readRepo: slot(() => JSON.stringify({ commands: [{ name: "Seed the database", cmd: "uv run python seed.py", shell: "PowerShell" }], requests: [] })),
      writeRepo: slot(() => ""),
      openFolder: slot(() => ""),
    },
    system: {
      stats: slot(() => JSON.stringify({ cpu: wave(14, 9), mem: wave(48, 3), gpu: wave(8, 5) })),
      keepAwake: slot(on => on),
    },
    windowApi: {
      ...Object.fromEntries(["minimize", "close", "startDrag", "startResize", "applySettings", "quit", "flushed", "notify"].map(name => [name, slot(() => {})])),
      toggleMaximize: slot(() => { document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen?.(); }),
    },
  };
}
