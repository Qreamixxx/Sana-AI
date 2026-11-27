import { api, ApiError } from './api.js';
import { t, LANGS, getLang, setLang } from './i18n.js';
import { $, $$, esc, main, pct, band, CATS, CAT_ICON, goto, trendChart } from './ui.js';

export async function renderHome(app) {
  main().innerHTML = `<p class="muted center">${t('loading')}</p>`;
  const [prog, st] = await Promise.all([api('progress?lang=' + getLang()), fetch('/api/state').then((r) => r.json())]);
  const me = app.me;
  const total = prog.by_category.reduce((s, c) => s + c.n, 0), ok = prog.by_category.reduce((s, c) => s + (c.ok || 0), 0);
  const thetas = CATS.map((c) => prog.skill[c]?.theta ?? 0);
  const used = CATS.some((c) => (prog.skill[c]?.n ?? 0) > 0);
  const avg = thetas.reduce((a, b) => a + b, 0) / thetas.length;
  const cat = (c) => prog.by_category.find((x) => x.category === c);
  main().innerHTML = `
    <section class="hero card">
      <div>
        <h1>${t('hi', { name: esc(me.name) })}</h1>
        <p class="muted">${total ? `${t('correctOf', { a: ok, b: total })}` : ''}</p>
        <div class="row">
          <button class="btn primary big" data-go="practice">${t('adaptive')}</button>
          ${prog.due_reviews ? `<button class="btn big" data-go="practice">${t('reviewDue', { n: prog.due_reviews })}</button>` : ''}
          <button class="btn big" data-go="exam">📝 ${t('exam')}</button>
        </div>
      </div>
      ${used ? `<div class="level-badge" title="${esc(t('levelNote'))}"><span class="small muted">${t('estLevel')}</span><strong>${band(avg)}</strong><span class="small muted">${t('of6')}</span></div>` : ''}
    </section>
    <section class="stats">
      <div class="card stat"><span class="small muted">${t('todayL')}</span><strong>${prog.today.n}<span class="muted"> / ${GOAL}</span></strong>
        <div class="bar"><i style="width:${Math.min(100, Math.round(prog.today.n / GOAL * 100))}%"></i></div><span class="small muted">${prog.today.n >= GOAL ? '🎉 ' + t('goalDone') : t('goalL')}</span></div>
      <div class="card stat"><span class="small muted">${t('accuracyL')}</span><strong>${total ? Math.round(ok / total * 100) : '–'}${total ? '<span class="muted">%</span>' : ''}</strong><span class="small muted">${t('correctOf', { a: ok, b: total })}</span></div>
      <div class="card stat"><span class="small muted">${t('last7')}</span><div class="week">${weekBars(prog.week)}</div></div>
    </section>
    <section class="card trend"><h3>📝 ${t('examTrend')}</h3>
      ${(prog.exam_trend || []).some((w) => w.avg != null)
        ? trendChart([{ name: t('you'), vals: prog.exam_trend.map((w) => w.avg), cls: 'me' }].concat(prog.class_exam_trend && prog.class_exam_trend.some((w) => w.avg != null) ? [{ name: t('classAvg'), vals: prog.class_exam_trend.map((w) => w.avg), cls: 'cls' }] : []), prog.exam_trend.map((w) => w.start), getLang())
        : `<p class="muted">${t('noExamsYet')}</p><button class="btn" data-go="exam">📝 ${t('exam')}</button>`}
    </section>
    ${(prog.assignments || []).length ? `<h2 class="section-title">${t('assigned')}</h2><section class="card"><ul class="plain assign-list">${prog.assignments.map((a) => `<li class="row"><span class="grow"><b>${esc(a.title)}</b> <span class="muted small">${a.done}/${a.count}${a.due ? ' · ' + (a.due * 1000 < Date.now() && a.done < a.count ? `<span class="err-text">${t('overdue')}</span>` : t('dueIn', { d: new Date(a.due * 1000).toLocaleDateString() })) : ''}</span></span>${a.done >= a.count ? '✅' : `<button class="btn small-btn primary" data-as="${a.id}">${t('start2')}</button>`}</li>`).join('')}</ul></section>` : ''}
    <h2 class="section-title">${t('areas')}</h2>
    <section class="grid">${CATS.map((c) => {
      const sk = prog.skill[c] || { theta: 0, n: 0 }, k = cat(c);
      return `<button class="card cat cat-${c}" data-cat="${c}">
        <div class="cat-head"><span class="cat-icon">${CAT_ICON[c]}</span>${sk.n ? `<span class="lvl">${band(sk.theta)}/6</span>` : ''}</div>
        <h3>${t(c)}</h3><p class="muted small">${t(c + 'B')}</p>
        <div class="bar"><i style="width:${sk.n ? pct(sk.theta) : 0}%"></i></div>
        <p class="small muted">${k ? t('correctOf', { a: k.ok || 0, b: k.n }) : t('notStarted')}</p></button>`;
    }).join('')}</section>
    <section class="card hidden" id="topics"></section>
    ${prog.misconceptions.length ? `<h2 class="section-title">${t('weakSpots')}</h2><section class="card"><ul class="plain">${prog.misconceptions.map((m) => `<li>${esc(m.text)} <span class="muted small">×${m.n}</span></li>`).join('')}</ul></section>` : ''}
    ${prog.exams.length ? `<h2 class="section-title">${t('pastExams')}</h2><section class="card"><ul class="plain">${prog.exams.map((e) => `<li>${new Date(e.finished * 1000).toLocaleDateString()} — ${t('resultLevel')}: <b>${band(e.theta)}</b>/6 · ${t('score')}: ${Math.round(e.score * 100)}%</li>`).join('')}</ul></section>` : ''}`;
  $$('[data-go]').forEach((b) => (b.onclick = () => { app.focus = null; app.pick = null; location.hash = '#/' + b.dataset.go; }));
  $$('[data-as]').forEach((b) => (b.onclick = () => { app.assignment = Number(b.dataset.as); app.focus = null; location.hash = '#/practice'; }));
  const box = $('#topics'), byTpl = Object.fromEntries((prog.by_template || []).map((x) => [x.tpl, x]));
  $$('[data-cat]').forEach((b) => (b.onclick = () => {
    const c = b.dataset.cat;
    if (box.dataset.open === c && !box.classList.contains('hidden')) { box.classList.add('hidden'); return; }
    box.dataset.open = c; box.classList.remove('hidden');
    box.innerHTML = `<div class="row"><h3 class="grow">${CAT_ICON[c]} ${t(c)} — ${t('topicsL')}</h3><button class="btn primary" data-mix="${c}">${t('mixL')}</button></div>
      <div class="topics">${(prog.topics || []).filter((x) => x.category === c).map((x) => { const s = byTpl[x.tpl];
        return `<div class="topic"><div class="grow"><b>${esc(x.title)}</b><div class="small muted">${s ? t('correctOf', { a: s.ok || 0, b: s.n }) : t('notStarted')}</div></div>
        <div class="lvls">${x.levels.map((l) => `<button class="btn small-btn" data-tpl="${x.tpl}" data-lv="${l}" title="${esc(t('levelL'))} ${l}">${l}</button>`).join('')}</div></div>`; }).join('')}</div>`;
    $('[data-mix]', box).onclick = () => { app.focus = c; app.pick = null; location.hash = '#/practice'; };
    $$('[data-tpl]', box).forEach((x) => (x.onclick = () => { app.pick = { tpl: x.dataset.tpl, level: Number(x.dataset.lv) }; app.focus = null; location.hash = '#/practice'; }));
    box.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }));
}

const GOAL = 5;
function weekBars(rows) {
  const by = Object.fromEntries((rows || []).map((r) => [r.d, r]));
  const out = [];
  for (let i = 6; i >= 0; i--) {
    const d = new Date(); d.setDate(d.getDate() - i);
    const n = by[d.toLocaleDateString('sv')]?.n || 0;
    out.push(`<span class="wb" title="${n}"><i style="height:${Math.min(100, 12 + n * 14)}%;opacity:${n ? 1 : .25}"></i><em>${d.toLocaleDateString(getLang(), { weekday: 'narrow' })}</em></span>`);
  }
  return out.join('');
}

export function renderMe(app) {
  const me = app.me;
  main().innerHTML = `
    <section class="card narrow stack">
      <h2>${esc(me.name)}</h2>
      <p class="muted">${me.class ? `${t('myClass')}: <b>${esc(me.class.name)}</b>` : t('noClass')}</p>
      <label>${t('language')}<select id="lang">${Object.entries(LANGS).map(([k, v]) => `<option value="${k}" ${k === getLang() ? 'selected' : ''}>${v}</option>`).join('')}</select></label>
      <hr/>
      <h3>${t('setPin')}</h3>
      <form id="pf" class="stack">
        ${me.has_pin ? `<label>${t('currentPin')}<input id="old" type="password" inputmode="numeric" maxlength="8"/></label>` : ''}
        <label>${t('newPin')}<input id="new" type="password" inputmode="numeric" maxlength="8" pattern="\\d{4,8}"/></label>
        <p id="pmsg" class="small"></p>
        <div class="row"><button class="btn primary">${t('save')}</button>${me.has_pin ? `<button type="button" class="btn danger" id="rm">${t('removePin')}</button>` : ''}</div>
      </form>
      <hr/><button class="btn" id="out">${t('logout')}</button>
    </section>`;
  $('#lang').onchange = async (e) => { setLang(e.target.value); await api('student/lang', { lang: e.target.value }); await app.refresh(); renderMe(app); };
  const save = async (pin) => {
    try { await api('student/pin', { pin, old: $('#old')?.value }); await app.refresh(); renderMe(app); $('#pmsg').textContent = t('saved'); }
    catch (e) { $('#pmsg').textContent = e.message; $('#pmsg').className = 'small err-text'; }
  };
  $('#pf').onsubmit = (e) => { e.preventDefault(); save($('#new').value); };
  if ($('#rm')) $('#rm').onclick = () => save('');
  $('#out').onclick = async () => { await api('logout', {}); await app.refresh(); goto('#/'); };
}
