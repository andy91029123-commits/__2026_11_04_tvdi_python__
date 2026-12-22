from __future__ import annotations

import numpy as np
import pandas as pd


def compute_h1_regime(
    df_h1: pd.DataFrame,
    time_col: str = "time",
    h1_period_hours: int = 1,
    ema_fast: int = 20,
    ema_slow: int = 50,
    slope_lookback: int = 3,
    atr_period: int = 14,
    swing_window: int = 3,
    range_atr_mult: float = 1.2,
    include_ema200: bool = False,
    ema_macro: int = 200,
    require_ema200_trend_align: bool = False,
) -> pd.DataFrame:
    """
    計算 H1 三分類趨勢狀態（1=漲, 0=跌, 2=盤整）。
    主邏輯以 EMA 20 / EMA 50 搭配結構與波動濾網；
    EMA 200 相關欄位與條件預設關閉，可透過參數開關。
    """
    required_cols = {time_col, "open", "high", "low", "close"}
    missing = required_cols - set(df_h1.columns)
    if missing:
        raise ValueError(f"df_h1 缺少必要欄位: {sorted(missing)}")

    df = df_h1.copy()
    df[time_col] = pd.to_datetime(df[time_col])
    df = df.sort_values(time_col).drop_duplicates(subset=[time_col], keep="last").reset_index(drop=True)

    for col in ["open", "high", "low", "close"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # 該根 H1 K 線完整收盤的時間戳（用於嚴格防範 M15 偷看未收盤 H1）
    df["h1_close_time"] = df[time_col] + pd.to_timedelta(h1_period_hours, unit="h")

    # 1. ATR（Wilder / EWM 平滑）
    prev_close = df["close"].shift(1)
    tr = pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - prev_close).abs(),
            (df["low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    df["atr_h1"] = tr.ewm(alpha=1 / atr_period, adjust=False, min_periods=atr_period).mean()

    # 2. 主邏輯：EMA Fast (20) / EMA Slow (50) 與斜率
    df["ema_fast"] = df["close"].ewm(span=ema_fast, adjust=False, min_periods=ema_fast).mean()
    df["ema_slow"] = df["close"].ewm(span=ema_slow, adjust=False, min_periods=ema_slow).mean()
    df["ema_spread_atr"] = (df["ema_fast"] - df["ema_slow"]) / df["atr_h1"].replace(0, np.nan)

    # 斜率以 ATR 標準化，避免不同金價水準影響門檻
    df["ema_fast_slope_atr"] = (
        (df["ema_fast"] - df["ema_fast"].shift(slope_lookback)) / df["atr_h1"].replace(0, np.nan)
    )
    df["ema_slow_slope_atr"] = (
        (df["ema_slow"] - df["ema_slow"].shift(slope_lookback)) / df["atr_h1"].replace(0, np.nan)
    )

    # 3. 結構確認（Swing High / Swing Low 需右側 swing_window 根確認，避免未來洩漏）
    if swing_window > 0:
        win_size = swing_window * 2 + 1
        rolling_max = df["high"].rolling(window=win_size, center=True, min_periods=win_size).max()
        rolling_min = df["low"].rolling(window=win_size, center=True, min_periods=win_size).min()

        raw_swing_high = np.where(df["high"] == rolling_max, df["high"], np.nan)
        raw_swing_low = np.where(df["low"] == rolling_min, df["low"], np.nan)

        # 將 swing 點位延後 swing_window 根才視為「已確認」
        df["confirmed_swing_high"] = pd.Series(raw_swing_high, index=df.index).shift(swing_window).ffill()
        df["confirmed_swing_low"] = pd.Series(raw_swing_low, index=df.index).shift(swing_window).ffill()
    else:
        df["confirmed_swing_high"] = df["high"].shift(1).rolling(10, min_periods=1).max()
        df["confirmed_swing_low"] = df["low"].shift(1).rolling(10, min_periods=1).min()

    # 4. 盤整 / 壓縮判定（EMA 糾結或高低區間狹窄）
    ema_diff_abs_atr = df["ema_spread_atr"].abs()
    is_compressed = (ema_diff_abs_atr < 0.25) & (df["ema_fast_slope_atr"].abs() < 0.15)

    # 漲勢 / 跌勢主條件（EMA 20 / 50 + 結構突破輔助）
    bull_cond = (
        (df["ema_fast"] > df["ema_slow"])
        & (df["ema_fast_slope_atr"] > 0)
        & (df["close"] >= df["ema_fast"])
        & (df["close"] >= df["confirmed_swing_low"])
        & (~is_compressed)
    )

    bear_cond = (
        (df["ema_fast"] < df["ema_slow"])
        & (df["ema_fast_slope_atr"] < 0)
        & (df["close"] <= df["ema_fast"])
        & (df["close"] <= df["confirmed_swing_high"])
        & (~is_compressed)
    )

    # 5. 可開關的 EMA 200 欄位與條件
    if include_ema200:
        df["ema_200"] = df["close"].ewm(span=ema_macro, adjust=False, min_periods=ema_macro).mean()
        df["dist_ema200_atr"] = (df["close"] - df["ema_200"]) / df["atr_h1"].replace(0, np.nan)
        df["above_ema200"] = (df["close"] > df["ema_200"]).astype("Int64")

        if require_ema200_trend_align:
            bull_cond = bull_cond & (df["close"] > df["ema_200"])
            bear_cond = bear_cond & (df["close"] < df["ema_200"])

    # 6. 輸出三分類標籤：1 = 漲勢 (Up), 0 = 跌勢 (Down), 2 = 盤整 (Range)
    df["h1_regime"] = np.select(
        [bull_cond.fillna(False), bear_cond.fillna(False)],
        [1, 0],
        default=2,
    ).astype(int)

    regime_map = {1: "up", 0: "down", 2: "range"}
    df["h1_regime_label"] = df["h1_regime"].map(regime_map)

    # 額外提供連續型趨勢強度分數（正值偏多、負值偏空、接近 0 偏盤整）
    df["h1_trend_score"] = (
        0.6 * df["ema_spread_atr"].fillna(0.0)
        + 0.4 * df["ema_fast_slope_atr"].fillna(0.0)
    ).round(4)

    # 區間寬度比值參考（可用於後續觀察盤整與突破）
    recent_range = df["high"].rolling(12, min_periods=1).max() - df["low"].rolling(12, min_periods=1).min()
    df["h1_range_atr_ratio"] = (recent_range / df["atr_h1"].replace(0, np.nan)).round(4)

    return df


def align_h1_regime_to_m15(
    df_m15_events: pd.DataFrame,
    df_h1_regime: pd.DataFrame,
    m15_time_col: str = "timestamp",
    include_ema200: bool = False,
) -> pd.DataFrame:
    """
    將已計算完成的 H1 趨勢狀態嚴格對齊到 M15 事件時間戳。
    只允許使用 h1_close_time <= m15_time 的 H1 K 線，避免前視洩漏。
    """
    m15 = df_m15_events.copy()
    m15[m15_time_col] = pd.to_datetime(m15[m15_time_col])
    m15_sorted = m15.sort_values(m15_time_col).reset_index(drop=True)

    h1_cols = [
        "h1_close_time",
        "h1_regime",
        "h1_regime_label",
        "h1_trend_score",
        "ema_spread_atr",
        "ema_fast_slope_atr",
        "h1_range_atr_ratio",
    ]
    if include_ema200:
        for col in ["ema_200", "dist_ema200_atr", "above_ema200"]:
            if col in df_h1_regime.columns:
                h1_cols.append(col)

    h1_sorted = (
        df_h1_regime[h1_cols]
        .dropna(subset=["h1_close_time"])
        .sort_values("h1_close_time")
        .reset_index(drop=True)
    )

    merged = pd.merge_asof(
        m15_sorted,
        h1_sorted,
        left_on=m15_time_col,
        right_on="h1_close_time",
        direction="backward",
    )

    # 若事件帶有交易方向欄位（例如 direction: 1 做多 / -1 做空 或 'long' / 'short'），順便計算是否順向
    if "direction" in merged.columns:
        dir_num = merged["direction"].map({"long": 1, "buy": 1, "short": -1, "sell": -1}).fillna(merged["direction"])
        dir_num = pd.to_numeric(dir_num, errors="coerce")
        regime_dir = merged["h1_regime"].map({1: 1, 0: -1, 2: 0})
        merged["is_h1_aligned"] = ((dir_num != 0) & (dir_num == regime_dir)).astype(int)

    return merged