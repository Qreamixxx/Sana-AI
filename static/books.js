import { api, upload } from './api.js';
import { t } from './i18n.js';
import { $, $$, esc, main } from './ui.js';

export async function renderBooks(app) {
  const d = await api('books');
  const lib = (title, L, which) => !L ? '' : `
    <section class="card">
      <h3>${title}${L.indexing ? ` <span class="tag">${t('indexing')}</span>` : ''}</h3>
      ${L.books.length ? `<ul class="books">${L.books.map((b) => `<li><span class="book-icon">${/\.(pdf|epub)$/i.test(b.file) ? '📕' : '📄'}</span>
        <div class="grow"><a target="_blank" rel="noopener" href="/api/books/file?lib=${which}&name=${encodeURIComponent(b.file)}">${esc(b.title || b.file)}</a>
        <div class="small ${b.status === 'error' ? 'err-text' : 'muted'}">${b.status === 'ready' ? `${b.pages || ''} ${t('page')} ${b.vectors ? '· 🔎' : ''}` : esc(b.error || b.progress || b.status)}</div></div>
        ${L.can_manage ? `<button class="btn small-btn danger" data-del="${esc(b.file)}" data-lib="${which}">✕</button>` : ''}</li>`).join('')}</ul>` : `<p class="muted">${t('noBooks')}</p>`}
      ${L.can_manage ? `<div class="manage"><label class="btn">${t('upload')}<input type="file" accept=".pdf,.epub,.txt,.md" data-up="${which}" hidden/></label></div>` : ''}
    </section>`;
  main().innerHTML = `
    <h1>${t('booksTitle')}</h1>
    <form class="card row" id="sf"><input id="sq" class="grow" placeholder="${esc(t('searchBooks'))}" maxlength="200"/><button class="btn primary">${t('search')}</button></form>
    <div id="sres"></div>
    <div class="stack" style="margin-top:1rem">${lib(t('classLib') + (d.class ? ` — ${esc(d.class.name)}` : ''), d.class, 'class')}${lib(t('schoolLib'), d.default, 'default')}
    ${d.class?.can_manage ? `<label class="small row"><input type="checkbox" id="own" ${d.class.own_only ? 'checked' : ''}/> ${t('ownOnly')}</label>` : ''}</div>`;
  $('#sf').onsubmit = async (e) => {
    e.preventDefault();
    const r = await api('books/search', { query: $('#sq').value });
    $('#sres').innerHTML = r.results.length ? `<div class="card" style="margin-top:1rem">${r.results.map((x) => `<div class="hit"><b>${esc(x.book)}</b>, ${t('page')} ${x.page} <a target="_blank" rel="noopener" href="/api/books/file?lib=${x.lib === 'default' ? 'default' : 'class'}&name=${encodeURIComponent(x.file)}#page=${x.page}">↗</a><p class="small muted">${esc(x.text.slice(0, 280))}…</p></div>`).join('')}</div>` : `<p class="muted">${t('noResults')}</p>`;
  };
  $$('[data-del]').forEach((b) => (b.onclick = async () => { await api('books/delete', { lib: b.dataset.lib, name: b.dataset.del }); renderBooks(app); }));
  $$('[data-up]').forEach((i) => (i.onchange = async () => {
    const f = i.files[0]; if (!f) return;
    try { await upload(`books/upload?lib=${i.dataset.up}&name=${encodeURIComponent(f.name)}`, f); } catch (e) { alert(e.message); }
    renderBooks(app);
  }));
  if ($('#own')) $('#own').onchange = (e) => api('books/mode', { own_only: e.target.checked });
  if (d.default?.indexing || d.class?.indexing) setTimeout(() => { if (location.hash === '#/books') renderBooks(app); }, 4000);
}
