import { api, ApiError } from './api.js';
import { t, LANGS, getLang } from './i18n.js';
import { $, $$, esc, main, goto } from './ui.js';

export function renderLogin(app) {
  main().innerHTML = `
    <section class="card narrow center">
      <div class="seg" id="seg">${Object.entries(LANGS).map(([k, v]) => `<button type="button" data-l="${k}" class="${k === getLang() ? 'on' : ''}">${v}</button>`).join('')}</div>
      <div class="logo-big">∑</div>
      <h1>${t('app')}</h1>
      <p class="muted">${t('tagline')}</p>
      <form id="lf" class="stack">
        <label>${t('yourName')}<input id="name" maxlength="40" required minlength="2" autocomplete="nickname"/></label>
        <label>${t('classCode')}<input id="code" maxlength="8" autocapitalize="characters" autocomplete="off" style="text-transform:uppercase"/></label>
        <label id="pinrow" class="hidden">${t('pin')}<input id="pin" type="password" inputmode="numeric" maxlength="8" autocomplete="off"/></label>
        <p id="msg" class="small"></p>
        <div id="confirm" class="row hidden"></div>
        <button class="btn primary big" id="go">${t('start')}</button>
      </form>
      <p class="small muted">🔒 ${t('consent')}</p>
      <p class="small"><a href="#/teacher">${t('iAmTeacher')}</a> · <a href="#/admin">${t('iAmAdmin')}</a></p>
    </section>`;
  $$('#seg button').forEach((b) => (b.onclick = () => app.setLang(b.dataset.l)));
  const msg = (text, cls = '') => { $('#msg').className = 'small ' + cls; $('#msg').textContent = text; };
  const attempt = async (extra = {}) => {
    try {
      await api('student/login', { name: $('#name').value, class_code: $('#code').value, pin: $('#pin').value || undefined, lang: getLang(), ...extra });
      await app.refresh();
      goto('#/home');
    } catch (e) {
      if (!(e instanceof ApiError)) return msg(t('error'), 'err-text');
      if (e.data.pin_required) { $('#pinrow').classList.remove('hidden'); $('#pin').focus(); return msg(t('needPin')); }
      if (e.data.exists) {
        $('#confirm').classList.remove('hidden');
        $('#confirm').innerHTML = `<button type="button" class="btn primary" id="yes">${t('yesMe')}</button><button type="button" class="btn" id="no">${t('pickOther')}</button>`;
        $('#yes').onclick = () => attempt({ confirm_existing: true });
        $('#no').onclick = () => { $('#confirm').classList.add('hidden'); $('#name').value = ''; $('#name').focus(); msg(''); };
        return msg(t('existsAsk'));
      }
      if (e.data.locked) return msg(t('locked', { n: Math.ceil(e.data.locked / 60) }), 'err-text');
      msg(e.message, 'err-text');
    }
  };
  $('#lf').onsubmit = (e) => { e.preventDefault(); $('#confirm').classList.add('hidden'); attempt(); };
}
