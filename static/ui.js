export const $ = (sel, el = document) => el.querySelector(sel);
export const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];
export const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
export const main = () => document.getElementById('main');

export function fmtMinutes(sec) {
  const s = Math.max(0, Math.round(sec));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}
export function ago(ts, t) {
  if (!ts) return t('never');
  const m = Math.round((Date.now() / 1000 - ts) / 60);
  if (m < 1) return '•';
  if (m < 60) return `${m} min`;
  if (m < 1440) return `${Math.round(m / 60)} h`;
  return `${Math.round(m / 1440)} d`;
}
export const pct = (theta) => Math.max(3, Math.min(100, Math.round(((theta + 3) / 6) * 100)));
export const band = (theta) => Math.max(1, Math.min(6, Math.round(theta + 3.5)));
export const CATS = ['quantity', 'change', 'space', 'data'];
export const CAT_ICON = { quantity: '🧮', change: '📈', space: '📐', data: '📊' };

// Navigate even when the hash is unchanged (e.g. after signing in on the same route).
export function goto(hash) {
  if (location.hash === hash) window.dispatchEvent(new Event('hashchange'));
  else location.hash = hash;
}
