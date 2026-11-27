import { api, ApiError, sseTutor } from './api.js';
import { t, getLang } from './i18n.js';
import { $, $$, esc, main } from './ui.js';

let S = null;   // current problem state
let abort = null;

export async function renderPractice(app) {
  if (abort) abort.abort();
  S = null;
  main().innerHTML = `
    <div class="practice">
      <section class="card" id="prob"><p class="muted">${t('loading')}</p></section>
      <aside class="card tutor"><h3>🤖 ${t('tutorTitle')} <span class="dot" id="aidot"></span></h3>
        <div class="chat" id="chat"></div>
        <form class="chat-input" id="cf"><input id="q" maxlength="400" placeholder="${esc(t('askTutor'))}" autocomplete="off"/><button class="btn primary" id="send">${t('send')}</button></form>
        <p class="small muted disclaimer">⚠ ${t('aiDisclaimer')}</p>
        <div class="row tutor-tools"><button type="button" class="btn small-btn ghost" id="rep">🚩 ${t('reportText')}</button><button type="button" class="btn small-btn ghost" id="proj">🖥 ${t('projector')}</button></div>
      </aside>
    </div>`;
  addBubble('ai', t('tutorIntro'));
  $('#proj').onclick = () => document.body.classList.toggle('proj');
  $('#rep').onclick = async () => {
    if (!S) return;
    const note = prompt(t('reportAsk'));
    if (note === null) return;
    try { await api('tutor/rate', { rating: -1, token: S.token, note: 'REPORT ' + getLang() + ': ' + note.slice(0, 250) }); alert(t('reportSent')); } catch (e) { alert(e.message); }
  };
  $('#cf').onsubmit = (e) => { e.preventDefault(); const q = $('#q').value.trim(); if (q && S) { $('#q').value = ''; ask('ask', q); } };
  await next(app);
}

async function next(app) {
  const body = { lang: getLang() };
  if (app.assignment) { body.assignment_id = app.assignment; app.assignment = null; }
  else if (app.pick) { body.tpl = app.pick.tpl; body.level = app.pick.level; }
  else if (app.focus) { body.category = app.focus; }
  try {
    const r = await api('practice/next', body);
    S = { token: r.token, k: 0, n: r.n_items, items: { 0: r.problem }, done: {}, review: r.review, hints: 0, t0: Date.now(), history: [] };
    paint();
  } catch (e) {
    $('#prob').innerHTML = `<p class="err-text">${esc(e.message)}</p>`;
  }
  window.__app = app;
}

function paint() {
  const p = S.items[S.k];
  const d = S.done[S.k];
  const unitTabs = S.n > 1 ? `<span class="tag">${t('unitPart', { a: S.k + 1, b: S.n })}</span>` : '';
  const choice = p.answer_type === 'choice';
  $('#prob').innerHTML = `
    <div class="meta"><span class="tag">${t(p.category)}</span><span class="tag level">L${p.level}</span>${S.review ? `<span class="tag review">🔁 ${t('reviewTag')}</span>` : ''}${unitTabs}</div>
    ${S.review && S.k === 0 && !d ? `<p class="small muted">${t('reviewNote')}</p>` : ''}
    <h2>${esc(p.title)}</h2>
    <div class="context">${esc(p.context)}</div>
    ${p.visual ? `<div class="visual">${p.visual}</div>` : ''}
    <div class="question">${esc(p.question)}</div>
    <form id="af">
      ${choice ? `<p class="small muted">${t('pickOne')}</p><div class="choices">${p.options.map((o, i) => `<button type="button" class="btn choice" data-i="${i}" ${d ? 'disabled' : ''}>${esc(o)}</button>`).join('')}</div>`
        : `<div class="answer-row"><input id="ans" inputmode="decimal" autocomplete="off" placeholder="${esc(t('yourAnswer'))}" ${d ? 'disabled' : ''}/>${p.unit ? `<span class="unit">${esc(p.unit)}</span>` : ''}<button class="btn primary" ${d ? 'disabled' : ''}>${t('check')}</button></div>`}
    </form>
    <div class="feedback" id="fb" aria-live="polite"></div>
    <div id="hintbox"></div>
    <div class="actions">
      <button class="btn" id="hint" ${d ? 'disabled' : ''}>💡 ${t('hint')}</button>
      <button class="btn ghost" id="giveup" ${d ? 'disabled' : ''}>${t('showSolution')}</button>
      <span class="spacer"></span>
      <button class="btn primary hidden" id="nextbtn"></button>
    </div>
    <div id="solution"></div>`;
  S.t0 = Date.now();
  if (choice) $$('.choice').forEach((b) => (b.onclick = () => submit(b.dataset.i)));
  $('#af').onsubmit = (e) => { e.preventDefault(); if (!choice) submit($('#ans').value); };
  $('#hint').onclick = instantHint;
  $('#giveup').onclick = giveUp;
  if ($('#ans')) $('#ans').focus();
}

function finishItem(res) {
  S.done[S.k] = true;
  $$('#af input, #af button, #hint, #giveup').forEach((el) => (el.disabled = true));
  const sol = $('#solution');
  sol.innerHTML = `<div class="steps"><details open><summary>${t('solution')}</summary><p class="small"><b>${esc(t('answerWas', { a: res.answer }))}</b></p><ol>${(res.steps || []).map((s) => `<li>${esc(s)}</li>`).join('')}</ol></details></div>`;
  const nb = $('#nextbtn');
  nb.classList.remove('hidden');
  const more = S.k + 1 < S.n;
  nb.textContent = more ? t('nextQ') : t('next');
  nb.onclick = more ? loadItem : () => next(window.__app);
  nb.focus();
}

async function loadItem() {
  const k = S.k + 1;
  if (!S.items[k]) { const r = await api('practice/item', { token: S.token, k }); S.items[k] = r.problem; }
  S.k = k;
  $('#chat').querySelectorAll('.bubble').forEach(() => {});
  paint();
}

async function submit(raw) {
  const fb = $('#fb');
  fb.className = 'feedback';
  try {
    const r = await api('practice/submit', { token: S.token, k: S.k, answer: String(raw), ms: Date.now() - S.t0 });
    if (!r.valid) { fb.className = 'feedback warn'; fb.textContent = t('typeNumber'); return; }
    const p = S.items[S.k];
    if (r.correct) {
      fb.className = 'feedback ok'; fb.textContent = t('correct');
      if (p.answer_type === 'choice') $$('.choice')[Number(raw)]?.classList.add('right');
    } else if (r.done) {
      fb.className = 'feedback bad'; fb.textContent = t('wrongChoice', { a: r.answer });
      $$('.choice')[Number(raw)]?.classList.add('wrong');
    } else {
      fb.className = 'feedback bad'; fb.textContent = t('notYet');
      if (r.misconception) { const m = document.createElement('div'); m.className = 'small'; m.textContent = r.misconception; fb.appendChild(m); }
      $('#ans').select();
    }
    if (r.done) finishItem(r);
  } catch (e) { fb.className = 'feedback warn'; fb.textContent = e.message; }
}

async function giveUp() {
  try { finishItem(await api('practice/giveup', { token: S.token, k: S.k })); } catch (e) { $('#fb').textContent = e.message; }
}

async function instantHint() {
  const r = await api('practice/hint', { token: S.token, k: S.k });
  S.hints++;
  const box = $('#hintbox');
  box.innerHTML = `<div class="hintbox">💡 ${esc(r.hint)} <button class="btn small-btn" id="aihelp">${t('moreHelp')}</button></div>`;
  $('#aihelp').onclick = () => ask('hint', '');
}

// ---------- tutor ----------
function addBubble(role, text = '') {
  const b = document.createElement('div');
  b.className = 'bubble ' + role;
  b.textContent = text;
  $('#chat').appendChild(b);
  $('#chat').scrollTop = 1e9;
  return b;
}

async function ask(mode, question) {
  if (!S || S.busy) return;
  S.busy = true;
  $('#send').disabled = true;
  if (question) addBubble('user', question);
  const bubble = addBubble('ai typing');
  let text = '', sources = [];
  abort = new AbortController();
  try {
    await sseTutor({ token: S.token, k: S.k, mode, question, history: S.history.slice(-6), lang: getLang() }, (ev) => {
      if (ev.t) { text += ev.t; bubble.textContent = text; }
      if (ev.replace) { text = ev.replace; bubble.textContent = text; }
      if (ev.error) { bubble.classList.add('err'); bubble.textContent = ev.error; text = ''; }
      if (ev.sources) sources = ev.sources;
      $('#chat').scrollTop = 1e9;
    }, abort.signal);
  } catch (e) {
    bubble.classList.add('err'); bubble.textContent = e.message; text = '';
  }
  bubble.classList.remove('typing');
  if (text) {
    S.history.push({ role: 'user', content: question || t('hint') }, { role: 'assistant', content: text });
    const row = document.createElement('div');
    row.className = 'sources';
    row.innerHTML = (sources.length ? `${t('sources')} ` + sources.map((s) => `<a target="_blank" rel="noopener" href="/api/books/file?lib=${s.lib === 'default' ? 'default' : 'class'}&name=${encodeURIComponent(s.file)}#page=${s.page}">${esc(s.book)}, ${t('page')} ${s.page}</a>`).join('') : '') +
      `<span class="spacer"></span><button class="btn small-btn ghost" data-r="1" title="${esc(t('rateUp'))}">👍</button><button class="btn small-btn ghost" data-r="-1" title="${esc(t('rateDown'))}">👎</button>`;
    $('#chat').appendChild(row);
    row.querySelectorAll('[data-r]').forEach((b) => (b.onclick = async () => { await api('tutor/rate', { rating: Number(b.dataset.r), token: S.token }); row.querySelectorAll('[data-r]').forEach((x) => (x.disabled = true)); }));
    $('#chat').scrollTop = 1e9;
  } else if (!bubble.classList.contains('err')) bubble.remove();
  S.busy = false;
  $('#send').disabled = false;
}
