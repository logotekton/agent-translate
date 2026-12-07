import {
  App,
  applyDocumentTheme,
  applyHostStyleVariables,
} from '@modelcontextprotocol/ext-apps';

const app = new App({ name: 'Live Agentic Interpreter', version: '0.2.0' }, {});

let cards = [];
let activeCardId = '';
let showOriginal = false;
let canSendToHost = false;
let sidekickBusy = false;

function escapeHtml(s) {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

function renderMarkdown(md) {
  if (!md) return '';
  const codeBlocks = [];
  let text = String(md).replace(/```([a-zA-Z0-9_-]*)\n?([\s\S]*?)```/g, (_, _lang, code) => {
    const idx = codeBlocks.length;
    codeBlocks.push(`<pre><code>${escapeHtml(code.replace(/\n$/, ''))}</code></pre>`);
    return `@@CODEBLOCK_${idx}@@`;
  });

  const inlineSpans = [];
  text = text.replace(/`([^`\n]+)`/g, (_, code) => {
    const idx = inlineSpans.length;
    inlineSpans.push(`<code>${escapeHtml(code)}</code>`);
    return `@@INLINECODE_${idx}@@`;
  });

  const lines = text.split('\n');
  const html = [];
  let inUl = false;
  let inOl = false;

  const closeLists = () => {
    if (inUl) { html.push('</ul>'); inUl = false; }
    if (inOl) { html.push('</ol>'); inOl = false; }
  };

  const inlineFmt = (s) => {
    let out = escapeHtml(s);
    out = out.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
    out = out.replace(/@@INLINECODE_(\d+)@@/g, (_, i) => inlineSpans[Number(i)] || '');
    return out;
  };

  for (const rawLine of lines) {
    const line = rawLine.trimEnd();
    const blockMatch = line.trim().match(/^@@CODEBLOCK_(\d+)@@$/);
    if (blockMatch) {
      closeLists();
      html.push(codeBlocks[Number(blockMatch[1])] || '');
      continue;
    }
    if (!line.trim()) {
      closeLists();
      continue;
    }
    if (line.startsWith('### ')) { closeLists(); html.push(`<h3>${inlineFmt(line.slice(4))}</h3>`); continue; }
    if (line.startsWith('## ')) { closeLists(); html.push(`<h2>${inlineFmt(line.slice(3))}</h2>`); continue; }
    if (line.startsWith('# ')) { closeLists(); html.push(`<h1>${inlineFmt(line.slice(2))}</h1>`); continue; }

    const ulMatch = line.match(/^\s*[-*•]\s+(.*)$/);
    if (ulMatch) {
      if (inOl) { html.push('</ol>'); inOl = false; }
      if (!inUl) { html.push('<ul>'); inUl = true; }
      html.push(`<li>${inlineFmt(ulMatch[1])}</li>`);
      continue;
    }
    const olMatch = line.match(/^\s*\d+\.\s+(.*)$/);
    if (olMatch) {
      if (inUl) { html.push('</ul>'); inUl = false; }
      if (!inOl) { html.push('<ol>'); inOl = true; }
      html.push(`<li>${inlineFmt(olMatch[1])}</li>`);
      continue;
    }
    closeLists();
    html.push(`<p>${inlineFmt(line)}</p>`);
  }
  closeLists();
  return html.join('\n').replace(/@@CODEBLOCK_(\d+)@@/g, (_, i) => codeBlocks[Number(i)] || '');
}

function decisionMeta(status) {
  switch (status) {
    case 'choice':
      return { badge: '🟡 선택 대기 중', cls: 'decision-choice' };
    case 'confirm':
      return { badge: '🟠 실행 승인 대기', cls: 'decision-confirm' };
    case 'warning':
      return { badge: '🔴 주의 · 확인 필요', cls: 'decision-warning' };
    default:
      return { badge: '🟢 조치 불필요 (보고)', cls: 'decision-none' };
  }
}

function getActiveCard() {
  if (!cards.length) return null;
  return cards.find((c) => c.id === activeCardId) || cards[0];
}

function renderLiveBanner(liveStatus, config) {
  const pill = document.getElementById('watchBadge');
  const banner = document.getElementById('liveActivityBanner');
  const autoOn = config?.auto_watch !== false;

  pill.textContent = autoOn ? '🟢 실시간 자동 통역 중' : '⏸ 자동 감시 일시정지';
  pill.classList.toggle('active', autoOn);

  if (liveStatus?.state === 'interpreting') {
    banner.style.display = 'block';
    banner.innerHTML = `
      <div style="font-weight:700;margin-bottom:2px;">
        🔍 [${escapeHtml(liveStatus.agent)} · ${escapeHtml(liveStatus.project)}] 영어 답변 감지!
      </div>
      <div class="muted" style="font-size:11.5px;">
        프로젝트 코드와 대화 맥락을 직접 대조해 한국어 브리핑을 작성하고 있습니다…
      </div>
    `;
  } else {
    banner.style.display = 'none';
  }
}

function renderFeedTabs() {
  const el = document.getElementById('feedList');
  if (!cards.length) {
    el.innerHTML = '';
    return;
  }
  const active = getActiveCard();
  el.innerHTML = cards.slice(0, 8).map((c) => {
    const isSel = active && c.id === active.id;
    return `
      <button class="feed-chip ${isSel ? 'selected' : ''}" data-id="${escapeHtml(c.id)}">
        <span class="chip-agent">${escapeHtml(c.agent)}</span>
        <span class="chip-title">${escapeHtml(c.headline || '통역 카드')}</span>
      </button>
    `;
  }).join('');

  el.querySelectorAll('.feed-chip').forEach((btn) => {
    btn.onclick = () => {
      activeCardId = btn.getAttribute('data-id');
      showOriginal = false;
      renderMain();
      renderFeedTabs();
    };
  });
}

function renderMain() {
  const container = document.getElementById('mainCard');
  const card = getActiveCard();

  if (!card) {
    container.innerHTML = `
      <div class="empty-box">
        <div style="font-size:26px;margin-bottom:8px;">🛰️</div>
        <div style="font-weight:700;font-size:14px;margin-bottom:6px;">
          영어 답변이 나오면 드래그 없이 자동으로 여기에 통역됩니다
        </div>
        <div class="muted" style="line-height:1.6;">
          클로드코드 · 안티그래비티 · 코덱스의 대화를 실시간 감시 중입니다.<br/>
          영어 답변이 감지되면 에이전트가 <b>직접 관련 코드 파일을 열어보고</b><br/>
          <b>핵심 3줄 요약 · 결정 포인트 · 전문 한글 통역</b>을 띄워줍니다.<br/><br/>
          지금 바로 테스트하려면 위 <b>⚡ 방금 답변 통역</b>을 눌러보세요.
        </div>
      </div>
    `;
    return;
  }

  const dec = decisionMeta(card.decision_status);
  const tldrHtml = (card.tldr || []).map((b) => `<li>${inlineCodeOnly(b)}</li>`).join('');
  const inspectedHtml = (card.inspected_files || []).length
    ? `<div class="inspected-row">
         <span class="muted">📂 참조한 코드:</span>
         ${(card.inspected_files || []).map((f) => `<span class="code-pill">${escapeHtml(f)}</span>`).join('')}
       </div>`
    : '';

  const notesHtml = (card.context_notes || []).length
    ? `<div class="notes-box">
         <div class="sec-head">💡 에이전트가 코드에서 파악한 맥락 해설</div>
         ${(card.context_notes || []).map((n) => `
           <div class="note-item">
             <code>${escapeHtml(n.term)}</code> → <span>${escapeHtml(n.meaning)}</span>
           </div>
         `).join('')}
       </div>`
    : '';

  const repliesHtml = (card.suggested_replies || []).length
    ? `<div class="reply-chips">
         ${(card.suggested_replies || []).map((r, idx) => `
           <div class="reply-chip">
             <span class="reply-label">${escapeHtml(r.label)}:</span>
             <span class="reply-text">"${escapeHtml(r.prompt)}"</span>
             <button class="xs-btn btn-copy-reply" data-idx="${idx}">📋 복사</button>
             ${canSendToHost && card.agent === 'Antigravity' ? `<button class="xs-btn primary btn-send-reply" data-idx="${idx}">📨 전송</button>` : ''}
           </div>
         `).join('')}
       </div>`
    : '';

  const qaHtml = (card.qa_thread || []).map((q) => `
    <div class="qa-item">
      <div class="qa-q">🙋 ${escapeHtml(q.question)}</div>
      <div class="qa-a md-body">${renderMarkdown(q.answer)}</div>
      ${(q.inspected_files || []).length ? `<div class="muted" style="font-size:10.5px;margin-top:4px;">📂 추가 확인: ${(q.inspected_files || []).map(escapeHtml).join(', ')}</div>` : ''}
    </div>
  `).join('');

  container.innerHTML = `
    <div class="card-top">
      <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;">
        <span class="pill accent">${escapeHtml(card.agent)} · ${escapeHtml(card.project)}</span>
        <span class="pill">${escapeHtml(card.engine_used || 'Agentic Runtime')}</span>
      </div>
      <div style="display:flex;gap:5px;">
        <button class="xs-btn" id="btnToggleOrig">${showOriginal ? '한글 통역 보기' : '영어 원문 보기'}</button>
        <button class="xs-btn" id="btnCopyFull">📋 복사</button>
      </div>
    </div>

    <h2 class="headline">${escapeHtml(card.headline)}</h2>
    ${inspectedHtml}

    ${tldrHtml ? `
      <div class="tldr-box">
        <div class="sec-head">⚡ 핵심 요약 (TL;DR)</div>
        <ul class="tldr-list">${tldrHtml}</ul>
      </div>
    ` : ''}

    <div class="decision-box ${dec.cls}">
      <div style="display:flex;align-items:center;gap:7px;margin-bottom:4px;">
        <span class="dec-badge">${dec.badge}</span>
        <strong style="font-size:12px;">내가 결정 / 확인할 사항</strong>
      </div>
      <div style="font-size:12.5px;">${inlineCodeOnly(card.action_needed)}</div>
      ${repliesHtml}
    </div>

    <div class="trans-box">
      <div class="sec-head">${showOriginal ? '📄 영어 원문' : '📖 코드베이스 맥락 반영 전문 통역'}</div>
      <div class="md-body">${renderMarkdown(showOriginal ? card.source_text : card.translated_markdown)}</div>
    </div>

    ${notesHtml}

    <div class="sidekick-box">
      <div class="sec-head">💬 미니 사이드킥에게 바로 물어보기 (메인 에이전트 토큰 0)</div>
      <div class="preset-row">
        <button class="xs-btn preset-btn" data-q="easy" ${sidekickBusy ? 'disabled' : ''}>🍼 쉽게 풀어서 설명</button>
        <button class="xs-btn preset-btn" data-q="risk" ${sidekickBusy ? 'disabled' : ''}>⚠️ 숨은 리스크/부작용 점검</button>
        <button class="xs-btn preset-btn" data-q="reply" ${sidekickBusy ? 'disabled' : ''}>✍️ 답장 멘트 3개 추천</button>
      </div>
      <div id="qaThread">${qaHtml}</div>
      ${sidekickBusy ? '<div class="pulsing-note">🤖 사이드킥 에이전트가 프로젝트 코드를 확인하며 답변 작성 중...</div>' : ''}
      <div class="ask-row">
        <input type="text" id="inpSidekick" placeholder="예: 방금 바꾼 함수 호출하는 다른 파일은 영향 없어?" ${sidekickBusy ? 'disabled' : ''} />
        <button class="primary" id="btnAskSidekick" ${sidekickBusy ? 'disabled' : ''}>질문</button>
      </div>
    </div>
  `;

  document.getElementById('btnToggleOrig').onclick = () => {
    showOriginal = !showOriginal;
    renderMain();
  };

  document.getElementById('btnCopyFull').onclick = async (e) => {
    const btn = e.currentTarget;
    await navigator.clipboard.writeText(showOriginal ? card.source_text : card.translated_markdown);
    btn.textContent = '✅ 복사됨';
    setTimeout(() => { btn.textContent = '📋 복사'; }, 1200);
  };

  container.querySelectorAll('.btn-copy-reply').forEach((btn) => {
    btn.onclick = async () => {
      const idx = Number(btn.getAttribute('data-idx'));
      const prompt = card.suggested_replies?.[idx]?.prompt || '';
      await navigator.clipboard.writeText(prompt);
      btn.textContent = '✅ 복사됨';
      setTimeout(() => { btn.textContent = '📋 복사'; }, 1200);
    };
  });

  container.querySelectorAll('.btn-send-reply').forEach((btn) => {
    btn.onclick = async () => {
      const idx = Number(btn.getAttribute('data-idx'));
      const prompt = card.suggested_replies?.[idx]?.prompt || '';
      if (!prompt) return;
      try {
        await app.sendMessage({ role: 'user', content: [{ type: 'text', text: prompt }] });
        btn.textContent = '✅ 전송됨';
      } catch (_) {}
    };
  });

  container.querySelectorAll('.preset-btn').forEach((btn) => {
    btn.onclick = () => submitSidekickQuestion(card.id, btn.getAttribute('data-q'));
  });

  const inp = document.getElementById('inpSidekick');
  const askBtn = document.getElementById('btnAskSidekick');
  askBtn.onclick = () => {
    if (inp.value.trim()) submitSidekickQuestion(card.id, inp.value.trim());
  };
  inp.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.isComposing && inp.value.trim()) {
      e.preventDefault();
      submitSidekickQuestion(card.id, inp.value.trim());
    }
  });
}

function inlineCodeOnly(s) {
  return escapeHtml(s || '').replace(/`([^`]+)`/g, '<code>$1</code>');
}

async function callTool(name, args = {}) {
  const res = await app.callServerTool({ name, arguments: args });
  return res?.structuredContent || null;
}

async function submitSidekickQuestion(cardId, question) {
  sidekickBusy = true;
  renderMain();
  try {
    const snap = await callTool('app_ask_sidekick', { cardId, question });
    sidekickBusy = false;
    if (snap) applySnapshot(snap);
  } catch (_) {
    sidekickBusy = false;
    renderMain();
  }
}

function applySnapshot(snap) {
  if (!snap) return;
  if (Array.isArray(snap.cards)) {
    const prevNewest = cards[0]?.id || '';
    cards = snap.cards;
    if (snap.activeCardId) {
      activeCardId = snap.activeCardId;
    } else if (cards.length && cards[0].id !== prevNewest) {
      // Auto-follow newest English reply card!
      activeCardId = cards[0].id;
      showOriginal = false;
    } else if (!activeCardId && cards.length) {
      activeCardId = cards[0].id;
    }
  }
  if (snap.config) {
    document.getElementById('cfgRuntime').value = snap.config.runtime || 'auto';
    document.getElementById('cfgAutoWatch').checked = snap.config.auto_watch !== false;
    document.getElementById('cfgApiKey').placeholder = snap.config.has_api_key
      ? `Gemini 키 등록됨 (${snap.config.gemini_api_key})`
      : '선택사항: AIza... (입력 시 0.9초 초고속 모드)';
  }
  renderLiveBanner(snap.liveStatus, snap.config);
  renderFeedTabs();
  if (!sidekickBusy) renderMain();
}

app.ontoolinput = () => {};
app.ontoolresult = (res) => {
  if (res?.structuredContent) applySnapshot(res.structuredContent);
};
app.onhostcontextchanged = (ctx) => {
  if (ctx.theme) applyDocumentTheme(ctx.theme);
  if (ctx.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
};

function wireToolbar() {
  document.getElementById('btnForceLatest').onclick = async (e) => {
    const btn = e.currentTarget;
    const origTxt = btn.textContent;
    btn.textContent = '🔍 코드 조회 및 통역 중...';
    btn.disabled = true;
    try {
      const snap = await callTool('app_interpret_latest', { force: true });
      if (snap) applySnapshot(snap);
    } finally {
      btn.textContent = origTxt;
      btn.disabled = false;
    }
  };

  document.getElementById('btnPasteToggle').onclick = () => {
    document.getElementById('manualBox').classList.toggle('open');
  };

  document.getElementById('btnSettingsToggle').onclick = () => {
    document.getElementById('settingsBox').classList.toggle('open');
  };

  document.getElementById('btnRunManual').onclick = async (e) => {
    const txt = document.getElementById('txtManual').value.trim();
    if (!txt) return;
    const btn = e.currentTarget;
    btn.textContent = '통역 중...';
    btn.disabled = true;
    try {
      const snap = await callTool('app_interpret_custom', { text: txt });
      document.getElementById('txtManual').value = '';
      document.getElementById('manualBox').classList.remove('open');
      if (snap) applySnapshot(snap);
    } finally {
      btn.textContent = '맥락 통역';
      btn.disabled = false;
    }
  };

  document.getElementById('btnSaveSettings').onclick = async () => {
    const snap = await callTool('app_update_settings', {
      autoWatch: document.getElementById('cfgAutoWatch').checked,
      runtime: document.getElementById('cfgRuntime').value,
      apiKey: document.getElementById('cfgApiKey').value.trim(),
    });
    document.getElementById('cfgApiKey').value = '';
    document.getElementById('settingsBox').classList.remove('open');
    if (snap) applySnapshot(snap);
  };

  setInterval(async () => {
    if (document.hidden || sidekickBusy) return;
    try {
      const snap = await callTool('app_poll_live', {});
      if (snap) applySnapshot(snap);
    } catch (_) {}
  }, 2200);
}

(async () => {
  wireToolbar();
  renderMain();
  await app.connect();
  const caps = app.getHostCapabilities() || {};
  canSendToHost = Boolean(caps.message);
  const ctx = app.getHostContext();
  if (ctx?.theme) applyDocumentTheme(ctx.theme);
  if (ctx?.styles?.variables) applyHostStyleVariables(ctx.styles.variables);
  try {
    const snap = await callTool('app_poll_live', {});
    if (snap) applySnapshot(snap);
  } catch (_) {}
})();
