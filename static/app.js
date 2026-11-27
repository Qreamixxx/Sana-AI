import { api } from './api.js';
import { t, getLang, setLang } from './i18n.js';
import { $, $$, main, esc } from './ui.js';
import { renderLogin } from './login.js';
import { renderHome, renderMe } from './home.js';
import { renderPractice } from './practice.js';
import { renderExam } from './exam.js';
import { renderBooks } from './books.js';
import { renderTeacher, renderTeacherLogin } from './teacher.js';
import { renderAdmin, renderAdminLogin } from './admin.js';

const app = {
  me: null, role: null, focus: null, local: false, admin_set: false,
  async refresh() {
    const s = await api('state');
    this.local = s.local; this.admin_set = s.admin_set;
    this.role = s.session?.role || null;
    this.me = s.session;
    nav();
  },
  async setLang(l) {
    setLang(l);
    if (this.role === 'student') api('student/lang', { lang: l }).catch(() => {});
    nav(); langBar(); route();
  },
};

function langBar() {
  $('#langsw').innerHTML = [['en', 'EN'], ['ru', 'РУ'], ['kk', 'ҚАЗ']].map(([k, l]) => `<button data-l="${k}" class="${k === getLang() ? 'on' : ''}" aria-pressed="${k === getLang()}">${l}</button>`).join('');
  $$('#langsw button').forEach((b) => (b.onclick = () => app.setLang(b.dataset.l)));
}

function nav() {
  const items = { student: [['home', '🏠'], ['practice', '✏️'], ['exam', '📝'], ['books', '📚'], ['me', '👤']],
    teacher: [['teacher', '🎓'], ['books', '📚']], admin: [['admin', '⚙️'], ['books', '📚']] }[app.role] || [];
  const labels = { teacher: t('dashboard'), admin: t('admin') };
  $('#nav').innerHTML = items.map(([v, i]) => `<button data-view="${v}">${i}<span>${labels[v] || t(v)}</span></button>`).join('');
  $$('#nav button').forEach((b) => (b.onclick = () => { app.focus = null; app.pick = null; location.hash = '#/' + b.dataset.view; }));
  $('#brand').textContent = t('app');
  mark();
}
function mark() {
  const v = location.hash.replace('#/', '').split('?')[0];
  $$('#nav button').forEach((b) => b.classList.toggle('active', b.dataset.view === v));
}

const ROUTES = {
  home: ['student', renderHome], practice: ['student', renderPractice], exam: ['student', renderExam], me: ['student', renderMe],
  books: [['student', 'teacher', 'admin'], renderBooks], teacher: ['teacher', renderTeacher], admin: ['admin', renderAdmin],
};

async function route() {
  const v = location.hash.replace('#/', '').split('?')[0];
  mark();
  try {
    if (v === 'teacher' && app.role !== 'teacher') return renderTeacherLogin(app);
    if (v === 'admin' && app.role !== 'admin') return renderAdminLogin(app);
    if (!app.role) return renderLogin(app);
    const r = ROUTES[v];
    if (!r) { location.hash = app.role === 'student' ? '#/home' : '#/' + app.role; return; }
    const ok = Array.isArray(r[0]) ? r[0].includes(app.role) : r[0] === app.role;
    if (!ok) { location.hash = app.role === 'student' ? '#/home' : '#/' + app.role; return; }
    await r[1](app);
  } catch (e) {
    if (e.status === 401) { await app.refresh(); if (!app.role) return renderLogin(app); }
    main().innerHTML = `<section class="card narrow"><p class="err-text">${esc(e.message)}</p></section>`;
  }
}

window.addEventListener('hashchange', route);
(async () => {
  langBar();
  try { await app.refresh(); } catch { /* offline: show login */ }
  if (!location.hash || location.hash === '#/') location.hash = app.role === 'student' ? '#/home' : app.role ? '#/' + app.role : '#/';
  route();
})();
if ('serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost')) navigator.serviceWorker.register('/sw.js').catch(() => {});
