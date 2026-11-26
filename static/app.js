import { CATEGORIES, generate, checkAnswer, answerText } from './problems.js';
import { streamChat, hintMessages, explainMessages, chatMessages, bookMessages } from './llm.js';

// ---------- state ----------
const CATS = Object.keys(CATEGORIES);
const blankProgress = () => ({
  skill: Object.fromEntries(CATS.map((c) => [c, 25])),
  stats: Object.fromEntries(CATS.map((c) => [c, { attempts: 0, correct: 0 }])),
  streak: 0, best: 0, history: [],
});
const state = {
  profile: localStorage.getItem('profile') || '',
  progress: blankProgress(),
  settings: { lang: 'en', model: '', ...JSON.parse(localStorage.getItem('settings') || '{}') },
  llmOk: null,
  s: null, // current practice session
};

const $ = (sel, el = document) => el.querySelector(sel);
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const main = $('#main');

const UI = {
  en: { hint: 'Hint', check: 'Check', next: 'Next problem', show: 'Show solution', explain: 'Explain with AI', ask: 'Ask the tutor about this problem…' },
  ru: { hint: 'Подсказка', check: 'Проверить', next: 'Следующая задача', show: 'Показать решение', explain: 'Объяснить (ИИ)', ask: 'Спросите репетитора об этой задаче…' },
  kk: { hint: 'Көмек', check: 'Тексеру', next: 'Келесі есеп', show: 'Шешімін көрсету', explain: 'ЖИ түсіндірсін', ask: 'Осы есеп туралы репетитордан сұраңыз…' },
};
const t = (k) => (UI[state.settings.lang] || UI.en)[k];

// ---------- persistence (server first, localStorage as backup) ----------
let saveTimer;
function saveProgress() {
  localStorage.setItem(`progress:${state.profile}`, JSON.stringify(state.progress));
  clearTimeout(saveTimer);
  saveTimer = setTimeout(() => {
    fetch(`/api/progress/${encodeURIComponent(state.profile)}`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(state.progress),
    }).catch(() => {});
  }, 400);
}
async function loadProgress() {
  let p = null;
  try {
    const r = await fetch(`/api/progress/${encodeURIComponent(state.profile)}`);
    if (r.ok) p = await r.json();
  } catch {}
  if (!p) p = JSON.parse(localStorage.getItem(`progress:${state.profile}`) || 'null');
  state.progress = { ...blankProgress(), ...(p || {}) };
}
const saveSettings = () => localStorage.setItem('settings', JSON.stringify(state.settings));

// ---------- skill model ----------
const levelFor = (skill) => (skill < 40 ? 1 : skill < 70 ? 2 : 3);
const overall = () => CATS.reduce((s, c) => s + state.progress.skill[c], 0) / CATS.length;
const pisaLevel = (x) => Math.max(1, Math.min(6, 1 + Math.floor(x / 17)));

function record(category, level, outcome, hints) {
  const p = state.progress;
  const gain = { first: 10 - 2 * Math.min(hints, 3), second: 3, fail: -7 }[outcome] * (outcome === 'fail' ? 1 : [0, 0.8, 1, 1.25][level]);
  p.skill[category] = Math.max(0, Math.min(100, p.skill[category] + gain));
  p.stats[category].attempts++;
  if (outcome !== 'fail') p.stats[category].correct++;
  p.streak = outcome === 'first' ? p.streak + 1 : 0;
  p.best = Math.max(p.best, p.streak);
  p.history.push({ t: Date.now(), c: category, l: level, o: outcome, h: hints });
  if (p.history.length > 500) p.history = p.history.slice(-500);
  saveProgress();
}

function nextCategory(mode) {
  if (mode !== 'mix') return mode;
  // favour weaker areas: weight = (110 - skill)
  const w = CATS.map((c) => 110 - state.progress.skill[c]);
  let r = Math.random() * w.reduce((a, b) => a + b, 0);
  for (let i = 0; i < CATS.length; i++) if ((r -= w[i]) <= 0) return CATS[i];
  return CATS[0];
}

// ---------- views ----------
function setNav(active) {
  document.querySelectorAll('.nav button').forEach((b) => b.classList.toggle('active', b.dataset.view === active));
}

function renderProfile() {
  setNav('');
  main.innerHTML = `
    <section class="card narrow center">
      <div class="logo-big">∑</div>
      <h1>PISA Math Trainer</h1>
      <p class="muted">Practise real-life math problems in the style of PISA, with a private AI tutor running on your own computer.</p>
      <form id="pform" class="stack">
        <label>Your name or nickname
          <input id="pname" maxlength="32" required pattern="[\\p{L}\\p{N} _\\-]{1,32}" placeholder="e.g. Aida" autocomplete="nickname"/></label>
        <button class="btn primary">Start</button>
        <p class="muted small">Your progress is saved on the computer running the server, so you can continue on your phone with the same name.</p>
      </form>
    </section>`;
  $('#pform').onsubmit = async (e) => {
    e.preventDefault();
    state.profile = $('#pname').value.trim();
    localStorage.setItem('profile', state.profile);
    await loadProgress();
    go('home');
  };
}

function renderHome() {
  setNav('home');
  const p = state.progress, ov = overall();
  const total = CATS.reduce((s, c) => s + p.stats[c].attempts, 0);
  const correct = CATS.reduce((s, c) => s + p.stats[c].correct, 0);
  main.innerHTML = `
    <section class="hero card">
      <div>
        <h1>Hi, ${esc(state.profile)} 👋</h1>
        <p class="muted">${total ? `${total} problems done · ${Math.round((100 * correct) / total)}% correct · best streak ${p.best}` : 'Start with mixed practice. The trainer adapts to your level.'}</p>
        <button class="btn primary big" data-go="mix">▶ Adaptive practice</button>
      </div>
      <div class="level-badge" title="An informal estimate, not an official PISA score">
        <span class="small muted">est. level</span><strong>${pisaLevel(ov)}</strong><span class="small muted">of 6</span>
      </div>
    </section>
    <h2 class="section-title">Content areas</h2>
    <section class="grid">
      ${CATS.map((c) => {
        const k = CATEGORIES[c], st = p.stats[c], sk = Math.round(p.skill[c]);
        return `<button class="card cat" data-go="${c}">
          <div class="cat-head"><span class="cat-icon">${k.icon}</span><span class="lvl">Level ${levelFor(sk)}/3</span></div>
          <h3>${k.name}</h3><p class="muted small">${k.blurb}</p>
          <div class="bar"><i style="width:${sk}%"></i></div>
          <p class="small muted">${st.attempts ? `${st.correct}/${st.attempts} correct` : 'Not started'}</p>
        </button>`;
      }).join('')}
    </section>
    <p class="small muted center">AI tutor: <span class="dot ${state.llmOk ? 'ok' : state.llmOk === false ? 'bad' : ''}"></span>
      ${state.llmOk ? 'connected' : state.llmOk === false ? 'not reachable — practice still works, hints need the LLM (see Settings)' : 'checking…'}</p>`;
  main.querySelectorAll('[data-go]').forEach((b) => (b.onclick = () => startPractice(b.dataset.go)));
}

function startPractice(mode) {
  state.s = { mode };
  newProblem();
}

function newProblem() {
  const s = state.s;
  const cat = nextCategory(s.mode);
  Object.assign(s, {
    problem: generate(cat, levelFor(state.progress.skill[cat])),
    tries: 0, hints: 0, done: false, revealed: false, lastWrong: '', chat: [], abort: null,
  });
  renderPractice();
}

function renderPractice() {
  setNav('practice');
  const { problem: p, mode } = state.s;
  const cat = CATEGORIES[p.category];
  const ans = p.answer;
  const input = ans.type === 'choice'
    ? `<div class="choices">${ans.options.map((o, i) => `<button class="btn choice" data-i="${i}">${esc(o)}</button>`).join('')}</div>`
    : `<div class="answer-row"><input id="ans" inputmode="${ans.type === 'fraction' ? 'text' : 'decimal'}" autocomplete="off" placeholder="${ans.type === 'fraction' ? 'e.g. 3/8' : 'Your answer'}"/>
       ${ans.unit ? `<span class="unit">${esc(ans.unit)}</span>` : ''}<button class="btn primary" id="check">${t('check')}</button></div>`;
  main.innerHTML = `
    <div class="practice">
      <section class="card problem">
        <div class="meta">
          <span class="tag">${cat.icon} ${cat.name}</span>
          <span class="tag level">Level ${p.level}</span>
          <span class="spacer"></span>
          <span class="small muted">${mode === 'mix' ? 'Adaptive mix' : 'Focused'} · streak ${state.progress.streak}</span>
        </div>
        <h2>${esc(p.title)}</h2>
        <p class="context">${esc(p.context)}</p>
        ${p.visual ? `<figure class="visual">${p.visual}</figure>` : ''}
        <p class="question">${esc(p.question)}</p>
        ${input}
        <div id="feedback" class="feedback" aria-live="polite"></div>
        <div class="actions">
          <button class="btn" id="hint">💡 ${t('hint')}</button>
          <button class="btn ghost" id="show">${t('show')}</button>
          <span class="spacer"></span>
          <button class="btn primary hidden" id="next">${t('next')} →</button>
        </div>
        <div id="solution"></div>
      </section>
      <section class="card tutor">
        <h3>🤖 AI tutor</h3>
        <div id="chat" class="chat"><p class="muted small">Stuck? Ask a question, press Hint, or ask “what should I do first?”.</p></div>
        <form id="chatform" class="chat-input">
          <input id="chatq" placeholder="${t('ask')}" autocomplete="off"/>
          <button class="btn primary" aria-label="Send">➤</button>
        </form>
      </section>
    </div>`;

  if (ans.type === 'choice') {
    main.querySelectorAll('.choice').forEach((b) => (b.onclick = () => submit(b.dataset.i, b)));
  } else {
    $('#check').onclick = () => submit($('#ans').value);
    $('#ans').onkeydown = (e) => { if (e.key === 'Enter') submit($('#ans').value); };
    setTimeout(() => window.matchMedia('(pointer:fine)').matches && $('#ans')?.focus(), 50);
  }
  $('#hint').onclick = askHint;
  $('#show').onclick = () => finish('fail', true);
  $('#next').onclick = newProblem;
  $('#chatform').onsubmit = (e) => { e.preventDefault(); const q = $('#chatq').value.trim(); if (q) { $('#chatq').value = ''; askTutor(q); } };
}

function feedback(html, kind) {
  const f = $('#feedback');
  f.className = `feedback ${kind}`;
  f.innerHTML = html;
}

function submit(value, btn) {
  const s = state.s;
  if (s.done) return;
  const res = checkAnswer(s.problem, value);
  if (!res.valid) return feedback('Please enter a number (use . or , for decimals, or a fraction like 3/8).', 'warn');
  s.tries++;
  const shown = s.problem.answer.type === 'choice' ? s.problem.answer.options[value] : value;
  if (res.correct) {
    btn?.classList.add('right');
    feedback(s.tries === 1 ? '✅ Correct! Well done.' : '✅ Correct on the second try.', 'ok');
    finish(s.tries === 1 ? 'first' : 'second');
  } else {
    if (btn) { btn.classList.add('wrong'); btn.disabled = true; }
    s.lastWrong = shown;
    if (s.tries >= 2) {
      feedback(`❌ Not quite. The correct answer is <b>${esc(answerText(s.problem))}</b>.`, 'bad');
      finish('fail');
    } else {
      feedback('❌ Not quite — check your work and try once more. Need a hint?', 'bad');
    }
  }
}

function finish(outcome, gaveUp = false) {
  const s = state.s;
  if (s.done) return;
  s.done = true; s.revealed = true;
  if (gaveUp) feedback(`The correct answer is <b>${esc(answerText(s.problem))}</b>.`, 'warn');
  record(s.problem.category, s.problem.level, outcome, s.hints);
  main.querySelectorAll('.choice, #check, #ans, #show').forEach((el) => (el.disabled = true));
  $('#next').classList.remove('hidden');
  $('#solution').innerHTML = `
    <details class="steps" ${outcome === 'first' ? '' : 'open'}><summary>Worked solution</summary>
      <ol>${s.problem.steps.map((x) => `<li>${esc(x)}</li>`).join('')}</ol>
    </details>
    ${outcome !== 'first' ? `<button class="btn" id="explain">🧠 ${t('explain')}</button>` : ''}`;
  const ex = $('#explain');
  if (ex) ex.onclick = () => {
    ex.disabled = true;
    runLLM((excerpts) => explainMessages(s.problem, state.settings.lang, { studentAnswer: s.lastWrong, excerpts }), 'Explain my mistake', { query: problemQuery(s.problem) });
  };
  $('#next').focus();
}

// ---------- textbooks (RAG) ----------
const problemQuery = (p, extra = '') => `${extra} ${p.topic} ${p.title}`.trim();

async function findExcerpts(query, k = 3) {
  try {
    const r = await fetch('/api/rag/search', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query, k, class: state.progress.classCode || '' }),
    });
    return r.ok ? (await r.json()).results || [] : [];
  } catch { return []; }
}

const bookUrl = (e) => `/api/book/${encodeURIComponent(e.library)}/${encodeURIComponent(e.file)}${e.file.toLowerCase().endsWith('.pdf') ? `#page=${e.page}` : ''}`;

// Numbered like the prompt, so "[2]" in the answer matches chip [2]. Cited ones are highlighted.
function sourcesEl(excerpts, answer = '') {
  const div = document.createElement('div');
  div.className = 'sources';
  div.innerHTML = '<span class="muted">📖 Textbook:</span> ' + excerpts.map((e, i) =>
    `<a class="${answer.includes(`[${i + 1}]`) ? 'cited' : ''}" href="${bookUrl(e)}" target="_blank" rel="noopener" title="${esc(e.text.slice(0, 300))}">[${i + 1}] ${esc(e.title)}, p. ${e.page}</a>`).join(' ');
  return div;
}

function askHint() {
  const s = state.s;
  s.hints++;
  const hintNo = s.hints;
  runLLM((excerpts) => hintMessages(s.problem, state.settings.lang, { wrongAnswer: s.lastWrong, hintNo, excerpts }), `Hint ${hintNo}`, { query: problemQuery(s.problem) });
}

function askTutor(q) {
  const s = state.s;
  s.chat.push({ role: 'user', content: q });
  runLLM((excerpts) => chatMessages(s.problem, state.settings.lang, s.chat, s.revealed, excerpts), q, { isChat: true, query: problemQuery(s.problem, q) });
}

function addBubble(role, text, box = $('#chat')) {
  if (box.querySelector('p.muted')) box.innerHTML = '';
  const div = document.createElement('div');
  div.className = `bubble ${role}`;
  div.textContent = text;
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
  return div;
}

// build(excerpts) -> messages. Textbook excerpts are looked up first, then the LLM answers with them.
async function runLLM(build, label, { isChat = false, query = '', box = null, session = state.s, k = 3 } = {}) {
  session.abort?.abort();
  const ctrl = new AbortController();
  session.abort = ctrl;
  box = box || $('#chat');
  addBubble('user', label, box);
  const out = addBubble('ai', '📖 …', box);
  out.classList.add('typing');
  session.busy = true;
  const excerpts = query ? await findExcerpts(query, k) : [];
  if (ctrl.signal.aborted) { out.remove(); return; }
  try {
    const text = await streamChat(build(excerpts), {
      model: state.settings.model, signal: ctrl.signal,
      onToken: (txt) => { out.textContent = txt; box.scrollTop = 1e9; },
    });
    out.textContent = text || '(no answer from the model)';
    if (excerpts.length) out.after(sourcesEl(excerpts, text));
    if (isChat) session.chat.push({ role: 'assistant', content: text, excerpts });
    state.llmOk = true;
  } catch (e) {
    if (e.name === 'AbortError') return;
    out.textContent = `⚠️ AI tutor unavailable: ${e.message}`;
    out.classList.add('err');
    if (isChat) session.chat.pop();
  } finally {
    out.classList.remove('typing');
    box.scrollTop = 1e9;
    if (session.abort === ctrl) session.busy = false;
  }
}

async function renderSettings() {
  setNav('settings');
  let cfg = {};
  try { cfg = await (await fetch('/api/config')).json(); } catch {}
  main.innerHTML = `
    <section class="card narrow stack">
      <h2>Student</h2>
      <label>Tutor language
        <select id="lang"><option value="en">English</option><option value="ru">Русский</option><option value="kk">Қазақша</option></select></label>
      <p class="small muted">Profile: <b>${esc(state.profile)}</b></p>
      <div class="row">
        <button class="btn" id="switch">Switch profile</button>
        <button class="btn danger" id="reset">Reset my progress</button>
      </div>
      <p class="small muted">Open on your phone (same Wi-Fi): <b>${esc(cfg.lan_url || location.origin)}</b></p>
    </section>

    <section class="card narrow stack">
      <h2>AI server</h2>
      <p class="small muted">The LLM can run on this PC or on any other device in your local network, through its OpenAI-compatible API
        (Ollama, LM Studio, llama.cpp, Jan, KoboldCpp…).</p>
      ${cfg.can_admin ? `
        <label>LLM API address
          <input id="llmurl" value="${esc(cfg.llm_url || '')}" placeholder="http://192.168.1.50:11434" autocomplete="off" spellcheck="false"/></label>
        <p class="small muted" style="margin-top:-.5rem">Just an IP works too: <code>192.168.1.50</code> = Ollama on port 11434. LM Studio: <code>192.168.1.50:1234</code>.</p>
        <label>API key <span class="muted small">(only if your LLM server needs one)</span>
          <input id="llmkey" type="password" placeholder="${cfg.has_key ? '•••••• (saved — leave empty to keep)' : 'none'}" autocomplete="off"/></label>
        <div class="row">
          <button class="btn" id="scan">🔍 Find on my network</button>
          <button class="btn" id="check">Check address</button>
          <button class="btn primary" id="save">Save</button>
        </div>
        <div id="scanres" class="stack small"></div>
        <label>Textbook search model <span class="muted small">(embeddings; empty = keywords only)</span>
          <input id="embmodel" value="${esc(cfg.embed_model || '')}" placeholder="bge-m3" autocomplete="off" spellcheck="false"/></label>
        <p class="small ${cfg.embed_ok ? 'ok-text' : 'muted'}" style="margin-top:-.5rem">${cfg.embed_ok ? '✅ available' : cfg.embed_model ? `Not available on the AI server — install with <code>ollama pull ${esc(cfg.embed_model)}</code>. Keyword search still works.` : 'Keyword search only.'}</p>
        <label>Default model for all students
          <select id="srvmodel"><option value="">Automatic (first available)</option></select></label>
      ` : `
        <p>Connected to: <code>${esc(cfg.llm_url || '?')}</code></p>
        <p class="small muted">To change the AI server, open the app on the PC that runs <code>server.py</code> (http://localhost:${location.port || 80}).</p>
      `}
      <hr/>
      <label>Model on this device <select id="model"><option value="">Server default${cfg.model ? ` (${esc(cfg.model)})` : ''}</option></select></label>
      <div class="row"><button class="btn" id="test">Test the tutor</button></div>
      <span id="testres" class="small"></span>
    </section>`;

  $('#lang').value = state.settings.lang;
  $('#lang').onchange = (e) => { state.settings.lang = e.target.value; saveSettings(); };
  $('#switch').onclick = () => { localStorage.removeItem('profile'); state.profile = ''; renderProfile(); };
  $('#reset').onclick = () => { if (confirm('Delete all progress for this profile?')) { state.progress = blankProgress(); saveProgress(); go('home'); } };
  $('#test').onclick = async () => {
    $('#testres').textContent = 'Asking the model…';
    try {
      const txt = await streamChat([{ role: 'user', content: 'Reply with just: OK' }], { model: state.settings.model });
      $('#testres').textContent = `✅ Model replied: “${txt.slice(0, 60)}”`;
      state.llmOk = true;
    } catch (e) { $('#testres').textContent = `❌ ${e.message}`; state.llmOk = false; }
  };

  const fillModels = (sel, models, value) => {
    while (sel.options.length > 1) sel.remove(1);
    models.forEach((m) => sel.add(new Option(m, m)));
    if (value && !models.includes(value)) sel.add(new Option(`${value} (not found)`, value));
    sel.value = value || '';
  };
  let models = [];
  try { models = (await (await fetch('/api/models')).json()).models || []; } catch {}
  fillModels($('#model'), models, state.settings.model);
  $('#model').onchange = (e) => { state.settings.model = e.target.value; saveSettings(); };
  if (!cfg.can_admin) return;

  fillModels($('#srvmodel'), models, cfg.model_fixed ? cfg.model : '');
  const post = async (url, body) => (await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })).json();
  const target = () => ({ llm_url: $('#llmurl').value, api_key: $('#llmkey').value || '__keep__' });
  const res = $('#scanres');

  $('#check').onclick = async () => {
    res.innerHTML = 'Connecting…';
    const r = await post('/api/llm/test', target());
    if (r.error && !r.llm_url) { res.innerHTML = `<p class="err-text">❌ ${esc(r.error)}</p>`; return; }
    $('#llmurl').value = r.llm_url;
    if (r.ok) { res.innerHTML = `<p class="ok-text">✅ Connected. Models: ${esc(r.models.join(', ') || 'none — download a model on that device')}</p>`; fillModels($('#srvmodel'), r.models, $('#srvmodel').value); }
    else res.innerHTML = `<p class="err-text">❌ ${esc(r.llm_url)}: ${esc(r.error)}</p>`;
  };

  $('#save').onclick = async () => {
    const r = await post('/api/config', { ...target(), model: $('#srvmodel').value, embed_model: $('#embmodel').value.trim() });
    if (r.error) { res.innerHTML = `<p class="err-text">❌ ${esc(r.error)}</p>`; return; }
    state.settings.model = ''; saveSettings();
    res.innerHTML = '<p class="ok-text">✅ Saved. All students now use this AI server.</p>';
    checkLLM();
    setTimeout(renderSettings, 900);
  };

  $('#scan').onclick = async () => {
    const btn = $('#scan'); btn.disabled = true;
    res.innerHTML = 'Scanning your network for LLM servers (about 5–10 seconds)…';
    try {
      const r = await (await fetch('/api/llm/scan')).json();
      if (!r.found?.length) {
        res.innerHTML = `<p>Nothing found in ${esc(r.subnet || 'your network')}. On the LLM device, make sure the server listens on the network
          (Ollama: set <code>OLLAMA_HOST=0.0.0.0</code>; LM Studio: “Serve on Local Network”) and that its firewall allows the port.</p>`;
      } else {
        res.innerHTML = '<p>Found — tap one to use it:</p>' + r.found.map((f, i) =>
          `<button class="btn found" data-i="${i}"><b>${esc(f.url)}</b> <span class="muted">· ${esc(f.host)}</span><br/>
           <span class="small muted">${f.needs_key ? 'needs an API key' : esc(f.models.slice(0, 4).join(', ') || 'no models')}</span></button>`).join('');
        res.querySelectorAll('.found').forEach((b) => (b.onclick = () => {
          const f = r.found[b.dataset.i];
          $('#llmurl').value = f.url;
          fillModels($('#srvmodel'), f.models, '');
          res.querySelectorAll('.found').forEach((x) => x.classList.toggle('picked', x === b));
        }));
      }
    } catch (e) { res.innerHTML = `<p class="err-text">❌ ${esc(e.message)}</p>`; }
    btn.disabled = false;
  };
}

// ---------- Books page: ask the textbooks, class, teacher panel ----------
const bookSession = { chat: [], abort: null };
const teacher = { code: '', pin: '', name: '' }; // kept in memory only

const STATUS = {
  ready: (b) => `✅ ${b.pages || '?'} page${b.pages === 1 ? '' : 's'}${b.vectors ? '' : ' · keyword search'}${b.scanned ? ' · ⚠️ partly scanned' : ''}`,
  indexing: (b) => `⏳ ${esc(b.progress || 'indexing…')}`,
  queued: () => '⏳ waiting to be indexed',
  error: (b) => `⚠️ ${esc(b.error || 'error')}`,
};

function bookList(books, { target, manage } = {}) {
  if (!books.length) return '<p class="muted small">No books yet.</p>';
  return `<ul class="books">${books.map((b) => `
    <li><span class="book-icon">${b.file.toLowerCase().endsWith('.pdf') ? '📕' : '📄'}</span>
      <div class="grow"><a href="/api/book/${encodeURIComponent(target)}/${encodeURIComponent(b.file)}" target="_blank" rel="noopener">${esc(b.title || b.file)}</a>
        <div class="small muted">${(STATUS[b.status] || STATUS.queued)(b)}</div></div>
      ${manage ? `<button class="btn ghost small-btn del" data-target="${esc(target)}" data-file="${esc(b.file)}" title="Delete">🗑</button>` : ''}
    </li>`).join('')}</ul>`;
}

async function api(url, body, pin) {
  const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json', ...(pin ? { 'X-Pin': pin } : {}) }, body: JSON.stringify(body || {}) });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || `HTTP ${r.status}`);
  return j;
}

async function uploadFiles(target, files, pin, statusEl) {
  for (const f of files) {
    statusEl.textContent = `Uploading ${f.name} (${(f.size / 1048576).toFixed(1)} MB)…`;
    const r = await fetch(`/api/lib/${encodeURIComponent(target)}/upload?name=${encodeURIComponent(f.name)}`, { method: 'POST', headers: pin ? { 'X-Pin': pin } : {}, body: f });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) { statusEl.textContent = `❌ ${f.name}: ${j.error || r.status}`; return; }
  }
  statusEl.textContent = '✅ Uploaded. Indexing runs in the background — you can keep working.';
}

let libTimer;
async function renderBooks() {
  setNav('books');
  clearTimeout(libTimer);
  const code = state.progress.classCode || '';
  let lib;
  try { lib = await (await fetch(`/api/library?class=${encodeURIComponent(code)}`)).json(); }
  catch { main.innerHTML = '<section class="card">Cannot load the library.</section>'; return; }
  if (state.view !== 'books') return;
  const cls = lib.class;
  if (code && !cls) { state.progress.classCode = ''; saveProgress(); }
  const searched = cls?.mode === 'own' ? cls.books : [...lib.default.books, ...(cls?.books || [])];
  const readyCount = searched.filter((b) => b.status === 'ready').length;
  const teacherCls = teacher.code ? (teacher.code === cls?.code ? cls : null) : null;

  main.innerHTML = `
    <section class="card stack">
      <h2>📚 Ask your textbooks</h2>
      <p class="small muted">Answers come only from ${cls ? (cls.mode === 'own' ? `your class's books (${esc(cls.name)})` : `the school library and your class's books (${esc(cls.name)})`) : 'the school library'}
        · ${readyCount} book${readyCount === 1 ? '' : 's'} ready${lib.embed.ok ? '' : ' · keyword search'}</p>
      <div id="bookchat" class="chat book-chat"><p class="muted small">Try: “What is the Pythagorean theorem?”, “Как найти процент от числа?”, “Ықтималдық дегеніміз не?”</p></div>
      <form id="bookform" class="chat-input">
        <input id="bookq" placeholder="Ask about any topic in your textbooks…" autocomplete="off" ${readyCount ? '' : 'disabled'}/>
        <button class="btn primary" ${readyCount ? '' : 'disabled'}>Ask</button>
      </form>
    </section>

    <section class="card stack">
      <h2>My class</h2>
      ${cls ? `<p>You are in <b>${esc(cls.name)}</b> <span class="tag">${esc(cls.code)}</span></p>
        <p class="small muted">${cls.mode === 'own' ? 'Your teacher uses only their own books.' : 'Your teacher added books to the school library.'}</p>
        <div class="row"><button class="btn ghost" id="leave">Leave class</button></div>`
      : `<p class="small muted">If your teacher gave you a class code, enter it to use your teacher's textbooks.</p>
        <form id="joinform" class="row"><input id="joincode" maxlength="6" placeholder="Class code, e.g. K7M2QX" style="text-transform:uppercase;flex:1"/><button class="btn primary">Join</button></form>
        <span id="joinres" class="small"></span>`}
    </section>

    <section class="card stack">
      <h2>Library</h2>
      ${cls?.mode !== 'own' ? `<h3 class="sub">School library</h3>${bookList(lib.default.books, { target: 'default', manage: lib.default.can_manage })}` : ''}
      ${cls ? `<h3 class="sub">${esc(cls.name)} — teacher's books</h3>${bookList(cls.books, { target: cls.code, manage: !!teacherCls })}` : ''}
      ${lib.embed.ok === false ? `<p class="small muted">ℹ️ Smart search model <code>${esc(lib.embed.model || '—')}</code> is not available on the AI server, so search uses keywords only.
        For better results (and questions in a different language than the book) run <code>ollama pull ${esc(lib.embed.model || 'bge-m3')}</code> on the AI computer${lib.default.can_manage ? ', then press Re-index' : ''}.</p>` : ''}
      ${lib.default.can_manage ? `
        <div class="manage">
          <h3 class="sub">Manage the school library <span class="small muted">(only on this PC)</span></h3>
          <p class="small muted">Add PDFs with selectable text, TXT or MD. You can also copy files into the <code>textbooks</code> folder and press Re-index.</p>
          <div class="row"><label class="btn">⬆ Upload books<input type="file" id="defup" accept=".pdf,.txt,.md" multiple hidden/></label>
            <button class="btn" id="reindex">↻ Re-index</button></div>
          <span id="defres" class="small"></span>
        </div>` : ''}
    </section>

    <details class="card stack" id="teacherbox" ${teacher.code ? 'open' : ''}>
      <summary><b>👩‍🏫 For teachers</b> <span class="small muted">— use your own textbooks with your class</span></summary>
      ${teacher.code ? `
        <div class="stack">
          <p>Managing <b>${esc(teacher.name)}</b> · give students this code: <span class="code-big">${esc(teacher.code)}</span></p>
          ${teacherCls ? '' : '<p class="small muted">Tip: join your own class above to see its books in the Library list.</p>'}
          <label>Which books should your students use?
            <select id="tmode"><option value="add">School library + my books</option><option value="own">Only my books</option></select></label>
          <div class="row"><label class="btn primary">⬆ Upload my books<input type="file" id="tup" accept=".pdf,.txt,.md" multiple hidden/></label>
            <button class="btn ghost" id="tlogout">Log out</button></div>
          <span id="tres" class="small"></span>
          <div id="tbooks"></div>
        </div>` : `
        <div class="grid2">
          <form id="newclass" class="stack">
            <h3 class="sub">Create a class</h3>
            <input id="ncname" placeholder="Class name, e.g. 9A Algebra" maxlength="60" required/>
            <input id="ncpin" type="password" placeholder="Choose a PIN (4+ characters)" minlength="4" required autocomplete="new-password"/>
            <button class="btn primary">Create</button>
          </form>
          <form id="openclass" class="stack">
            <h3 class="sub">Manage my class</h3>
            <input id="occode" placeholder="Class code" maxlength="6" style="text-transform:uppercase" required/>
            <input id="ocpin" type="password" placeholder="PIN" required autocomplete="current-password"/>
            <button class="btn">Open</button>
          </form>
        </div>
        <span id="tres" class="small"></span>`}
    </details>`;

  // ----- ask the textbooks -----
  for (const m of bookSession.chat) {
    const el = addBubble(m.role === 'user' ? 'user' : 'ai', m.content, $('#bookchat'));
    if (m.excerpts?.length) el.after(sourcesEl(m.excerpts, m.content));
  }
  $('#bookform').onsubmit = (e) => {
    e.preventDefault();
    const q = $('#bookq').value.trim();
    if (!q) return;
    $('#bookq').value = '';
    const history = bookSession.chat.slice();
    bookSession.chat.push({ role: 'user', content: q });
    runLLM((ex) => bookMessages(q, state.settings.lang, ex, history), q,
      { isChat: true, query: q, box: $('#bookchat'), session: bookSession, k: 4 });
  };

  // ----- student class -----
  if ($('#joinform')) $('#joinform').onsubmit = async (e) => {
    e.preventDefault();
    const c = $('#joincode').value.trim().toUpperCase();
    const r = await fetch(`/api/class/${encodeURIComponent(c)}`);
    if (!r.ok) { $('#joinres').textContent = '❌ No class with this code.'; return; }
    state.progress.classCode = c; saveProgress(); renderBooks();
  };
  if ($('#leave')) $('#leave').onclick = () => { state.progress.classCode = ''; saveProgress(); renderBooks(); };

  // ----- delete buttons (admin: school library, teacher: own class) -----
  main.querySelectorAll('.del').forEach((b) => (b.onclick = async () => {
    if (!confirm(`Delete “${b.dataset.file}” from the library?`)) return;
    try { await api(`/api/lib/${encodeURIComponent(b.dataset.target)}/delete`, { file: b.dataset.file }, b.dataset.target === 'default' ? '' : teacher.pin); renderBooks(); }
    catch (err) { alert(err.message); }
  }));

  // ----- admin: school library -----
  if ($('#defup')) {
    $('#defup').onchange = async (e) => { await uploadFiles('default', [...e.target.files], '', $('#defres')); setTimeout(renderBooks, 800); };
    $('#reindex').onclick = async () => { await api('/api/library/reindex'); $('#defres').textContent = 'Re-indexing started…'; setTimeout(renderBooks, 800); };
  }

  // ----- teacher -----
  const tres = $('#tres');
  if ($('#newclass')) $('#newclass').onsubmit = async (e) => {
    e.preventDefault();
    try {
      const c = await api('/api/class', { name: $('#ncname').value, pin: $('#ncpin').value });
      Object.assign(teacher, { code: c.code, pin: $('#ncpin').value, name: c.name });
      state.progress.classCode = c.code; saveProgress();
      renderBooks();
    } catch (err) { tres.textContent = `❌ ${err.message}`; }
  };
  if ($('#openclass')) $('#openclass').onsubmit = async (e) => {
    e.preventDefault();
    const code = $('#occode').value.trim().toUpperCase(), pin = $('#ocpin').value;
    try {
      await api(`/api/lib/${encodeURIComponent(code)}/auth`, {}, pin);
      const info = await (await fetch(`/api/class/${code}`)).json();
      Object.assign(teacher, { code, pin, name: info.name });
      renderBooks();
    } catch (err) { tres.textContent = `❌ ${err.message}`; }
  };
  if (teacher.code) {
    const info = cls?.code === teacher.code ? cls : { ...(await (await fetch(`/api/class/${teacher.code}`)).json()),
      ...(await (await fetch(`/api/library?class=${teacher.code}`)).json()).class };
    $('#tmode').value = info.mode || 'add';
    $('#tmode').onchange = async (e) => { try { await api(`/api/lib/${teacher.code}/mode`, { mode: e.target.value }, teacher.pin); tres.textContent = '✅ Saved.'; renderBooks(); } catch (err) { tres.textContent = `❌ ${err.message}`; } };
    $('#tup').onchange = async (e) => { await uploadFiles(teacher.code, [...e.target.files], teacher.pin, tres); setTimeout(renderBooks, 800); };
    $('#tlogout').onclick = () => { Object.assign(teacher, { code: '', pin: '', name: '' }); renderBooks(); };
    if (!teacherCls) {
      $('#tbooks').innerHTML = bookList(info.books || [], { target: teacher.code, manage: true });
      $('#tbooks').querySelectorAll('.del').forEach((b) => (b.onclick = async () => {
        if (!confirm(`Delete “${b.dataset.file}”?`)) return;
        await api(`/api/lib/${teacher.code}/delete`, { file: b.dataset.file }, teacher.pin); renderBooks();
      }));
    }
  }

  // refresh while books are being indexed
  if (lib.default.indexing || cls?.indexing) {
    const tick = () => {
      if (state.view !== 'books') return;
      // don't disturb someone typing or reading a streaming answer
      if (bookSession.busy || document.activeElement?.matches('input, select')) { libTimer = setTimeout(tick, 2500); return; }
      refreshLibrary();
    };
    libTimer = setTimeout(tick, 2500);
  }
}

async function refreshLibrary() {
  // re-render only the library card so the chat and inputs are not reset
  const keepChat = $('#bookchat')?.innerHTML;
  const open = $('#teacherbox')?.open;
  await renderBooks();
  if (keepChat && $('#bookchat')) $('#bookchat').innerHTML = keepChat;
  if (open && $('#teacherbox')) $('#teacherbox').open = true;
}

// ---------- routing ----------
function go(view) {
  if (!state.profile) return renderProfile();
  state.view = view;
  if (view === 'home') renderHome();
  else if (view === 'practice') state.s ? renderPractice() : startPractice('mix');
  else if (view === 'settings') renderSettings();
  else if (view === 'books') renderBooks();
  window.scrollTo(0, 0);
}
document.querySelectorAll('.nav button').forEach((b) => (b.onclick = () => go(b.dataset.view)));

async function checkLLM() {
  try {
    const r = await fetch('/api/health');
    state.llmOk = (await r.json()).ok;
  } catch { state.llmOk = false; }
  if ($('.hero')) renderHome();
}

(async function init() {
  if (state.profile) await loadProgress();
  go('home');
  checkLLM();
  if ('serviceWorker' in navigator && window.isSecureContext) navigator.serviceWorker.register('/sw.js').catch(() => {});
})();
