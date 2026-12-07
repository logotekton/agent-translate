const vscode = require('vscode');
const { spawn } = require('child_process');
const path = require('path');
const os = require('os');
const fs = require('fs');

let activePanel = null;

function resolveCliPath(context) {
  const candidates = [
    path.resolve(context.extensionPath, '..', 'bin', 'agent-translate'),
    path.join(os.homedir(), '.local', 'bin', 'agent-translate'),
  ];
  for (const c of candidates) {
    if (fs.existsSync(c)) return c;
  }
  return 'agent-translate';
}

function runCli(cliPath, args, stdinText = null) {
  return new Promise((resolve, reject) => {
    const proc = spawn(cliPath, args, {
      env: { ...process.env, LANG: process.env.LANG || 'ko_KR.UTF-8' },
    });
    let stdout = '';
    let stderr = '';
    proc.stdout.on('data', (d) => { stdout += d.toString(); });
    proc.stderr.on('data', (d) => { stderr += d.toString(); });
    proc.on('error', reject);
    proc.on('close', () => {
      try {
        resolve(JSON.parse(stdout.trim()));
      } catch (_) {
        reject(new Error(stderr.trim() || stdout.trim() || '통역 실행 실패'));
      }
    });
    if (stdinText !== null) proc.stdin.write(stdinText);
    proc.stdin.end();
  });
}

function escapeHtml(s) {
  return String(s || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

function renderMarkdown(md) {
  const blocks = [];
  let text = String(md || '').replace(/```([a-zA-Z0-9_-]*)\n?([\s\S]*?)```/g, (_, _l, code) => {
    const i = blocks.length;
    blocks.push(`<pre><code>${escapeHtml(code.replace(/\n$/, ''))}</code></pre>`);
    return `@@BLK_${i}@@`;
  });
  const spans = [];
  text = text.replace(/`([^`\n]+)`/g, (_, c) => {
    const i = spans.length;
    spans.push(`<code>${escapeHtml(c)}</code>`);
    return `@@SPN_${i}@@`;
  });
  return text
    .split('\n\n')
    .map((para) => {
      const t = para.trim();
      if (/^@@BLK_\d+@@$/.test(t)) return t;
      let escaped = escapeHtml(t).replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
      escaped = escaped.replace(/@@SPN_(\d+)@@/g, (_, i) => spans[Number(i)] || '');
      return `<p>${escaped.replace(/\n/g, '<br/>')}</p>`;
    })
    .join('\n')
    .replace(/@@BLK_(\d+)@@/g, (_, i) => blocks[Number(i)] || '');
}

function ensureWebview() {
  if (activePanel) {
    activePanel.reveal(vscode.ViewColumn.Beside, true);
    return activePanel;
  }
  activePanel = vscode.window.createWebviewPanel(
    'agentTranslateView',
    '🌐 실시간 에이전트 통역',
    { viewColumn: vscode.ViewColumn.Beside, preserveFocus: true },
    { enableScripts: true }
  );
  activePanel.onDidDispose(() => { activePanel = null; });
  return activePanel;
}

function renderLoadingHtml(panel) {
  panel.webview.html = `<!DOCTYPE html><html><body style="font-family:var(--vscode-font-family);padding:16px;color:var(--vscode-foreground);">
    <h3>🔍 프로젝트 코드 및 세션 맥락 대조 통역 중...</h3>
    <p style="opacity:0.7">메인 코딩 에이전트 토큰 소모: 0</p>
  </body></html>`;
}

function renderCardHtml(panel, card) {
  const tldr = (card.tldr || []).map((b) => `<li>${escapeHtml(b)}</li>`).join('');
  const inspected = (card.inspected_files || []).map((f) => `<code>${escapeHtml(f)}</code>`).join(' ');
  panel.webview.html = `<!DOCTYPE html>
  <html><head><style>
    body { font-family: var(--vscode-font-family); padding: 16px; line-height: 1.6; color: var(--vscode-foreground); }
    .meta { display:flex; gap:8px; flex-wrap:wrap; margin-bottom:10px; font-size:12px; }
    .pill { padding:2px 9px; border-radius:999px; background:var(--vscode-badge-background); color:var(--vscode-badge-foreground); }
    .box { padding:10px 12px; border-radius:8px; background:var(--vscode-editorWidget-background); border:1px solid var(--vscode-panel-border); margin-bottom:12px; }
    pre { padding:10px 12px; border-radius:8px; background:var(--vscode-textCodeBlock-background); overflow-x:auto; }
    code { font-family: var(--vscode-editor-font-family, monospace); font-size: 12px; }
  </style></head>
  <body>
    <div class="meta">
      <span class="pill">${escapeHtml(card.agent)} · ${escapeHtml(card.project)}</span>
      <span class="pill">${escapeHtml(card.engine_used || '')}</span>
    </div>
    <h2 style="margin:4px 0 8px;">📌 ${escapeHtml(card.headline || '')}</h2>
    ${inspected ? `<p style="font-size:12px;opacity:0.8;">📂 참조한 코드: ${inspected}</p>` : ''}
    ${tldr ? `<div class="box"><strong>⚡ 핵심 요약 (TL;DR)</strong><ul style="margin:6px 0 0;padding-left:18px;">${tldr}</ul></div>` : ''}
    <div class="box"><strong>🎯 결정/확인 사항:</strong> ${escapeHtml(card.action_needed || '')}</div>
    <div>${renderMarkdown(card.translated_markdown)}</div>
  </body></html>`;
}

async function interpretAndShow(context, text) {
  if (!text || !text.trim()) return;
  const panel = ensureWebview();
  renderLoadingHtml(panel);
  try {
    const card = await runCli(resolveCliPath(context), ['interpret', '--stdin', '--json'], text);
    if (card.error) throw new Error(card.error);
    renderCardHtml(panel, card);
  } catch (err) {
    vscode.window.showErrorMessage(`Agent Translate 오류: ${err.message}`);
  }
}

function activate(context) {
  context.subscriptions.push(
    vscode.commands.registerCommand('agentTranslate.translateSelection', async () => {
      const editor = vscode.window.activeTextEditor;
      if (!editor) return;
      await interpretAndShow(context, editor.document.getText(editor.selection));
    }),
    vscode.commands.registerCommand('agentTranslate.translateTerminalSelection', async () => {
      const prevClip = await vscode.env.clipboard.readText();
      await vscode.commands.executeCommand('workbench.action.terminal.copySelection');
      const selected = await vscode.env.clipboard.readText();
      await vscode.env.clipboard.writeText(prevClip);
      await interpretAndShow(context, selected);
    }),
    vscode.commands.registerCommand('agentTranslate.translateLatestReply', async () => {
      const panel = ensureWebview();
      renderLoadingHtml(panel);
      try {
        const card = await runCli(resolveCliPath(context), ['latest', '--json']);
        if (card.error) throw new Error(card.error);
        renderCardHtml(panel, card);
      } catch (err) {
        vscode.window.showErrorMessage(`Agent Translate 오류: ${err.message}`);
      }
    }),
    vscode.commands.registerCommand('agentTranslate.configureApiKey', async () => {
      const key = await vscode.window.showInputBox({
        prompt: '선택사항: Google AI Studio 무료 Gemini API 키 (미입력 시 로컬 로그인 에이전트 자동 사용)',
        password: true,
        placeHolder: 'AIza...',
      });
      if (!key) return;
      await runCli(resolveCliPath(context), ['config', '--set-key', key.trim()]);
      vscode.window.showInformationMessage('✅ Gemini API 키가 저장되었습니다.');
    })
  );
}

function deactivate() {}

module.exports = { activate, deactivate };
