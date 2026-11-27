# Деплой Sana AI

В облаке та же модель, что в школе: qwen2.5 7b instruct. Только модель запускается не локально в Ollama, а через OpenRouter.

## Переменные

| Переменная | Что это | Где задать на HF |
|---|---|---|
| `LLM_URL` | `https://openrouter.ai/api/v1` | Variables |
| `LLM_MODEL` | точный id qwen2.5 7b instruct на OpenRouter | Variables |
| `LLM_API_KEY` | ключ OpenRouter (с лимитом трат) | **Secrets** |
| `EMBED_MODEL` | пусто = поиск по учебникам только BM25 (уже пусто в Dockerfile) | не нужно |
| `PORT` | 7860 (уже задан в Dockerfile) | не нужно |

Ключ пишется только в Secrets Space. В файлы репозитория его не вносить.

## Hugging Face Spaces

1. На huggingface.co: New Space, SDK **Docker**, шаблон **Blank**, оборудование CPU basic.
2. Settings → Variables and secrets: задать `LLM_URL` и `LLM_MODEL` (Variables), `LLM_API_KEY` (Secret).
3. Залить код из корня репозитория (README.md Space не трогаем: в нём настройки Space):
   ```
   pip install -U huggingface_hub
   hf auth login
   hf upload <user>/<space> . . --repo-type=space --exclude "README.md" --exclude ".git/*" --exclude "data/*" --exclude "**/__pycache__/*"
   ```
4. Дождаться статуса Running (вкладка Logs: в выводе есть строка `AI status: OK`).
5. Открывать по прямому адресу `https://<user>-<space>.hf.space`. Страница Space на huggingface.co показывает приложение во фрейме, а приложение запрещает фреймы, поэтому там будет пусто.

Ограничения облачной версии:
- папка `data/` не сохраняется между перезапусками Space;
- админка отключена (HF задаёт `SPACE_HOST`): все `/api/admin/*` отвечают 403, настройки модели меняются только переменными Space. Статус модели только для чтения: `https://<user>-<space>.hf.space/api/health`, поле `ai`.

## Docker локально

```
cp .env.example .env      # вписать значения
docker build -t sana .
docker run --rm -p 7860:7860 --env-file .env -e PORT=7860 sana
```
Открыть http://localhost:7860.

## Школа без интернета

Docker не нужен: `ollama pull qwen2.5:7b`, затем `LLM_MODEL=qwen2.5:7b python server.py` (Windows: `start-windows.bat`, модель выбрать в Админ → AI server).

## Private demo with Qwen on your MacBook (only checkers can open it)

1. **Access code.** In the Space → Settings → *Variables and secrets* add a **Secret** `SANA_ACCESS_CODE` (8+ characters). Visitors first see a small page asking for the code; without it every page and API call is refused (the cookie lasts 7 days). Give the code only to the checkers.
2. **Qwen on the MacBook.** The Space runs in the cloud, so it needs a URL reachable from the internet, not `192.168.x.x`. Expose your OpenAI-compatible server through a tunnel (e.g. Cloudflare Tunnel `cloudflared tunnel --url http://localhost:<port>`, or Tailscale Funnel) and keep the server's API key turned on.
3. Add Secrets/Variables to the Space: `LLM_URL` (tunnel URL ending in `/v1`), `LLM_MODEL` (exact model id the server reports), `LLM_API_KEY` (Secret), `EMBED_MODEL` empty unless your server has an embedding model.
4. Never paste the key into chat, issues or commits. The MacBook must stay awake and online while checkers test; the app shows a friendly "AI is not available" message otherwise.
5. Locally you can test the same thing with `SANA_ACCESS_CODE=... python -m sana`.

### Hosting on a Mac (free, no Hugging Face)

```bash
git clone https://github.com/hackathon-kz/orleu-hack-2026-273-peace-data.git && cd orleu-hack-2026-273-peace-data
python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
export SANA_ACCESS_CODE='<your code>' LLM_URL='http://localhost:<port>/v1' LLM_MODEL='<model id>' LLM_API_KEY='<key>'
python -m sana --host 127.0.0.1 --port 8080 --allow-host .trycloudflare.com
# second terminal:
brew install cloudflared && cloudflared tunnel --url http://localhost:8080   # prints the public https link
```
`--allow-host .trycloudflare.com` (leading dot = any subdomain) lets the tunnel's random name through the Host check.
