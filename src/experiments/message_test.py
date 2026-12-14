"""Message test: how to test a better follow-up message, and whether we even have enough merchants to learn it.

SIMULATED. No message is sent and no reply exists. The point is the test DESIGN and its sample size.

- Arm A: a generic check-in. Arm B: the blocker-specific message the engine drafts (src/automation/outbox.py).
- Primary metric: the blocker is cleared within 14 days. Not the reply rate, which can rise without anything moving.
- Guardrail: opt-outs and complaints must not rise.
- The question answered here: with 40 stalled merchants (about 20 per arm), how often would a real lift from 20% to
  30% be detected, and how often would a "winner" be declared when there is no real difference?
"""
from __future__ import annotations

import math
from statistics import NormalDist

import numpy as np
import pandas as pd

from src.experiments import assumptions as A

Z = NormalDist()


def sample_size_per_arm(p1: float = A.BASELINE_CLEAR_RATE, p2: float = A.SPECIFIC_CLEAR_RATE,
                        alpha: float = A.ALPHA, power: float = A.POWER) -> int:
    """Merchants needed in EACH arm (two-sided two-proportion test, normal approximation)."""
    za, zb = Z.inv_cdf(1 - alpha / 2), Z.inv_cdf(power)
    pbar = (p1 + p2) / 2
    n = (za * math.sqrt(2 * pbar * (1 - pbar)) + zb * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2 / (p2 - p1) ** 2
    return math.ceil(n)


def analytic_power(n: int, p1: float = A.BASELINE_CLEAR_RATE, p2: float = A.SPECIFIC_CLEAR_RATE,
                   alpha: float = A.ALPHA) -> float:
    za = Z.inv_cdf(1 - alpha / 2)
    pbar = (p1 + p2) / 2
    se0 = math.sqrt(2 * pbar * (1 - pbar) / n)
    se1 = math.sqrt((p1 * (1 - p1) + p2 * (1 - p2)) / n)
    return Z.cdf((abs(p2 - p1) - za * se0) / se1)


def _significant(xa: np.ndarray, xb: np.ndarray, n: int, alpha: float) -> np.ndarray:
    """Two-proportion z-test on many simulated tests at once. True where B beats A at the given alpha (two-sided)."""
    pa, pb = xa / n, xb / n
    pooled = (xa + xb) / (2 * n)
    se = np.sqrt(pooled * (1 - pooled) * 2 / n)
    with np.errstate(divide="ignore", invalid="ignore"):
        z = np.where(se > 0, (pb - pa) / se, 0.0)
    return np.abs(z) > Z.inv_cdf(1 - alpha / 2)


def simulate_tests(n: int, p1: float, p2: float, runs: int = A.TEST_RUNS, seed: int = A.SEED,
                   alpha: float = A.ALPHA) -> float:
    """Share of simulated tests that declare a significant difference."""
    rng = np.random.default_rng(seed + n)
    xa, xb = rng.binomial(n, p1, runs), rng.binomial(n, p2, runs)
    return float(_significant(xa, xb, n, alpha).mean())


def power_table(real_n_per_arm: int) -> pd.DataFrame:
    sizes = sorted(set(A.SAMPLE_SIZES) | {real_n_per_arm, sample_size_per_arm()})
    rows = []
    for n in sizes:
        rows.append({
            "n_per_arm": n,
            "is_real_size": n == real_n_per_arm,
            "is_required_size": n == sample_size_per_arm(),
            "analytic_power": analytic_power(n),
            "simulated_power": simulate_tests(n, A.BASELINE_CLEAR_RATE, A.SPECIFIC_CLEAR_RATE),
            "simulated_false_winner_rate": simulate_tests(n, A.BASELINE_CLEAR_RATE, A.BASELINE_CLEAR_RATE),
        })
    return pd.DataFrame(rows)


def run(stalled_count: int) -> dict[str, pd.DataFrame]:
    real = max(stalled_count // 2, 1)
    need = sample_size_per_arm()
    summary = pd.DataFrame([{
        "baseline_clear_rate": A.BASELINE_CLEAR_RATE, "assumed_specific_clear_rate": A.SPECIFIC_CLEAR_RATE,
        "required_n_per_arm": need, "real_n_per_arm": real,
        "power_at_real_size": analytic_power(real),
        "months_of_new_leads_needed": math.ceil(2 * need / A.NEW_LEADS_PER_MONTH),
    }])
    return {"summary": summary, "power": power_table(real)}
