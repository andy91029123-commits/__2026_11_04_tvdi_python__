from __future__ import annotations

import numpy as np
import pandas as pd


def apply_triple_barrier_labels(
    df: pd.DataFrame,
    vertical_barrier_bars: int = 16,
    one_position_only: bool = True,
) -> pd.DataFrame:
    n = len(df)
    labels = np.full(n, np.nan)
    exit_indices = np.full(n, -1, dtype=int)
    realized_r = np.full(n, np.nan)

    active_until_idx = -1

    for i in range(n - vertical_barrier_bars - 1):
        direction = df.at[i, "signal_dir"]
        if direction == 0:
            continue
        if one_position_only and i <= active_until_idx:
            continue

        entry_idx = i + 1
        entry_price = df.at[entry_idx, "open"]
        sl_price = df.at[i, "sl_price"]
        tp_price = df.at[i, "tp_price"]

        if np.isnan(sl_price) or np.isnan(tp_price):
            continue

        if direction == 1 and not (sl_price < entry_price < tp_price):
            continue
        if direction == -1 and not (tp_price < entry_price < sl_price):
            continue

        risk_dist = abs(entry_price - sl_price)
        outcome = 0
        exit_idx = min(n - 1, entry_idx + vertical_barrier_bars - 1)
        r_mult = 0.0

        for j in range(entry_idx, exit_idx + 1):
            bar_h = df.at[j, "high"]
            bar_l = df.at[j, "low"]

            if direction == 1:
                hit_sl = bar_l <= sl_price
                hit_tp = bar_h >= tp_price
                if hit_sl and hit_tp:
                    outcome = 0
                    exit_idx = j
                    r_mult = -1.0
                    break
                elif hit_sl:
                    outcome = 0
                    exit_idx = j
                    r_mult = -1.0
                    break
                elif hit_tp:
                    outcome = 1
                    exit_idx = j
                    r_mult = (tp_price - entry_price) / risk_dist
                    break
            else:
                hit_sl = bar_h >= sl_price
                hit_tp = bar_l <= tp_price
                if hit_sl and hit_tp:
                    outcome = 0
                    exit_idx = j
                    r_mult = -1.0
                    break
                elif hit_sl:
                    outcome = 0
                    exit_idx = j
                    r_mult = -1.0
                    break
                elif hit_tp:
                    outcome = 1
                    exit_idx = j
                    r_mult = (entry_price - tp_price) / risk_dist
                    break
        else:
            final_c = df.at[exit_idx, "close"]
            r_mult = ((final_c - entry_price) * direction) / risk_dist
            outcome = 0

        labels[i] = outcome
        exit_indices[i] = exit_idx
        realized_r[i] = r_mult
        active_until_idx = exit_idx

    out = df.copy()
    out["label"] = labels
    out["exit_idx"] = exit_indices
    out["realized_r"] = realized_r
    return out
