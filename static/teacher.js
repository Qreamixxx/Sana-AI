import { api, ApiError } from './api.js';
import { t } from './i18n.js';
import { $, $$, esc, main, ago, pct, band, CATS, CAT_ICON, goto } from './ui.js';

export function renderTeacherLogin(app) {
  main().innerHTML = `
    <div class="grid2 narrow-wide">
      <section class="card stack"><h2>${t('teacherArea')}</h2>
        <form id="lf" class="stack">
          <label>${t('classCode')}<input id="code" maxlength="8" required style="text-transform:uppercase" autocomplete="off"/></label>
          <label>${t('teacherPin')}<input id="pin" type="password" inputmode="numeric" maxlength="8" required/></label>
          <p id="m1" class="small err-text"></p><button class="btn primary">${t('login')}</button></form></section>
      <section class="card stack"><h2>${t('createClass')}</h2>
        <form id="cf" class="stack">
          <label>${t('className')}<input id="cn" maxlength="60" required/></label>
          <label>${t('teacherPin')}<input id="cp" type="password" inputmode="numeric" maxlength="8" pattern="\\d{4,8}" required/></label>
          <p id="m2" class="small err-text"></p><button class="btn primary">${t('createClass')}</button></form></section>
    </div><p class="center small"><a href="#/">← ${t('back')}</a></p>`;
  const go = (path, body, msg) => async (e) => {
    e.preventDefault();
    try { await api(path, body()); await app.refresh(); goto('#/teacher'); }
    catch (err) { $(msg).textContent = err.data?.locked ? t('locked', { n: Math.ceil(err.data.locked / 60) }) : err.message; }
  };
  $('#lf').onsubmit = go('teacher/login', () => ({ code: $('#code').value, pin: $('#pin').value }), '#m1');
  $('#cf').onsubmit = go('teacher/create', () => ({ name: $('#cn').value, pin: $('#cp').value }), '#m2');
}

export async function renderTeacher(app) {
  const d = await api('teacher/overview');
  main().innerHTML = `
    <section class="card"><div class="row"><h1 class="grow">${esc(d.class.name)}</h1><button class="btn" id="out">${t('logout')}</button></div>
      <p>${t('shareCode')} <span class="code-big">${esc(d.class.code)}</span></p></section>
    <section class="card" style="margin-top:1rem"><div class="tablewrap">${d.students.length ? `<table class="tbl">
      <tr><th>${t('student')}</th><th>${t('done')}</th><th>${t('accuracy')}</th><th>${t('skills')}</th><th>${t('slips')}</th><th>${t('lastSeen')}</th><th>${t('actions')}</th></tr>
      ${d.students.map((s) => `<tr>
        <td><b>${esc(s.name)}</b>${s.exams.length ? `<div class="small muted">📝 ${s.exams.map((e) => band(e.theta)).join(', ')}</div>` : ''}</td>
        <td>${s.n || 0}</td><td>${s.n ? Math.round(100 * (s.ok || 0) / s.n) + '%' : '–'}</td>
        <td>${CATS.map((c) => `<div class="mini" title="${t(c)}">${CAT_ICON[c]}<span class="bar"><i style="width:${pct(s.skill[c] ?? 0)}%"></i></span></div>`).join('')}</td>
        <td class="small">${s.misconceptions.map((m) => `<div>${esc(m.text)} ×${m.n}</div>`).join('') || '–'}</td>
        <td class="small">${ago(s.last_seen, t)}</td>
        <td class="nowrap"><button class="btn small-btn" data-pin="${s.id}">${t('resetPin')}</button>
          <a class="btn small-btn" href="/api/teacher/export?id=${s.id}">${t('exportData')}</a>
          <button class="btn small-btn danger" data-del="${s.id}">✕</button></td></tr>`).join('')}</table>` : `<p class="muted">${t('noStudents')}</p>`}</div></section>
    <section class="card stack" style="margin-top:1rem"><h3>${t('changeTeacherPin')}</h3>
      <form class="row" id="tp"><input id="np" type="password" inputmode="numeric" maxlength="8" pattern="\\d{4,8}" placeholder="${esc(t('newPin'))}" required/><button class="btn">${t('save')}</button></form></section>
    ${d.ratings.length ? `<section class="card" style="margin-top:1rem"><h3>${t('tutorFeedback')}</h3><p>👍 ${d.ratings.reduce((a, r) => a + (r.up || 0), 0)} · 👎 ${d.ratings.reduce((a, r) => a + (r.down || 0), 0)}</p></section>` : ''}
    <p class="small center"><a href="#/books">📚 ${t('books')}</a></p>`;
  $('#out').onclick = async () => { await api('logout', {}); await app.refresh(); goto('#/'); };
  $$('[data-pin]').forEach((b) => (b.onclick = async () => {
    const pin = prompt(t('newPin') + ' (' + t('resetPin') + ')'); if (pin === null) return;
    try { await api('teacher/reset_pin', { id: Number(b.dataset.pin), pin }); alert(t('saved')); } catch (e) { alert(e.message); }
  }));
  $$('[data-del]').forEach((b) => (b.onclick = async () => { if (confirm(t('confirmDel'))) { await api('teacher/delete_student', { id: Number(b.dataset.del) }); renderTeacher(app); } }));
  $('#tp').onsubmit = async (e) => { e.preventDefault(); try { await api('teacher/set_pin', { pin: $('#np').value }); $('#np').value = ''; alert(t('saved')); } catch (err) { alert(err.message); } };
}
