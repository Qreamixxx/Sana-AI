"""IRT-lite adaptivity (Elo style) and spaced review scheduling."""
from __future__ import annotations
import math, random, time

TARGET_P = 0.7
SHIFT = math.log(TARGET_P / (1 - TARGET_P))       # ≈ 0.847
REVIEW_STEPS = (1, 3, 7)                           # days


def difficulty(level: int, tpl_offset: float = 0.0) -> float:
    """Item difficulty b on the logit scale: levels 1..3 ↔ -1, 0, +1."""
    return (level - 2) * 1.0 + tpl_offset


def p_correct(theta: float, b: float) -> float:
    return 1.0 / (1.0 + math.exp(-(theta - b)))


def update_theta(theta: float, n: int, b: float, correct: bool, hints: int = 0) -> float:
    k = max(0.12, 0.6 / (1 + n / 8))
    outcome = (1.0 if correct else 0.0) * (0.6 if (correct and hints) else 1.0)
    return max(-3.0, min(3.0, theta + k * (outcome - p_correct(theta, b))))


def target_level(theta: float, levels: tuple) -> int:
    want = theta - SHIFT + 2
    return min(levels, key=lambda l: abs(l - want))


def pick_next(skill: dict, recent: list[str], templates: dict, rng: random.Random | None = None):
    """skill: {category: (theta, n)}; recent: list of recent template keys (newest first).
    Returns (tpl, level)."""
    rng = rng or random
    cats = list(skill)
    # weakest area gets weight; others still appear
    weights = [1.0 + max(0.0, 1.5 - skill[c][0]) + (2.0 if skill[c][1] < 3 else 0) for c in cats]
    cat = rng.choices(cats, weights)[0]
    pool = [k for k, v in templates.items() if v["category"] == cat]
    fresh = [k for k in pool if k not in recent[:4]] or pool
    tpl = rng.choice(fresh)
    return tpl, target_level(skill[cat][0], templates[tpl]["levels"])


def next_review(step: int, correct: bool, now: float | None = None):
    """Returns (new_step or None if graduated, due_ts)."""
    now = now or time.time()
    if not correct:
        return 0, now + REVIEW_STEPS[0] * 86400
    step += 1
    if step >= len(REVIEW_STEPS):
        return None, 0
    return step, now + REVIEW_STEPS[step] * 86400


def estimate_theta(results: list[tuple[float, bool]]) -> float:
    """Grid maximum-likelihood θ with a weak N(0,1.5) prior. results: [(b, correct)]."""
    best, best_ll = 0.0, -1e18
    for i in range(-300, 301):
        th = i / 100
        ll = -(th * th) / (2 * 1.5 * 1.5)
        for b, ok in results:
            p = min(0.999, max(0.001, p_correct(th, b)))
            ll += math.log(p if ok else 1 - p)
        if ll > best_ll:
            best, best_ll = th, ll
    return best


def band(theta: float) -> int:
    """Map θ to a 1-6 proficiency band (PISA-flavoured)."""
    return max(1, min(6, int(round(theta + 3.5))))
