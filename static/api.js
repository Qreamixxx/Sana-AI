export class ApiError extends Error {
  constructor(status, data) { super(data?.error || `HTTP ${status}`); this.status = status; this.data = data || {}; }
}

export async function api(path, body, { raw = false } = {}) {
  const res = await fetch('/api/' + path, {
    method: body === undefined ? 'GET' : 'POST',
    headers: { 'X-App': '1', 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
    credentials: 'same-origin',
  });
  if (raw) return res;
  let data = null;
  try { data = await res.json(); } catch { /* not JSON */ }
  if (res.status === 401 && data?.gate) { location.reload(); throw new ApiError(401, data); }   // access code expired: show the gate
  if (!res.ok) throw new ApiError(res.status, data);
  return data;
}

export async function upload(path, file) {
  const res = await fetch('/api/' + path, { method: 'POST', headers: { 'X-App': '1' }, body: file, credentials: 'same-origin' });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, data);
  return data;
}

// Server-sent events over POST: calls onEvent for each {t|replace|done|error}
export const sseTutor = (body, onEvent, signal) => ssePost('tutor', body, onEvent, signal);
export async function ssePost(path, body, onEvent, signal) {
  const res = await api(path, body, { raw: true });
  if (!res.ok) { let d = null; try { d = await res.json(); } catch {} throw new ApiError(res.status, d); }
  const reader = res.body.getReader();
  const dec = new TextDecoder();
  let buf = '';
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i;
    while ((i = buf.indexOf('\n\n')) >= 0) {
      const block = buf.slice(0, i); buf = buf.slice(i + 2);
      if (block.startsWith('data:')) { try { onEvent(JSON.parse(block.slice(5))); } catch { /* ignore */ } }
    }
    if (signal?.aborted) { reader.cancel(); break; }
  }
}
