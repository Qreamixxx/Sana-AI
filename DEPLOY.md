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
