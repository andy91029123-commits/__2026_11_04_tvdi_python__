from __future__ import annotations

import numpy as np
import pandas as pd


def _evaluate_single_trade(
    df: pd.DataFrame,
    entry_idx: int,
    direction: int,
    entry_price: float,
    sl_price: float,
    tp_price: float,
    max_bars: int,
) -> tuple[int, float, int]:
    """
    獨立計算單一候選訊號從 entry_idx + 1 起的出場結果。
    回傳: (label, realized_r, exit_idx)
    """
    n = len(df)
    end_idx = min(n - 1, entry_idx + max_bars)
    risk = abs(entry_price - sl_price)
    if risk <= 1e-12:
        return 0, 0.0, entry_idx

    for j in range(entry_idx + 1, end_idx + 1):
        bar_high = df.at[j, "high"]
        bar_low = df.at[j, "low"]

        if direction == 1:
            hit_sl = bar_low <= sl_price
            hit_tp = bar_high >= tp_price
            # 同根 K 棒同時觸及 SL 與 TP 時，採保守原則先算 SL
            if hit_sl and hit_tp:
                return 0, -1.0, j
            if hit_sl:
                return 0, -1.0, j
            if hit_tp:
                r_val = (tp_price - entry_price) / risk
                return 1, float(r_val), j

        elif direction == -1:
            hit_sl = bar_high >= sl_price
            hit_tp = bar_low <= tp_price
            if hit_sl and hit_tp:
                return 0, -1.0, j
            if hit_sl:
                return 0, -1.0, j
            if hit_tp:
                r_val = (entry_price - tp_price) / risk
                return 1, float(r_val), j

    # 超過垂直時間屏障仍未觸及 SL/TP，以最後一根 K 棒收盤結算
    exit_close = df.at[end_idx, "close"]
    if direction == 1:
        r_val = (exit_close - entry_price) / risk
    else:
        r_val = (entry_price - exit_close) / risk

    label = 1 if r_val > 0 else 0
    return int(label), float(r_val), end_idx


def build_labeled_events(df: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """
    從已對齊特徵的 DataFrame 擷取候選事件（signal_dir != 0），
    獨立計算每筆標籤，並套用「最多同時持倉 N 筆（預設 3 筆）」的排他篩選。
    """
    strat_cfg = cfg.get("strategy", {})
    max_bars = int(strat_cfg.get("vertical_barrier_bars", 48))

    # 若設定檔有 max_concurrent_positions 就用它；否則若 one_position_only 為 False 則預設 3，True 則為 1
    if "max_concurrent_positions" in strat_cfg:
        max_positions = max(1, int(strat_cfg["max_concurrent_positions"]))
    elif strat_cfg.get("one_position_only", True):
        max_positions = 1
    else:
        max_positions = 3

    candidate_indices = df.index[df["signal_dir"] != 0].tolist()
    raw_events: list[dict] = []

    # 第一步：每筆候選訊號各自獨立向後推演出場 K 棒，互不干擾
    for idx in candidate_indices:
        direction = int(df.at[idx, "signal_dir"])
        entry_price = float(df.at[idx, "close"])
        sl_price = float(df.at[idx, "sl_price"])
        tp_price = float(df.at[idx, "tp_price"])

        if np.isnan(sl_price) or np.isnan(tp_price):
            continue

        label, realized_r, exit_idx = _evaluate_single_trade(
            df=df,
            entry_idx=int(idx),
            direction=direction,
            entry_price=entry_price,
            sl_price=sl_price,
            tp_price=tp_price,
            max_bars=max_bars,
        )

        row_dict = df.loc[idx].to_dict()
        row_dict["entry_idx"] = int(idx)
        row_dict["exit_idx"] = int(exit_idx)
        row_dict["label"] = int(label)
        row_dict["realized_r"] = float(realized_r)
        raw_events.append(row_dict)

    # 第二步：依時間順序套用最多同時持倉 max_positions 筆（預設 3 筆）
    accepted_events: list[dict] = []
    active_exit_indices: list[int] = []

    for ev in raw_events:
        entry_idx = ev["entry_idx"]
        exit_idx = ev["exit_idx"]

        # 釋放已經在當前進場 K 棒（含）之前平倉的倉位
        active_exit_indices = [ex for ex in active_exit_indices if ex > entry_idx]

        if len(active_exit_indices) >= max_positions:
            continue

        accepted_events.append(ev)
        active_exit_indices.append(exit_idx)

    if not accepted_events:
        return pd.DataFrame()

    events_df = pd.DataFrame(accepted_events).reset_index(drop=True)
    return events_df