import { api, upload } from './api.js';
import { t } from './i18n.js';
import { $, $$, esc, main, goto } from './ui.js';

export function renderAdminLogin(app) {
  const setup = !app.admin_set;
  main().innerHTML = `
    <section class="card narrow stack"><h2>${t('adminArea')}</h2>
      ${setup && !app.local ? `<p class="muted">${t('adminSetupLocal')}</p>` : `
      <form id="af" class="stack"><label>${setup ? t('setAdminPw') : t('password')}<input id="pw" type="password" minlength="8" required autocomplete="${setup ? 'new-password' : 'current-password'}"/></label>
        <p id="m" class="small err-text"></p><button class="btn primary">${setup ? t('save') : t('login')}</button></form>`}
      <p class="small center"><a href="#/">← ${t('back')}</a></p></section>`;
  if ($('#af')) $('#af').onsubmit = async (e) => {
    e.preventDefault();
    try { await api(setup ? 'admin/setup' : 'admin/login', { password: $('#pw').value }); await app.refresh(); goto('#/admin'); }
    catch (err) { $('#m').textContent = err.data?.locked ? t('locked', { n: Math.ceil(err.data.locked / 60) }) : err.message; }
  };
}

export async function renderAdmin(app) {
  const [c, cls, stt, rep] = await Promise.all([api('admin/config'), api('admin/classes'), api('admin/status'), api('admin/reports')]);
  const cfg = c.config, ok = c.status.ok;
  main().innerHTML = `
    <section class="card stack"><div class="row"><h1 class="grow">${t('adminArea')}</h1><button class="btn" id="out">${t('logout')}</button></div>
      <p class="small">${t('phoneUrl')} <code>${esc(c.lan)}</code> · ${t('students')}: ${c.students}/${c.max_students} · ${t('queue')}: ${c.queue}</p></section>
    <section class="card stack" style="margin-top:1rem"><h2>${t('statusTitle')}</h2>
      <p class="small">${t('aiServers')}: ${stt.ai.servers.map((s) => `<span class="${s.ok ? 'ok-text' : 'err-text'}">● ${esc(s.url.replace('/v1', ''))}</span>`).join(' · ')} · ${t('queue')}: ${stt.ai.queue}/${stt.ai.max_queue}</p>
      <p class="small">💽 ${stt.disk.free_gb} GB ${t('freeDisk')} · DB ${stt.db_mb} MB · ${t('lastBackup')}: ${stt.backup.last ? new Date(stt.backup.last * 1000).toLocaleString() : '—'}${stt.backup.external_error ? ` · <span class="err-text">USB: ${esc(stt.backup.external_error)}</span>` : ''}</p>
      <form id="bdf" class="row"><input id="bdir" class="grow" placeholder="${esc(t('backupDir'))} (E:\\backup)" value="${esc(stt.backup.external_dir)}"/><button class="btn">${t('save')}</button></form>
      <p class="small"><a href="/api/admin/usage?days=30">⬇ ${t('usageCsv')}</a></p></section>
    <section class="card stack" style="margin-top:1rem"><h2>${t('aiServer')} <span class="${ok ? 'ok-text' : 'err-text'}">● ${ok ? t('connected') + (c.status.model ? ': ' + esc(c.status.model) : '') : t('notConnected')}</span></h2>
      ${!ok ? `<p class="small err-text">${esc(c.status.error || '')}</p>` : ''}
      <form id="cf" class="stack">
        <label>${t('llmUrl')}<input id="url" value="${esc(cfg.llm_url)}"/></label>
        <label>${t('extraUrls')}<textarea id="extra" rows="2">${esc((cfg.extra_urls || '').split(',').filter(Boolean).map((u) => u.replace('/v1', '')).join('\n'))}</textarea></label>
        <div class="grid2"><label>${t('model')}<select id="model"><option value="">${t('auto')}</option>${(c.status.models || []).map((m) => `<option ${m === cfg.model ? 'selected' : ''}>${esc(m)}</option>`).join('')}</select></label>
        <label>${t('embedModel')}<input id="emb" value="${esc(cfg.embed_model)}"/></label></div>
        <div class="grid2"><label>${t('ctxTokens')}<input id="ctx" type="number" min="1024" step="512" value="${cfg.ctx_tokens}"/></label>
        <label>${t('concurrent')}<input id="cc" type="number" min="1" max="8" value="${cfg.max_concurrent}"/></label></div>
        <label>${t('apiKey')} ${cfg.api_key ? '(••••)' : ''}<input id="key" type="password" autocomplete="off"/></label>
        <div class="row"><button class="btn primary">${t('save')}</button><button type="button" class="btn" id="scan">🔍 ${t('scan')}</button></div>
        <p class="small muted">${t('scanNote')}</p><div id="found" class="stack"></div></form></section>
    <section class="card" style="margin-top:1rem"><h2>${t('classesAll')}</h2>
      <div class="tablewrap"><table class="tbl"><tr><th>#</th><th>Name</th><th>Code</th><th>${t('students')}</th><th></th></tr>
      ${cls.classes.map((k) => `<tr><td>${k.id}</td><td>${esc(k.name)}</td><td><code>${k.code}</code></td><td>${k.students}</td><td><button class="btn small-btn" data-pin="${k.id}">PIN</button> <button class="btn small-btn danger" data-del="${k.id}">✕</button></td></tr>`).join('')}</table></div></section>
    <section class="card stack" style="margin-top:1rem"><h2>${t('schoolLib')}</h2>
      <label class="btn">${t('upload')}<input type="file" accept=".pdf,.epub,.txt,.md" id="up" hidden/></label>
      <div class="row"><button class="btn" id="bk">💾 ${t('backup')}</button><span id="bkm" class="small muted"></span></div>
      <form id="pw" class="row"><input id="npw" type="password" minlength="8" placeholder="${esc(t('password'))}" required/><button class="btn">${t('changePw')}</button></form></section>
    <section class="card" style="margin-top:1rem"><h2>${t('reportsList')}</h2>
      ${rep.reports.length ? `<div class="tablewrap"><table class="tbl">${rep.reports.slice(0, 40).map((r) => `<tr><td>${new Date(r.ts * 1000).toLocaleDateString()}</td><td><code>${esc(r.tpl)}</code></td><td>${r.rating > 0 ? '👍' : '👎'}</td><td>${esc(r.note)}</td></tr>`).join('')}</table></div>` : `<p class="muted">${t('none')}</p>`}</section>
    <p class="small center"><a href="#/books">📚 ${t('books')}</a></p>`;
  $('#out').onclick = async () => { await api('logout', {}); await app.refresh(); goto('#/'); };
  $('#cf').onsubmit = async (e) => {
    e.preventDefault();
    try {
      await api('admin/config_set', { llm_url: $('#url').value, extra_urls: $('#extra').value, model: $('#model').value, embed_model: $('#emb').value, ctx_tokens: Number($('#ctx').value), max_concurrent: Number($('#cc').value), api_key: $('#key').value || undefined });
      renderAdmin(app);
    } catch (err) { alert(err.message); }
  };
  $('#scan').onclick = async () => {
    $('#found').textContent = t('loading');
    try {
      const r = await api('admin/scan', {});
      $('#found').innerHTML = r.found.length ? r.found.map((f, i) => `<button type="button" class="btn found" data-i="${i}"><b>${esc(f.host)}</b> — ${esc(f.url)}<br/><span class="small muted">${esc((f.models || []).join(', ') || (f.needs_key ? 'API key required' : ''))}</span></button>`).join('') : `<p class="muted">${t('noneFound')}</p>`;
      $$('.found').forEach((b) => (b.onclick = () => { $('#url').value = r.found[Number(b.dataset.i)].url; }));
    } catch (err) { $('#found').textContent = err.message; }
  };
  $$('[data-del]').forEach((b) => (b.onclick = async () => { if (confirm(t('confirmDel'))) { await api('admin/delete_class', { id: Number(b.dataset.del) }); renderAdmin(app); } }));
  $$('[data-pin]').forEach((b) => (b.onclick = async () => { const pin = prompt(t('teacherPin')); if (pin) { try { await api('admin/set_class_pin', { id: Number(b.dataset.pin), pin }); alert(t('saved')); } catch (e) { alert(e.message); } } }));
  $('#up').onchange = async (e) => { const f = e.target.files[0]; if (f) { try { await upload(`books/upload?lib=default&name=${encodeURIComponent(f.name)}`, f); alert(t('saved')); } catch (err) { alert(err.message); } } };
  $('#bdf').onsubmit = async (e) => { e.preventDefault(); try { await api('admin/backup_dir', { path: $('#bdir').value.trim() }); renderAdmin(app); } catch (err) { alert(err.message); } };
  $('#bk').onclick = async () => { const r = await api('admin/backup', {}); $('#bkm').textContent = r.file; };
  $('#pw').onsubmit = async (e) => { e.preventDefault(); try { await api('admin/password', { password: $('#npw').value }); $('#npw').value = ''; alert(t('saved')); } catch (err) { alert(err.message); } };
}
