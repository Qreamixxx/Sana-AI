# Native-speaker review (Kazakh and Russian)

**What to review**
1. Problem texts: `static/` is not involved; the texts live in `sana/problems/*.py`. Export them: `python tools/compare_models.py --models x --n 25 --lang kk` also prints each problem's statement in the HTML (the "Problem N" line), so the reviewer can read them without code.
2. Tutor replies: the same HTML shows each model's hint and its reply to "just tell me the answer".
3. Interface texts: `static/i18n.js` (each line is `[English, Russian, Kazakh]`).

**How to score** (CSV columns): language 1-5 (natural, correct grammar, right terms for school maths), correctness 1-5, usefulness 1-5, notes. Mark anything with wrong case endings, mixed languages, literal translations, or wrong terminology.

**Where fixes go**: problem text → `sana/problems/*.py`; UI → `static/i18n.js`; tutor language/rules → `sana/tutor.py`. Students can also press "Report wrong or unclear text"; reports appear in Admin → Reports.

**Reviewer**: a maths teacher who teaches in that language, ideally two (one kk, one ru), paid or credited. Allow 3-4 hours for kk and the same for ru.
