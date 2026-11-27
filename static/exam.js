import { api } from './api.js';
import { t, getLang } from './i18n.js';
import { $, $$, esc, main, fmtMinutes, CAT_ICON } from './ui.js';

let E = null, timer = null;

export async function renderExam(app) {
  clearInterval(timer);
  main().innerHTML = `
    <section class="card narrow stack center">
      <h1>📝 ${t('examTitle')}</h1>
      <p class="muted">${t('examIntro')}</p>
      <button class="btn primary big" id="go">${t('examStart')}</button>
    </section>`;
  $('#go').onclick = async () => {
    $('#go').disabled = true;
    const r = await api('exam/start', { lang: getLang() });
    E = { ...r, i: 0, skew: Date.now() / 1000 - r.now, answers: {}, busy: false };
    E.items.forEach((it, i) => { if (it.answered) E.answers[i] = '✓'; });
    run();
  };
}

function remaining() { return E.ends - (Date.now() / 1000 - E.skew); }

function run() {
  paint();
  clearInterval(timer);
  timer = setInterval(() => {
    const r = remaining();
    const el = $('#clock');
    if (el) { el.textContent = fmtMinutes(r); el.classList.toggle('err-text', r < 120); }
    if (r <= 0) { clearInterval(timer); alert(t('examTimeUp')); finish(true); }
  }, 1000);
}

function paint() {
  const it = E.items[E.i], p = it.problem, saved = E.answers[E.i] !== undefined;
  const choice = p.answer_type === 'choice';
  main().innerHTML = `
    <section class="card">
      <div class="row"><b>${E.i + 1}/${E.items.length}</b><span class="spacer"></span><span class="tag">⏱ <span id="clock">${fmtMinutes(remaining())}</span></span></div>
      <div class="dots">${E.items.map((x, i) => `<button class="qdot ${i === E.i ? 'cur' : ''} ${E.answers[i] !== undefined ? 'done' : ''}" data-i="${i}" aria-label="${i + 1}">${i + 1}</button>`).join('')}</div>
      <hr/>
      ${E.items.length && it.problem.n_items > 1 ? `<span class="tag">${t('unitPart', { a: it.k + 1, b: it.problem.n_items })}</span>` : ''}
      <h2>${esc(p.title)}</h2>
      <div class="context">${esc(p.context)}</div>
      ${p.visual ? `<div class="visual">${p.visual}</div>` : ''}
      <div class="question">${esc(p.question)}</div>
      <form id="af">
        ${choice ? `<div class="choices">${p.options.map((o, i) => `<label class="btn choice optrow"><input type="radio" name="opt" value="${i}" ${saved ? 'disabled' : ''}/> ${esc(o)}</label>`).join('')}</div>`
          : `<div class="answer-row"><input id="ans" inputmode="decimal" autocomplete="off" placeholder="${esc(t('yourAnswer'))}" ${saved ? 'disabled' : ''}/>${p.unit ? `<span class="unit">${esc(p.unit)}</span>` : ''}</div>`}
        <div class="row" style="margin-top:.8rem"><button class="btn primary" ${saved ? 'disabled' : ''}>${saved ? t('examSaved') : t('save')}</button><span class="small muted" id="emsg"></span></div>
      </form>
      <hr/>
      <div class="row"><button class="btn" id="prev" ${E.i === 0 ? 'disabled' : ''}>←</button><button class="btn" id="nxt" ${E.i === E.items.length - 1 ? 'disabled' : ''}>→</button><span class="spacer"></span><button class="btn danger" id="fin">${t('examFinish')}</button></div>
    </section>`;
  $$(".qdot").forEach((b) => (b.onclick = () => { E.i = Number(b.dataset.i); paint(); }));
  $('#prev').onclick = () => { E.i--; paint(); };
  $('#nxt').onclick = () => { E.i++; paint(); };
  $('#fin').onclick = () => { if (confirm(t('examConfirm'))) finish(false); };
  $('#af').onsubmit = async (e) => {
    e.preventDefault();
    const raw = choice ? ($('input[name=opt]:checked')?.value ?? '') : $('#ans').value;
    if (raw === '') return;
    try {
      const r = await api('practice/submit', { token: it.token, k: it.k, answer: raw });
      if (r.closed) return finish(true);
      if (!r.valid) { $('#emsg').textContent = t('typeNumber'); return; }
      E.answers[E.i] = raw;
      if (E.i < E.items.length - 1) E.i++;
      paint();
    } catch (err) { $('#emsg').textContent = err.message; }
  };
}

async function finish() {
  clearInterval(timer);
  const r = await api('exam/finish', { exam_id: E.exam_id });
  const correct = r.items.filter((x) => x.ok).length;
  main().innerHTML = `
    <section class="card center">
      <h1>${t('examTitle')}</h1>
      <div class="level-badge" style="display:inline-flex"><span class="small muted">${t('resultLevel')}</span><strong>${r.band}</strong><span class="small muted">${t('of6')}</span></div>
      <p>${t('score')}: <b>${correct}/${r.items.length}</b> (${Math.round(r.score * 100)}%)</p>
      <p class="small muted">${t('levelNote')}</p>
    </section>
    <section class="card" style="margin-top:1rem"><div class="tablewrap"><table class="tbl">
      <tr><th></th><th>#</th><th>${t('yourGiven')}</th><th>${t('answerWas', { a: '' }).replace(/:\s*$/, '')}</th></tr>
      ${r.items.map((x, i) => `<tr class="${x.ok ? 'okrow' : 'badrow'}"><td>${x.ok ? '✅' : '❌'}</td><td>${CAT_ICON[x.category]} ${i + 1}<div class="small muted">${esc(x.question)}</div></td><td>${x.answered ? esc(x.given) : `<i>${t('blank')}</i>`}</td><td>${esc(x.answer)}</td></tr>`).join('')}
    </table></div></section>`;
  E = null;
}
