"""OpenAI-compatible LLM client: config, model discovery, network scan, streaming, request queue, context fitting."""
import contextlib, ipaddress, json, os, re, socket, threading, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

DEFAULTS = {"llm_url": "http://127.0.0.1:11434/v1", "api_key": "", "model": "", "embed_model": "bge-m3",
            "temperature": 0.3, "max_tokens": 500, "timeout": 180, "ctx_tokens": 4096,
            "max_concurrent": 1, "max_queue": 6, "extra_urls": ""}
SCAN_PORTS = (11434, 1234, 8080, 8000, 5000, 5001, 8081)
EMBED_NAME = re.compile(r"embed|bge|minilm|e5-|gte-|nomic|arctic|rerank", re.I)
# LAN requests must NOT go through a system/corporate HTTP proxy.
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class Busy(Exception):
    pass


class LLMError(Exception):
    pass


NO_MODEL = "No model id set. Set LLM_MODEL to the exact model id of your provider (e.g. qwen2.5:7b for Ollama) or choose one in Admin > AI server."


def normalize_url(url):
    url = (url or "").strip().rstrip("/")
    if not url:
        raise ValueError("LLM address is empty")
    if "://" not in url:
        url = "http://" + url
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        raise ValueError("LLM address must look like http://192.168.1.50:11434")
    if u.port is None and u.scheme == "http" and u.path in ("", "/"):
        url = f"http://{u.hostname}:11434"
    if not urlparse(url).path.rstrip("/").endswith("/v1"):
        url = url.rstrip("/") + "/v1"
    return url


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def est_tokens(text: str) -> int:
    """Rough estimate; Cyrillic/Kazakh tokenise ~2x worse than English."""
    cyr = sum(1 for ch in text if "Ѐ" <= ch <= "ӿ")
    return int(cyr / 2.2 + (len(text) - cyr) / 3.6) + 4


def fit_messages(messages, budget):
    """Keep the system message(s) and as many recent turns as fit in `budget` tokens."""
    system = [m for m in messages if m["role"] == "system"]
    rest = [m for m in messages if m["role"] != "system"]
    used = sum(est_tokens(m["content"]) for m in system)
    kept = []
    for m in reversed(rest):
        t = est_tokens(m["content"])
        if used + t > budget and kept:
            break
        kept.append(m)
        used += t
    return system + kept[::-1]


def strip_think(deltas):
    """Drop reasoning blocks some models emit (<think>…</think>), even when tags are split across chunks."""
    buf, inside = "", False
    for d in deltas:
        buf += d
        out = ""
        while buf:
            if inside:
                i = buf.find("</think>")
                if i < 0:
                    buf = buf[-8:]       # keep a possible partial closing tag
                    break
                buf, inside = buf[i + 8:].lstrip(), False
            else:
                i = buf.find("<think>")
                if i >= 0:
                    out += buf[:i]
                    buf, inside = buf[i + 7:], True
                    continue
                keep = max((k for k in range(1, 7) if "<think>".startswith(buf[-k:])), default=0)
                out += buf[:len(buf) - keep]
                buf = buf[len(buf) - keep:]
                break
        if out:
            yield out
    if buf and not inside:
        yield buf


class LLM:
    def __init__(self, path=None):
        self.path = path
        self.cfg = dict(DEFAULTS)
        self.lock = threading.Lock()
        self._model = None
        self._embed = {"ok": None, "checked": 0.0, "error": ""}
        self._sem = threading.Semaphore(1)
        self._waiting = 0
        if path and os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as f:
                    self.cfg.update({k: v for k, v in json.load(f).items() if k in DEFAULTS})
            except (OSError, ValueError):
                pass
        self.cfg["llm_url"] = normalize_url(self.cfg["llm_url"])
        self.cfg["extra_urls"] = self._clean_extra(self.cfg["extra_urls"])
        self._load = {}    # url -> requests in flight
        self._down = {}    # url -> time until which it is skipped
        self._sem = threading.Semaphore(self._slots())

    def __getitem__(self, k):
        return self.cfg[k]

    def update(self, **kw):
        with self.lock:
            for k, v in kw.items():
                if k in DEFAULTS and v is not None:
                    if k == "llm_url":
                        self.cfg[k] = normalize_url(v)
                    elif k == "extra_urls":
                        self.cfg[k] = self._clean_extra(v)
                    else:
                        self.cfg[k] = type(DEFAULTS[k])(v)
            self._model = None
            self._embed["checked"] = 0
            self._down.clear()
            self._sem = threading.Semaphore(self._slots())
            self.save()

    @staticmethod
    def _clean_extra(v):
        """Extra AI servers (same model): comma/newline separated, normalised, no duplicates."""
        out = []
        for part in re.split(r"[,\n;]+", v or ""):
            part = part.strip()
            if part:
                u = normalize_url(part)
                if u not in out:
                    out.append(u)
        return ",".join(out)

    def backends(self):
        main = self.cfg["llm_url"]
        return [main] + [u for u in self.cfg["extra_urls"].split(",") if u and u != main]

    def _slots(self):
        return max(1, int(self.cfg["max_concurrent"])) * len(self.backends())

    def pick_backend(self, skip=()):
        """Least-busy backend that is not marked down; None if all are skipped."""
        now = time.time()
        with self.lock:
            live = [u for u in self.backends() if u not in skip and self._down.get(u, 0) <= now]
            if not live:
                live = [u for u in self.backends() if u not in skip]   # all marked down: try anyway
            if not live:
                return None
            u = min(live, key=lambda b: self._load.get(b, 0))
            self._load[u] = self._load.get(u, 0) + 1
            return u

    def release_backend(self, u, failed=False):
        with self.lock:
            self._load[u] = max(0, self._load.get(u, 1) - 1)
            if failed:
                self._down[u] = time.time() + 30

    def backend_status(self):
        out = []
        for u in self.backends():
            try:
                self.models(base=u, timeout=3)
                ok = True
            except Exception:
                ok = False
            out.append({"url": u, "ok": ok, "busy": self._load.get(u, 0)})
        return out

    def save(self):
        if not self.path:
            return
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.cfg, f, indent=2)
        os.replace(tmp, self.path)

    def public(self):
        c = dict(self.cfg)
        c["api_key"] = bool(c["api_key"])
        c["backends"] = len(self.backends())
        return c

    # ---------------- raw HTTP
    def request(self, path, payload=None, timeout=None, base=None, key=None):
        base = (base or self.cfg["llm_url"]).rstrip("/")
        key = self.cfg["api_key"] if key is None else key
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = f"Bearer {key}"
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(base + path, data=data, headers=headers, method="POST" if data else "GET")
        return _opener.open(req, timeout=timeout or self.cfg["timeout"])

    def models(self, base=None, key=None, timeout=5):
        with self.request("/models", timeout=timeout, base=base, key=key) as r:
            return [m["id"] for m in json.load(r).get("data", [])]

    def chat_models(self, **kw):
        return [m for m in self.models(**kw) if not EMBED_NAME.search(m)]

    def default_model(self):
        """The model id must be set explicitly (LLM_MODEL / Admin): picking the first one from /models
        would choose a random model on a cloud provider such as OpenRouter."""
        if not self.cfg["model"]:
            raise LLMError(NO_MODEL)
        return self.cfg["model"]

    def is_ollama(self):
        return urlparse(self.cfg["llm_url"]).port == 11434

    def status(self):
        try:
            ms = self.chat_models()
        except Exception as e:
            return {"ok": False, "error": self.explain(e)}
        if not self.cfg["model"]:
            return {"ok": False, "models": ms, "error": NO_MODEL}
        return {"ok": True, "model": self.cfg["model"], "models": ms}

    def explain(self, e):
        if isinstance(e, LLMError):
            return str(e)
        if isinstance(e, urllib.error.HTTPError):
            return f"LLM error {e.code}: " + e.read()[:300].decode("utf-8", "replace")
        return f"Cannot reach the AI server at {self.cfg['llm_url']} ({e.__class__.__name__}). Check that the LLM device is on and listens on the network."

    # ---------------- embeddings
    def embed(self, texts):
        with self.request("/embeddings", {"model": self.cfg["embed_model"], "input": texts}, timeout=300) as r:
            data = json.load(r)["data"]
        return [d["embedding"] for d in sorted(data, key=lambda d: d.get("index", 0))]

    def embed_available(self, force=False):
        if not self.cfg["embed_model"]:
            return False
        e = self._embed
        if force or e["ok"] is None or time.time() - e["checked"] > 60:
            try:
                self.embed(["test"])
                e.update(ok=True, error="")
            except Exception as ex:
                e.update(ok=False, error=self.explain(ex))
            e["checked"] = time.time()
        return e["ok"]

    # ---------------- scan (manual only: it probes every host on the /24)
    def scan(self):
        ip = lan_ip()
        hosts = ["127.0.0.1"]
        if not ip.startswith("127."):
            net = ipaddress.ip_network(f"{ip}/24", strict=False)
            hosts += [str(h) for h in net.hosts()]

        def port_open(hp):
            try:
                with socket.create_connection(hp, timeout=0.4):
                    return hp
            except OSError:
                return None

        with ThreadPoolExecutor(max_workers=256) as ex:
            open_ports = [hp for hp in ex.map(port_open, [(h, p) for h in hosts for p in SCAN_PORTS]) if hp]

        def probe(hp):
            url = f"http://{hp[0]}:{hp[1]}/v1"
            try:
                return {"url": url, "models": self.models(base=url, key="", timeout=3), "host": "this PC" if hp[0] == "127.0.0.1" else hp[0]}
            except urllib.error.HTTPError as e:
                if e.code == 401:
                    return {"url": url, "models": [], "host": hp[0], "needs_key": True}
            except Exception:
                pass
            return None

        with ThreadPoolExecutor(max_workers=32) as ex:
            return [r for r in ex.map(probe, open_ports) if r]

    # ---------------- chat with queue
    @contextlib.contextmanager
    def slot(self):
        """Limit concurrent generations; refuse when too many are already waiting."""
        with self.lock:
            if self._waiting >= int(self.cfg["max_queue"]):
                raise Busy()
            self._waiting += 1
            sem = self._sem
        try:
            sem.acquire()
            try:
                yield
            finally:
                sem.release()
        finally:
            with self.lock:
                self._waiting -= 1

    def queue_depth(self):
        return self._waiting

    def stream(self, messages, max_tokens=None):
        """Yield text deltas without <think>…</think> blocks. Raises LLMError with a readable message."""
        return strip_think(self._stream(messages, max_tokens))

    def _stream(self, messages, max_tokens=None):
        model = self.default_model()
        budget = int(self.cfg["ctx_tokens"]) - int(max_tokens or self.cfg["max_tokens"]) - 64
        payload = {"model": model, "messages": fit_messages(messages, budget), "stream": True,
                   "temperature": self.cfg["temperature"], "max_tokens": max_tokens or self.cfg["max_tokens"]}
        if self.is_ollama():   # Ollama-only field; cloud APIs may reject unknown fields
            payload["options"] = {"num_ctx": int(self.cfg["ctx_tokens"])}
        tried, err = [], None
        while True:
            base = self.pick_backend(skip=tried)
            if base is None:
                raise LLMError(err or NO_MODEL)
            tried.append(base)
            try:
                up = self.request("/chat/completions", payload, base=base)
            except Exception as e:
                self.release_backend(base, failed=not isinstance(e, urllib.error.HTTPError))
                err = self.explain(e)
                if isinstance(e, urllib.error.HTTPError) or len(tried) >= len(self.backends()):
                    raise LLMError(err)
                continue   # this AI server is unreachable: fail over to the next one
            break
        failed = False
        try:
            with up:
                try:
                    yield from self._read_sse(up)
                except LLMError:
                    raise
                except Exception as e:   # connection dropped or timed out mid-stream
                    failed = True
                    raise LLMError(self.explain(e))
        finally:
            self.release_backend(base, failed=failed)

    @staticmethod
    def _read_sse(up):
        for raw in up:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                return
            try:
                o = json.loads(data)
            except ValueError:
                continue
            if isinstance(o, dict) and o.get("error"):   # OpenRouter reports errors inside the stream
                err = o["error"]
                raise LLMError("LLM error: " + str(err.get("message") if isinstance(err, dict) else err)[:300])
            try:
                delta = o["choices"][0].get("delta", {}).get("content")
            except (KeyError, IndexError, TypeError, AttributeError):
                continue
            if delta:
                yield delta
