import { api, ApiError } from './api.js';
import { t, getLang } from './i18n.js';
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
  const d = await api('teacher/overview?lang=' + getLang());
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
    ${d.mistakes.length ? `<section class="card" style="margin-top:1rem"><h3>${t('classMistakes')}</h3><ul class="plain">${d.mistakes.map((m) => `<li>${esc(m.text || m.wrong_id)} <span class="muted small">×${m.n} · ${m.kids} ${t('pupils')}</span></li>`).join('')}</ul></section>` : ''}
    <section class="card stack" style="margin-top:1rem"><h3>${t('assignTitle')}</h3>
      ${d.assignments.length ? `<ul class="plain">${d.assignments.map((a) => `<li class="row"><span class="grow"><b>${esc(a.title)}</b> <span class="muted small">×${a.count}${a.due ? ' · ' + new Date(a.due * 1000).toLocaleDateString() : ''} · ${t('finishedOf', { a: a.finished, b: a.students })}</span></span><button class="btn small-btn danger" data-unas="${a.id}">✕</button></li>`).join('')}</ul>` : ''}
      <form id="asf" class="stack"><h4>${t('assignNew')}</h4>
        <div class="grid2"><label>${t('topicSel')}<select id="atpl">${d.catalog.map((c) => `<option value="${c.tpl}" data-lv="${c.levels.join(',')}">${t(c.category)} — ${esc(c.title)}</option>`).concat(d.custom.map((c) => `<option value="custom:${c.id}" data-lv="2">★ ${esc(c.title)}</option>`)).join('')}</select></label>
        <label>${t('levelL')}<select id="alv"></select></label></div>
        <div class="grid2"><label>${t('countL')}<input id="acount" type="number" min="1" max="20" value="3"/></label>
        <label>${t('dueDays')}<input id="adue" type="number" min="0" max="120"/></label></div>
        <p id="asm" class="small err-text"></p><button class="btn primary">${t('assignBtn')}</button></form></section>
    <section class="card stack" style="margin-top:1rem"><h3>${t('myProblems')}</h3>
      ${d.custom.length ? `<ul class="plain">${d.custom.map((c) => `<li class="row"><span class="grow"><b>${esc(c.title)}</b> <span class="muted small">${esc(c.question).slice(0, 60)} → ${c.answer} ${esc(c.unit || '')}</span></span><button class="btn small-btn" data-ced="${c.id}">${t('edit')}</button> <button class="btn small-btn danger" data-cdel="${c.id}">✕</button></li>`).join('')}</ul>` : ''}
      <form id="cpf" class="stack"><h4 id="cph">${t('newProblem')}</h4><input type="hidden" id="cid"/>
        <label>${t('pTitle')}<input id="ct" maxlength="120" required/></label>
        <label>${t('pContext')}<textarea id="cc" rows="3" maxlength="1500"></textarea></label>
        <label>${t('pQuestion')}<textarea id="cq" rows="2" maxlength="600" required></textarea></label>
        <div class="grid2"><label>${t('pAnswer')}<input id="ca" inputmode="decimal" required/></label><label>${t('pUnit')}<input id="cu" maxlength="20"/></label></div>
        <label>${t('pHint')}<input id="ch" maxlength="300"/></label>
        <label>${t('pSolution')}<textarea id="cs" rows="2" maxlength="800"></textarea></label>
        <label>${t('topicSel')}<select id="ccat">${CATS.map((c) => `<option value="${c}">${t(c)}</option>`).join('')}</select></label>
        <p id="cpm" class="small err-text"></p><button class="btn primary">${t('save')}</button></form></section>
    <section class="card stack" style="margin-top:1rem"><h3>${t('changeTeacherPin')}</h3>
      <form class="row" id="tp"><input id="np" type="password" inputmode="numeric" maxlength="8" pattern="\\d{4,8}" placeholder="${esc(t('newPin'))}" required/><button class="btn">${t('save')}</button></form></section>
    ${d.ratings.length ? `<section class="card" style="margin-top:1rem"><h3>${t('tutorFeedback')}</h3><p>👍 ${d.ratings.reduce((a, r) => a + (r.up || 0), 0)} · 👎 ${d.ratings.reduce((a, r) => a + (r.down || 0), 0)}</p></section>` : ''}
    <p class="small center"><a href="#/books">📚 ${t('books')}</a></p>`;
  const fillLv = () => { const o = $('#atpl').selectedOptions[0]; $('#alv').innerHTML = o.dataset.lv.split(',').map((l) => `<option>${l}</option>`).join(''); $('#acount').disabled = o.value.startsWith('custom:'); };
  $('#atpl').onchange = fillLv; fillLv();
  $('#asf').onsubmit = async (e) => {
    e.preventDefault();
    try { await api('teacher/assign', { tpl: $('#atpl').value, level: Number($('#alv').value), count: Number($('#acount').value), due_days: $('#adue').value }); renderTeacher(app); }
    catch (err) { $('#asm').textContent = err.message; }
  };
  $$('[data-unas]').forEach((b) => (b.onclick = async () => { await api('teacher/unassign', { id: Number(b.dataset.unas) }); renderTeacher(app); }));
  $('#cpf').onsubmit = async (e) => {
    e.preventDefault();
    try {
      await api('teacher/custom_save', { id: $('#cid').value || undefined, title: $('#ct').value, context: $('#cc').value, question: $('#cq').value, answer: $('#ca').value, unit: $('#cu').value, hint: $('#ch').value, solution: $('#cs').value, category: $('#ccat').value });
      renderTeacher(app);
    } catch (err) { $('#cpm').textContent = err.message; }
  };
  $$('[data-ced]').forEach((b) => (b.onclick = () => {
    const c = d.custom.find((x) => x.id === Number(b.dataset.ced));
    $('#cid').value = c.id; $('#ct').value = c.title; $('#cc').value = c.context; $('#cq').value = c.question; $('#ca').value = c.answer; $('#cu').value = c.unit || '';
    $('#ch').value = c.hint || ''; $('#cs').value = c.solution || ''; $('#ccat').value = c.category; $('#cph').scrollIntoView();
  }));
  $$('[data-cdel]').forEach((b) => (b.onclick = async () => { if (confirm(t('confirmDel'))) { await api('teacher/custom_delete', { id: Number(b.dataset.cdel) }); renderTeacher(app); } }));
  $('#out').onclick = async () => { await api('logout', {}); await app.refresh(); goto('#/'); };
  $$('[data-pin]').forEach((b) => (b.onclick = async () => {
    const pin = prompt(t('newPin') + ' (' + t('resetPin') + ')'); if (pin === null) return;
    try { await api('teacher/reset_pin', { id: Number(b.dataset.pin), pin }); alert(t('saved')); } catch (e) { alert(e.message); }
  }));
  $$('[data-del]').forEach((b) => (b.onclick = async () => { if (confirm(t('confirmDel'))) { await api('teacher/delete_student', { id: Number(b.dataset.del) }); renderTeacher(app); } }));
  $('#tp').onsubmit = async (e) => { e.preventDefault(); try { await api('teacher/set_pin', { pin: $('#np').value }); $('#np').value = ''; alert(t('saved')); } catch (err) { alert(err.message); } };
}
