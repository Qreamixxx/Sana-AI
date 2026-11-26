# Sana AI

A local, PISA-style **maths** trainer for PCs and phones (browser / installable web app) with a private AI tutor that runs on **your own** computer or another device in your network. English, Русский, Қазақша.

## Why maths, and how the AI is used

- **Code grades, the AI only tutors.** Every problem is generated and graded by the server from a seed, so marking is always exact. The browser never receives the answer or the solution before the student has solved the problem or given up.
- **The tutor can't leak the answer.** The server builds every prompt (the browser only sends a short question), gives the model the worked solution as private notes, and scans the streamed reply: if the final answer appears, it is replaced by a "try the next step yourself" message.
- **Problems never run out:** 25 templates × 3 levels × random numbers, covering the four PISA areas (Quantity, Change & Relationships, Space & Shape, Uncertainty & Data), with units of several linked questions, charts, plans and unit-conversion items. Numbers are identical in all three languages.

## Quick start

1. Install a local LLM server and a model, e.g. [Ollama](https://ollama.com):
   ```
   ollama pull qwen2.5:7b
   ollama pull bge-m3        # optional: multilingual textbook search
   ```
2. Start the app (Python **3.10+**):
   ```
   python server.py            # Windows: double-click start-windows.bat
   ```
3. Open `http://localhost:8000` on the PC, or the address printed in the console on a phone on the same Wi-Fi.
4. **First run:** open the app **on the server PC**, go to *I am an administrator* and set the administrator password. Then *Admin → AI server* to point Sana at your LLM.

### LLM on another device
Make the LLM server listen on the network (Ollama: `OLLAMA_HOST=0.0.0.0`; LM Studio: *Serve on Local Network*; llama.cpp: `--host 0.0.0.0`), allow its port on Private networks, then enter its address in *Admin → AI server* (or `python server.py --llm-url 192.168.1.50`). *Scan my network* is manual-only because it probes every device on your subnet; use it only on networks you manage.

## Roles
| Role | How | Can |
|---|---|---|
| **Student** | name (+ optional PIN, optional class code) | practise, take exams, see own progress, read/search books |
| **Teacher** | creates a class → gets a code; signs in with code + PIN | class dashboard (accuracy, skills, frequent slips, exam levels), reset student PINs, export/delete students, manage the class's books |
| **Administrator** | password, first set from the server PC | AI settings, all classes, school library, backups |

Sessions use HttpOnly cookies. PINs and passwords are PBKDF2-hashed; wrong PINs lock the account for increasing times. Every state-changing request needs a custom header and a matching `Origin`, and the `Host` header is checked (blocks CSRF and DNS-rebinding). Textbooks are only served to signed-in users. **Do not expose the server to the internet**; for extra protection on a shared Wi-Fi use HTTPS (`tools/make-cert.sh`, then `--https-cert/--https-key`).

## Learning features
- **Adaptive:** an IRT-style model (ability θ per area, target ≈70% success) picks template and level.
- **Spaced review:** missed problems return after 1, 3 and 7 days (same problem, same numbers).
- **Practice exam:** about 14 mixed items, 30 minutes, no hints, no feedback; ends with an estimated level (1–6) and a review. The level is an informal estimate, **not an official PISA score**.
- **Misconceptions:** typical wrong answers are recognised and explained instantly ("you added the percent instead of taking it of the price").
- **Hints:** instant template hint first, then stepwise AI hints (nudge → method → first step). Multiple-choice questions allow one try.
- **Textbooks (RAG):** school library + per-class libraries; the tutor cites *book, page* and the link opens the PDF at that page. Hybrid keyword + embedding search; Kazakh/Russian/English.

## Operations
- Data lives in `data/` (SQLite `sana.db`, indexes, logs, daily backups kept 7 days). Admin → *Back up now* for an instant copy.
- Logs rotate automatically (`data/logs/server.log`).
- `tools/install-autostart.ps1` starts Sana when Windows starts; `--max-students N` caps profiles; `--allow-host name` permits access by a hostname.
- **Scanned PDFs:** install `pymupdf` and Tesseract (with `kaz`, `rus`, `eng` data) to OCR them; otherwise they are flagged. PDF parsing runs in a separate process so a bad file can't crash the server.
- `numpy` (optional) makes search fast for large libraries.
- **Check a model before class:** `python tools/eval_tutor.py --n 30 --lang kk` reports how often it tries to leak answers and whether it replies in the right language.

## Development
```
python -m unittest discover -s tests         # FUZZ_N=600 for a heavier problem fuzz
```
```
server.py               launcher
sana/server.py          HTTP routing, auth, SSE tutor, books, admin
sana/problems/          generators (core.py = helpers, answer parsing, misconceptions)
sana/practice.py        practice + exam orchestration
sana/skill.py           adaptivity, spaced review, exam θ estimate
sana/tutor.py           prompts, stepwise hints, leak guard, safety
sana/llm.py             OpenAI-compatible client, queue, context fitting, scan
sana/rag.py, extract_worker.py   textbook index & isolated extraction
sana/db.py, security.py SQLite store, hashing, rate limits
static/                 vanilla-JS PWA (i18n.js holds all UI strings)
tools/, tests/, .github/workflows/ci.yml
```
**Add a problem type:** create a function in `sana/problems/*.py`, register it with `reg(key, category, levels, hint=(en,ru,kk), topic=(en,ru,kk))`, return text via `tx(L, en, ru, kk)`; the fuzz test checks it in all languages.

## Known limitations
- Russian and Kazakh problem texts were machine-written: **have a native-speaking teacher review them** before classroom use (they are plain strings in `sana/problems/`).
- Progress from the old v1 (`data/*.json`) is not migrated.
- The tutor's quality depends on the model; Kazakh needs a large model. Use `tools/eval_tutor.py`.
- Not an official PISA product.
