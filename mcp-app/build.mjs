import * as esbuild from 'esbuild';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const distDir = path.join(__dirname, 'dist');
fs.mkdirSync(distDir, { recursive: true });

const result = await esbuild.build({
  entryPoints: [path.join(__dirname, 'src', 'app.js')],
  bundle: true,
  minify: true,
  format: 'iife',
  write: false,
  target: ['es2020'],
});

const bundledJs = result.outputFiles[0].text;

const html = `<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>실시간 에이전트 통역 (Live Interpreter)</title>
<style>
  :root {
    --bg: var(--color-background-primary, #111318);
    --bg2: var(--color-background-secondary, #191c24);
    --bg3: var(--color-background-tertiary, #232834);
    --fg: var(--color-text-primary, #f3f4f6);
    --muted: var(--color-text-secondary, #9ca3af);
    --border: var(--color-border-primary, rgba(255,255,255,0.11));
    --accent: #3b82f6;
    --accent-bg: rgba(59,130,246,0.15);
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    padding: 13px;
    background: var(--bg);
    color: var(--fg);
    font-family: var(--font-sans, -apple-system, BlinkMacSystemFont, "Pretendard", sans-serif);
    font-size: 13px;
    line-height: 1.56;
  }
  .topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 6px;
    margin-bottom: 9px;
    flex-wrap: wrap;
  }
  .watch-pill {
    font-size: 11.5px;
    font-weight: 700;
    padding: 3px 9px;
    border-radius: 999px;
    background: var(--bg2);
    border: 1px solid var(--border);
  }
  .watch-pill.active {
    color: #10b981;
    border-color: rgba(16,185,129,0.35);
    background: rgba(16,185,129,0.10);
  }
  button {
    cursor: pointer;
    border-radius: 7px;
    border: 1px solid var(--border);
    background: var(--bg2);
    color: var(--fg);
    font-size: 11.5px;
    font-weight: 600;
    padding: 5px 10px;
  }
  button:hover:not(:disabled) { opacity: 0.88; }
  button:disabled { opacity: 0.5; cursor: default; }
  button.primary {
    background: var(--accent);
    border-color: var(--accent);
    color: #fff;
  }
  .xs-btn { padding: 3px 8px; font-size: 11px; }
  .live-banner {
    display: none;
    padding: 9px 11px;
    border-radius: 9px;
    background: var(--accent-bg);
    border: 1px solid rgba(59,130,246,0.4);
    margin-bottom: 10px;
  }
  .drawer {
    display: none;
    padding: 10px;
    border-radius: 9px;
    background: var(--bg2);
    border: 1px solid var(--border);
    margin-bottom: 10px;
  }
  .drawer.open { display: block; }
  .cfg-row { display:flex; align-items:center; gap:8px; margin-bottom:7px; font-size:12px; }
  .cfg-row label { width: 100px; color: var(--muted); flex-shrink:0; }
  input[type="text"], input[type="password"], select, textarea {
    background: var(--bg3);
    color: var(--fg);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 6px 8px;
    font-size: 12px;
    font-family: inherit;
    flex: 1;
  }
  .feed-strip {
    display: flex;
    gap: 6px;
    overflow-x: auto;
    padding-bottom: 6px;
    margin-bottom: 8px;
  }
  .feed-chip {
    display: flex;
    align-items: center;
    gap: 5px;
    white-space: nowrap;
    max-width: 220px;
    overflow: hidden;
    padding: 4px 9px;
    border-radius: 999px;
    font-size: 11px;
  }
  .feed-chip.selected {
    border-color: var(--accent);
    background: var(--accent-bg);
  }
  .chip-agent { font-weight: 700; color: var(--accent); }
  .chip-title { overflow: hidden; text-overflow: ellipsis; }
  .main-card {
    background: var(--bg2);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 13px;
  }
  .card-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 6px;
    margin-bottom: 8px;
    flex-wrap: wrap;
  }
  .pill {
    font-size: 11px;
    padding: 2px 8px;
    border-radius: 999px;
    background: var(--bg3);
    border: 1px solid var(--border);
  }
  .pill.accent { background: var(--accent-bg); color: var(--accent); border-color: transparent; font-weight: 700; }
  .headline {
    margin: 2px 0 8px;
    font-size: 15.5px;
    line-height: 1.35;
  }
  .inspected-row {
    display: flex;
    align-items: center;
    gap: 5px;
    flex-wrap: wrap;
    margin-bottom: 10px;
    font-size: 11px;
  }
  .code-pill {
    font-family: "SF Mono", Menlo, monospace;
    font-size: 10.5px;
    padding: 1.5px 6px;
    border-radius: 5px;
    background: var(--bg3);
    border: 1px solid var(--border);
  }
  .sec-head {
    font-size: 11.5px;
    font-weight: 700;
    color: var(--muted);
    margin-bottom: 6px;
  }
  .tldr-box {
    background: var(--bg3);
    border-radius: 9px;
    padding: 9px 11px;
    margin-bottom: 10px;
  }
  .tldr-list {
    margin: 0;
    padding-left: 18px;
    font-size: 12.8px;
  }
  .tldr-list li { margin-bottom: 3px; }
  .decision-box {
    border-radius: 9px;
    padding: 9px 11px;
    margin-bottom: 11px;
    border: 1px solid var(--border);
    background: var(--bg3);
  }
  .decision-choice { border-color: rgba(251,191,36,0.45); background: rgba(251,191,36,0.08); }
  .decision-confirm { border-color: rgba(249,115,22,0.45); background: rgba(249,115,22,0.08); }
  .decision-warning { border-color: rgba(239,68,68,0.50); background: rgba(239,68,68,0.09); }
  .dec-badge { font-size: 11px; font-weight: 700; }
  .reply-chips { margin-top: 8px; display: flex; flex-direction: column; gap: 5px; }
  .reply-chip {
    display: flex;
    align-items: center;
    gap: 6px;
    padding: 5px 8px;
    border-radius: 7px;
    background: var(--bg2);
    border: 1px solid var(--border);
    font-size: 11.5px;
    flex-wrap: wrap;
  }
  .reply-label { font-weight: 700; color: var(--accent); }
  .reply-text { flex: 1; min-width: 120px; }
  .trans-box {
    padding: 10px 0 6px;
    border-top: 1px solid var(--border);
  }
  .md-body code, .tldr-list code, .decision-box code, .note-item code {
    font-family: "SF Mono", Menlo, Consolas, monospace;
    font-size: 11.5px;
    padding: 1px 5px;
    border-radius: 4px;
    background: var(--bg3);
    border: 1px solid var(--border);
  }
  .md-body pre {
    background: var(--bg3);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 9px 11px;
    overflow-x: auto;
  }
  .md-body pre code { background: transparent; border: none; padding: 0; }
  .notes-box {
    margin-top: 8px;
    padding-top: 9px;
    border-top: 1px dashed var(--border);
    font-size: 12px;
  }
  .note-item { margin-bottom: 5px; }
  .sidekick-box {
    margin-top: 12px;
    padding-top: 11px;
    border-top: 1px solid var(--border);
  }
  .preset-row { display: flex; gap: 5px; flex-wrap: wrap; margin-bottom: 8px; }
  .qa-item {
    background: var(--bg3);
    border-radius: 8px;
    padding: 8px 10px;
    margin-bottom: 7px;
  }
  .qa-q { font-weight: 700; font-size: 12px; color: var(--accent); margin-bottom: 4px; }
  .ask-row { display: flex; gap: 6px; margin-top: 6px; }
  .pulsing-note { font-size: 12px; color: var(--accent); margin: 6px 0; font-weight: 600; }
  .empty-box { text-align: center; padding: 24px 12px; }
  .muted { color: var(--muted); }
</style>
</head>
<body>
  <div class="topbar">
    <span class="watch-pill active" id="watchBadge">🟢 실시간 자동 통역 중</span>
    <div style="display:flex;gap:5px;">
      <button class="primary xs-btn" id="btnForceLatest">⚡ 방금 답변 통역</button>
      <button class="xs-btn" id="btnPasteToggle">📝 직접 입력</button>
      <button class="xs-btn" id="btnSettingsToggle">⚙️</button>
    </div>
  </div>

  <div class="live-banner" id="liveActivityBanner"></div>

  <div class="drawer" id="manualBox">
    <div style="display:flex;gap:6px;">
      <textarea id="txtManual" rows="3" placeholder="특정 영어 문단만 따로 맥락 통역하고 싶을 때 붙여넣으세요"></textarea>
      <button class="primary" id="btnRunManual">맥락 통역</button>
    </div>
  </div>

  <div class="drawer" id="settingsBox">
    <div class="cfg-row">
      <label>실시간 자동 감시</label>
      <label style="width:auto;color:var(--fg);display:flex;align-items:center;gap:6px;">
        <input type="checkbox" id="cfgAutoWatch" checked /> 영어 답변 출력 시 자동 통역
      </label>
    </div>
    <div class="cfg-row">
      <label>통역 에이전트</label>
      <select id="cfgRuntime">
        <option value="auto">자동 (기존 로그인된 에이전트 / Gemini 자동 선택)</option>
        <option value="codex">Codex Read-Only Agent (별도 API 키 불필요)</option>
        <option value="agy">Antigravity Hydrogen Low (별도 API 키 불필요)</option>
        <option value="claude">Claude Haiku Read-Only (별도 API 키 불필요)</option>
        <option value="gemini">Gemini 2.5 Flash-Lite API (초고속)</option>
      </select>
    </div>
    <div class="cfg-row">
      <label>Gemini 키(선택)</label>
      <input type="password" id="cfgApiKey" placeholder="선택사항: AIza..." />
    </div>
    <div style="text-align:right;">
      <button class="primary xs-btn" id="btnSaveSettings">설정 저장</button>
    </div>
  </div>

  <div class="feed-strip" id="feedList"></div>
  <div class="main-card" id="mainCard"></div>

  <script>${bundledJs}</script>
</body>
</html>`;

fs.writeFileSync(path.join(distDir, 'app.html'), html, 'utf8');
console.log('Built v2 Live Interpreter MCP App UI:', Math.round(html.length / 1024), 'KB');
