"""Built-in Web UI IDE for the Programming Language Translator System."""

from __future__ import annotations

import json
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .codegen import SUPPORTED_TARGETS
from .pipeline import translate_source

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"


def _load_examples() -> dict[str, str]:
    samples: dict[str, str] = {}
    if EXAMPLES_DIR.exists():
        for path in sorted(EXAMPLES_DIR.glob("*.tl")):
            samples[path.stem] = path.read_text(encoding="utf-8")
    if not samples:
        samples["hello"] = (
            'let name: string = "World";\n'
            'print("Hello,", name);\n'
        )
    return samples


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>TransLang — Programming Language Translator System</title>
  <style>
    :root {
      --bg: #0f172a;
      --panel: #1e293b;
      --panel-2: #0b1220;
      --border: #334155;
      --text: #e2e8f0;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --accent-2: #22c55e;
      --danger: #f87171;
      --mono: "Cascadia Code", "Fira Code", Consolas, monospace;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", system-ui, -apple-system, sans-serif;
      background: var(--bg);
      color: var(--text);
      height: 100vh;
      display: flex;
      flex-direction: column;
    }
    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 12px 20px;
      background: var(--panel);
      border-bottom: 1px solid var(--border);
      flex-wrap: wrap;
    }
    .brand { display: flex; align-items: center; gap: 10px; }
    .brand h1 { margin: 0; font-size: 18px; font-weight: 700; letter-spacing: 0.2px; }
    .badge {
      font-size: 11px;
      padding: 2px 8px;
      border-radius: 999px;
      background: rgba(56, 189, 248, 0.15);
      color: var(--accent);
      border: 1px solid rgba(56, 189, 248, 0.35);
    }
    .controls { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
    select, button, label.toggle {
      background: var(--panel-2);
      color: var(--text);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 7px 12px;
      font-size: 13px;
      cursor: pointer;
    }
    label.toggle { display: inline-flex; align-items: center; gap: 6px; user-select: none; }
    button.primary {
      background: linear-gradient(135deg, #0284c7, #2563eb);
      border-color: #38bdf8;
      font-weight: 600;
    }
    button.primary:hover { filter: brightness(1.1); }
    main {
      flex: 1;
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 12px;
      padding: 12px;
      min-height: 0;
    }
    @media (max-width: 960px) {
      main { grid-template-columns: 1fr; }
    }
    .pane {
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 10px;
      display: flex;
      flex-direction: column;
      min-height: 0;
      overflow: hidden;
    }
    .pane-header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 8px 14px;
      border-bottom: 1px solid var(--border);
      font-size: 13px;
      color: var(--muted);
      background: rgba(15, 23, 42, 0.45);
    }
    textarea#source {
      flex: 1;
      width: 100%;
      resize: none;
      border: none;
      outline: none;
      background: var(--panel-2);
      color: #f8fafc;
      font-family: var(--mono);
      font-size: 14px;
      line-height: 1.55;
      padding: 14px;
      tab-size: 4;
    }
    .tabs {
      display: flex;
      gap: 4px;
      padding: 8px 10px 0;
      border-bottom: 1px solid var(--border);
      background: rgba(15, 23, 42, 0.45);
      overflow-x: auto;
    }
    .tab {
      background: transparent;
      border: 1px solid transparent;
      border-bottom: none;
      border-radius: 8px 8px 0 0;
      padding: 7px 12px;
      color: var(--muted);
      font-size: 13px;
      cursor: pointer;
    }
    .tab.active {
      background: var(--panel-2);
      color: var(--accent);
      border-color: var(--border);
      font-weight: 600;
    }
    .tab-content {
      flex: 1;
      background: var(--panel-2);
      padding: 14px;
      overflow: auto;
      font-family: var(--mono);
      font-size: 13px;
      line-height: 1.55;
      white-space: pre-wrap;
    }
    .status-bar {
      padding: 8px 14px;
      border-top: 1px solid var(--border);
      font-size: 12px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      color: var(--muted);
    }
    .status-ok { color: var(--accent-2); }
    .status-err { color: var(--danger); }
    .error-box {
      background: rgba(248, 113, 113, 0.12);
      border: 1px solid rgba(248, 113, 113, 0.45);
      color: #fecaca;
      padding: 12px;
      border-radius: 8px;
      white-space: pre-wrap;
      font-family: var(--mono);
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-family: var(--mono);
      font-size: 12.5px;
    }
    th, td {
      text-align: left;
      padding: 6px 10px;
      border-bottom: 1px solid var(--border);
    }
    th { color: var(--accent); position: sticky; top: 0; background: var(--panel-2); }
    .ir-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 12px;
    }
    .ir-box {
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px;
      background: rgba(15, 23, 42, 0.6);
    }
    .ir-box h4 { margin: 0 0 8px; color: var(--accent); font-family: "Segoe UI", sans-serif; font-size: 12px; text-transform: uppercase; }
  </style>
</head>
<body>
  <header>
    <div class="brand">
      <h1>TransLang</h1>
      <span class="badge">Programming Language Translator System</span>
    </div>
    <div class="controls">
      <select id="sampleSelect" title="Load sample program"></select>
      <select id="targetSelect" title="Target language">
        <option value="python">Target: Python</option>
        <option value="c">Target: C</option>
        <option value="javascript">Target: JavaScript</option>
        <option value="java">Target: Java</option>
      </select>
      <label class="toggle">
        <input type="checkbox" id="optToggle" checked />
        Optimize IR
      </label>
      <button class="primary" id="runBtn">Translate &amp; Run (Ctrl+Enter)</button>
      <button id="copyBtn">Copy Code</button>
    </div>
  </header>

  <main>
    <section class="pane">
      <div class="pane-header">
        <span>Source Code (<code>.tl</code>)</span>
        <span>Supports: <code>fn</code>, <code>let</code>, <code>if/elif/else</code>, <code>while</code>, <code>for</code>, <code>print</code></span>
      </div>
      <textarea id="source" spellcheck="false"></textarea>
      <div class="status-bar">
        <span id="statusText">Ready</span>
        <span>5-Stage Pipeline: Lexer → Parser → Semantic → TAC IR → Codegen &amp; VM</span>
      </div>
    </section>

    <section class="pane">
      <div class="tabs">
        <button class="tab active" data-tab="code">Translated Code</button>
        <button class="tab" data-tab="output">VM Output</button>
        <button class="tab" data-tab="tokens">Tokens</button>
        <button class="tab" data-tab="ast">AST</button>
        <button class="tab" data-tab="symbols">Symbol Table</button>
        <button class="tab" data-tab="ir">TAC IR</button>
      </div>
      <div id="tabBody" class="tab-content"></div>
    </section>
  </main>

  <script>
    const SAMPLES = __SAMPLES_JSON__;
    const sampleSelect = document.getElementById("sampleSelect");
    const targetSelect = document.getElementById("targetSelect");
    const optToggle = document.getElementById("optToggle");
    const sourceEl = document.getElementById("source");
    const statusText = document.getElementById("statusText");
    const tabBody = document.getElementById("tabBody");
    const runBtn = document.getElementById("runBtn");
    const copyBtn = document.getElementById("copyBtn");

    let activeTab = "code";
    let lastResult = null;

    for (const key of Object.keys(SAMPLES)) {
      const opt = document.createElement("option");
      opt.value = key;
      opt.textContent = "Sample: " + key + ".tl";
      sampleSelect.appendChild(opt);
    }
    const firstKey = Object.keys(SAMPLES)[0];
    if (firstKey) {
      sampleSelect.value = firstKey;
      sourceEl.value = SAMPLES[firstKey];
    }

    sampleSelect.addEventListener("change", () => {
      sourceEl.value = SAMPLES[sampleSelect.value] || "";
      translateAndRun();
    });

    targetSelect.addEventListener("change", translateAndRun);
    optToggle.addEventListener("change", translateAndRun);
    runBtn.addEventListener("click", translateAndRun);

    copyBtn.addEventListener("click", async () => {
      if (!lastResult || !lastResult.generated_code) return;
      await navigator.clipboard.writeText(lastResult.generated_code);
      copyBtn.textContent = "Copied!";
      setTimeout(() => { copyBtn.textContent = "Copy Code"; }, 1200);
    });

    sourceEl.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
        e.preventDefault();
        translateAndRun();
      } else if (e.key === "Tab") {
        e.preventDefault();
        const start = sourceEl.selectionStart;
        const end = sourceEl.selectionEnd;
        sourceEl.value = sourceEl.value.slice(0, start) + "    " + sourceEl.value.slice(end);
        sourceEl.selectionStart = sourceEl.selectionEnd = start + 4;
      }
    });

    document.querySelectorAll(".tab").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".tab").forEach((b) => b.classList.remove("active"));
        btn.classList.add("active");
        activeTab = btn.dataset.tab;
        renderTab();
      });
    });

    async function translateAndRun() {
      statusText.textContent = "Translating...";
      statusText.className = "";
      try {
        const res = await fetch("/api/translate", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            source: sourceEl.value,
            target: targetSelect.value,
            optimize: optToggle.checked,
          }),
        });
        lastResult = await res.json();
        if (lastResult.success) {
          statusText.textContent = "Translated to " + lastResult.target.toUpperCase() + " & executed cleanly";
          statusText.className = "status-ok";
        } else {
          statusText.textContent = lastResult.error.stage + " Error at line " + lastResult.error.line;
          statusText.className = "status-err";
        }
        renderTab();
      } catch (err) {
        statusText.textContent = "Server error: " + err.message;
        statusText.className = "status-err";
      }
    }

    function escapeHtml(str) {
      return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;");
    }

    function renderTab() {
      if (!lastResult) return;
      if (!lastResult.success && (activeTab === "code" || activeTab === "output")) {
        tabBody.innerHTML = '<div class="error-box">' + escapeHtml(lastResult.error.formatted) + "</div>";
        return;
      }

      if (activeTab === "code") {
        tabBody.textContent = lastResult.generated_code || "";
      } else if (activeTab === "output") {
        tabBody.textContent = (lastResult.output && lastResult.output.length)
          ? lastResult.output.join("\n")
          : "(Program produced no print output)";
      } else if (activeTab === "tokens") {
        const rows = (lastResult.tokens || []).map((t, i) =>
          `<tr><td>${i + 1}</td><td>${escapeHtml(t.type)}</td><td>${escapeHtml(t.lexeme)}</td><td>${t.line}:${t.column}</td></tr>`
        ).join("");
        tabBody.innerHTML = `<table><thead><tr><th>#</th><th>Type</th><th>Lexeme</th><th>Line:Col</th></tr></thead><tbody>${rows}</tbody></table>`;
      } else if (activeTab === "ast") {
        tabBody.textContent = lastResult.ast_text || "(No AST generated)";
      } else if (activeTab === "symbols") {
        const rows = (lastResult.symbols || []).map((s) =>
          `<tr><td>${escapeHtml(s.name)}</td><td>${escapeHtml(s.kind)}</td><td>${escapeHtml(s.type)}</td><td>${escapeHtml(s.scope)}</td><td>${s.line}</td></tr>`
        ).join("");
        tabBody.innerHTML = `<table><thead><tr><th>Name</th><th>Kind</th><th>Type</th><th>Scope</th><th>Line</th></tr></thead><tbody>${rows}</tbody></table>`;
      } else if (activeTab === "ir") {
        tabBody.innerHTML = `
          <div class="ir-grid">
            <div class="ir-box"><h4>Raw TAC IR</h4><pre>${escapeHtml(lastResult.raw_ir_text || "")}</pre></div>
            <div class="ir-box"><h4>Optimized TAC IR</h4><pre>${escapeHtml(lastResult.optimized_ir_text || "")}</pre></div>
          </div>`;
      }
    }

    translateAndRun();
  </script>
</body>
</html>
"""


def _make_handler(samples: dict[str, str]):
    rendered_html = HTML_PAGE.replace("__SAMPLES_JSON__", json.dumps(samples)).encode(
        "utf-8"
    )

    class TranslatorHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            return

        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/health":
                payload = b'{"status":"ok"}'
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
                return
            if self.path in ("/", "/index.html"):
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(rendered_html)))
                self.end_headers()
                self.wfile.write(rendered_html)
                return
            self.send_error(HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/api/translate":
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length)
            try:
                payload = json.loads(raw.decode("utf-8"))
            except json.JSONDecodeError:
                self.send_error(HTTPStatus.BAD_REQUEST, "Invalid JSON")
                return

            source = str(payload.get("source", ""))
            target = str(payload.get("target", "python")).lower()
            if target not in SUPPORTED_TARGETS:
                target = "python"
            optimize = bool(payload.get("optimize", True))

            result = translate_source(
                source, target=target, optimize=optimize, execute=True
            )
            body = json.dumps(result.to_dict()).encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return TranslatorHandler


def serve_web_ui(
    host: str = "127.0.0.1", port: int = 8000, open_browser: bool = True
) -> None:
    samples = _load_examples()
    server = ThreadingHTTPServer((host, port), _make_handler(samples))
    actual_port = server.server_address[1]
    display_host = "127.0.0.1" if host == "0.0.0.0" else host
    url = f"http://{display_host}:{actual_port}"
    print(f"TransLang Web UI running at http://{host}:{actual_port}", flush=True)
    print("Press Ctrl+C to stop the server.", flush=True)
    if open_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down TransLang Web UI...")
    finally:
        server.server_close()
