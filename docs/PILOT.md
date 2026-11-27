# Pilot plan (4 weeks, 1-2 classes)

Goal: find out whether students use it, whether it helps, and what breaks, before any wider rollout.

**Before** (week 0)
1. Install on the school PC (`tools/make-offline-bundle.sh` + `tools/offline-install.ps1` if there is no internet, or `tools/build-exe.ps1` for the .exe). Run `tools/make-school-ca.sh` if phones will be used.
2. Run `python tools/compare_models.py --models <your candidates> --lang kk` and give the HTML to a Kazakh teacher (see `docs/REVIEW-KK-RU.md`). Pick the model from that, not from a leaderboard.
3. Get written consent (draft: `docs/PRIVACY-AND-CONSENT.md`, needs legal review). Students use nicknames.
4. Teacher creates the class, assigns 1-2 tasks per week (Teacher → Assignments), optionally adds own problems.
5. Set a second backup folder (Admin → Server health → USB).

**Weeks 1-4** - what to record
- Admin → Server health: AI up, queue, disk. Note every outage and its cause.
- Usage CSV (Admin → download) every Friday: active students, attempts, % correct, minutes.
- Admin → Reports: read every student report; fix wording, remove bad templates.
- Teacher dashboard: class-wide mistakes, which assignments were finished.
- A 5-question paper survey for students and a 10-minute interview with the teacher in weeks 2 and 4.

**Success criteria (decide before starting, examples)**: >=60% of students active weekly; <=2 hours AI downtime in total; <5% of reviewed tutor replies judged wrong or in the wrong language by the reviewer; teacher says it saved or added value.

**Not measured by this app**: real learning gains. For that, give the same short paper test (not from the app) in week 0 and week 4, to a pilot class and a similar class that does not use it. The app's "level 1-6" is informal and must not be reported as a PISA score.
