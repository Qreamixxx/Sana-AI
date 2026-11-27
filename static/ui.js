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

// Weekly trend line chart (values 0..1 shown as 0..100 %). series: [{name, vals:[num|null], cls}], starts: epoch seconds per point.
export function trendChart(series, starts, locale) {
  const W = 640, H = 220, L = 40, R = 26, T = 14, B = 30, n = starts.length;
  const x = (i) => L + (n < 2 ? 0 : (i * (W - L - R)) / (n - 1)), y = (v) => T + (1 - v) * (H - T - B);
  const grid = [0, .25, .5, .75, 1].map((g) => `<line x1="${L}" x2="${W - R}" y1="${y(g)}" y2="${y(g)}" class="tc-grid"/><text x="${L - 6}" y="${y(g) + 4}" text-anchor="end" class="tc-lbl">${Math.round(g * 100)}</text>`).join('');
  const labels = starts.map((s, i) => (i % 3 === (n - 1) % 3 ? `<text x="${x(i)}" y="${H - 8}" text-anchor="middle" class="tc-lbl">${new Date(s * 1000).toLocaleDateString(locale, { day: 'numeric', month: 'short' })}</text>` : '')).join('');
  const lines = series.map((se) => {
    const pts = se.vals.map((v, i) => (v == null ? null : [x(i), y(v), v])).filter(Boolean);
    if (!pts.length) return '';
    return `<g class="tc-s ${se.cls}">${pts.length > 1 ? `<polyline points="${pts.map((p) => p[0] + ',' + p[1]).join(' ')}" fill="none"/>` : ''}` +
      pts.map((p) => `<circle cx="${p[0]}" cy="${p[1]}" r="4.5"><title>${esc(se.name)}: ${Math.round(p[2] * 100)}%</title></circle>`).join('') + '</g>';
  }).join('');
  const legend = series.filter((se) => se.vals.some((v) => v != null)).map((se) => `<span class="tc-key ${se.cls}"><i></i>${esc(se.name)}</span>`).join('');
  return `<svg viewBox="0 0 ${W} ${H}" class="tc" role="img">${grid}${labels}${lines}</svg><div class="tc-legend">${legend}</div>`;
}
