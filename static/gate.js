const T = {
  en: ['This demo is private. Enter the access code you were given.', 'Open', 'Wrong access code', 'Too many tries, wait a minute'],
  ru: ['Это закрытая демонстрация. Введите выданный вам код доступа.', 'Открыть', 'Неверный код доступа', 'Слишком много попыток, подождите минуту'],
  kk: ['Бұл жабық демо. Сізге берілген қолжетімділік кодын енгізіңіз.', 'Ашу', 'Қолжетімділік коды қате', 'Тым көп әрекет, бір минут күтіңіз'],
};
const l = (document.cookie.match(/(?:^|;\s*)lang=(\w+)/) || [])[1] || (localStorage.getItem('lang') || navigator.language || 'en').slice(0, 2);
const s = T[l] || T.en;
document.documentElement.lang = T[l] ? l : 'en';
document.getElementById('msg').textContent = s[0];
document.getElementById('go').textContent = s[1];
document.getElementById('gf').onsubmit = async (e) => {
  e.preventDefault();
  const r = await fetch('/api/access', { method: 'POST', headers: { 'X-App': '1', 'Content-Type': 'application/json' }, body: JSON.stringify({ code: document.getElementById('code').value }), credentials: 'same-origin' });
  if (r.ok) location.reload();
  else document.getElementById('err').textContent = r.status === 429 ? s[3] : s[2];
};
