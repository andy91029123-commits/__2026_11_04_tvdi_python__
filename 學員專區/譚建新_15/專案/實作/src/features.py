from __future__ import annotations

import numpy as np
import pandas as pd

# FEATURE_COLUMNS = [
#     # H1 Bias & Context
#     "h1_bias",
#     "h1_ema20_50_diff_atr",
#     "h1_close_ema50_atr",
#     "h1_rsi14",
#     "h1_macd_hist_atr",
#     "h1_atr_pct",
#     "h1_dist_res_atr",
#     "h1_dist_sup_atr",
#     # M15 Momentum & Oscillators
#     "m15_ret_1",
#     "m15_ret_4",
#     "m15_rsi14",
#     "m15_rsi14_slope",
#     "m15_stoch_k",
#     "m15_stoch_d",
#     "m15_macd_hist_atr",
#     "m15_macd_hist_slope",
#     # M15 Volatility & Candle Microstructure
#     "m15_atr_pct",
#     "m15_range_atr",
#     "m15_body_ratio",
#     "m15_upper_wick_ratio",
#     "m15_lower_wick_ratio",
#     "m15_spread_ratio",
#     "m15_vol_ratio",
#     "hour_sin",
#     "hour_cos",
#     # SMC / Structure Geometry
#     "sweep_depth_atr",
#     "mss_strength_atr",
#     "ifvg_width_atr",
#     "ifvg_age_bars",
#     "dist_to_ifvg_edge_atr",
#     "sl_dist_atr",
#     "effective_rr",
# ]

FEATURE_COLUMNS = [
    # 時段週期
    "hour_cos",
    "hour_sin",
    # 結構與回踩型態
    "sweep_depth_atr",
    "ifvg_width_atr",
    "mss_strength_atr",
    "m15_lower_wick_ratio",
    "m15_body_ratio",
    # 擺盪與動能
    "m15_stoch_k",
    "m15_macd_hist_atr",
    # 高時區背景與風控
    "h1_ema20_50_diff_atr",
    "h1_dist_sup_atr",
    "sl_dist_atr",
]

def _compute_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
    prev_close = df["close"].shift(1)
    tr = pd.concat(
        [
            df["high"] - df["low"],
            (df["high"] - prev_close).abs(),
            (df["low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return tr.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()


def _compute_rsi(series: pd.Series, period: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0.0).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    loss = (-delta.clip(upper=0.0)).ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    rs = gain / loss.replace(0.0, np.nan)
    return 100.0 - (100.0 / (1.0 + rs))


def _compute_stoch_kd(df: pd.DataFrame, k_period: int = 14, d_period: int = 3) -> tuple[pd.Series, pd.Series]:
    low_min = df["low"].rolling(k_period, min_periods=k_period).min()
    high_max = df["high"].rolling(k_period, min_periods=k_period).max()
    denom = (high_max - low_min).replace(0.0, np.nan)
    k = 100.0 * (df["close"] - low_min) / denom
    d = k.rolling(d_period, min_periods=d_period).mean()
    return k, d


def _compute_macd_hist(series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.Series:
    ema_fast = series.ewm(span=fast, adjust=False).mean()
    ema_slow = series.ewm(span=slow, adjust=False).mean()
    macd_line = ema_fast - ema_slow
    signal_line = macd_line.ewm(span=signal, adjust=False).mean()
    return macd_line - signal_line


def _causal_swings(df: pd.DataFrame, left: int = 3, right: int = 2) -> tuple[pd.Series, pd.Series]:
    """
    Leak-free swing high/low detection.
    A pivot at index (i - right) is confirmed ONLY at index i after `right` closed bars.
    """
    n = len(df)
    highs = df["high"].to_numpy()
    lows = df["low"].to_numpy()
    confirmed_sh = np.full(n, np.nan)
    confirmed_sl = np.full(n, np.nan)

    for i in range(left + right, n):
        pivot = i - right
        win_h = highs[pivot - left : i + 1]
        win_l = lows[pivot - left : i + 1]
        if highs[pivot] == np.max(win_h):
            confirmed_sh[i] = highs[pivot]
        if lows[pivot] == np.min(win_l):
            confirmed_sl[i] = lows[pivot]

    return pd.Series(confirmed_sh, index=df.index).ffill(), pd.Series(confirmed_sl, index=df.index).ffill()


def compute_h1_features(df_h1: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    df = df_h1.copy()
    atr = _compute_atr(df, 14)
    ema20 = df["close"].ewm(span=20, adjust=False).mean()
    ema50 = df["close"].ewm(span=50, adjust=False).mean()
    rsi14 = _compute_rsi(df["close"], 14)
    macd_hist = _compute_macd_hist(df["close"])

    sh, sl = _causal_swings(df, cfg["strategy"]["swing_left"], cfg["strategy"]["swing_right"])
    lookback = cfg["strategy"]["htf_structure_lookback"]
    htf_res = df["high"].rolling(lookback, min_periods=10).max()
    htf_sup = df["low"].rolling(lookback, min_periods=10).min()

    # 1H Direction Bias: +1 Bullish, -1 Bearish, 0 Neutral
    bull_cond = (ema20 > ema50) & (df["close"] > ema50) & (df["close"] > sl)
    bear_cond = (ema20 < ema50) & (df["close"] < ema50) & (df["close"] < sh)
    h1_bias = np.where(bull_cond, 1, np.where(bear_cond, -1, 0))

    out = pd.DataFrame(
        {
            "h1_close_time": df["close_time"],
            "h1_atr": atr,
            "h1_bias": h1_bias,
            "h1_ema20_50_diff_atr": (ema20 - ema50) / atr,
            "h1_close_ema50_atr": (df["close"] - ema50) / atr,
            "h1_rsi14": rsi14,
            "h1_macd_hist_atr": macd_hist / atr,
            "h1_atr_pct": atr / df["close"],
            "h1_res_level": htf_res,
            "h1_sup_level": htf_sup,
            "h1_dist_res_atr": (htf_res - df["close"]) / atr,
            "h1_dist_sup_atr": (df["close"] - htf_sup) / atr,
        }
    )
    return out


def build_aligned_dataset(df_m15: pd.DataFrame, df_h1: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """
    Builds leak-free M15 + H1 aligned dataset and detects:
    1) 1H Bias
    2) 15M Liquidity Sweep
    3) 15M Market Structure Shift (MSS)
    4) 15M Retest of Inverse FVG (iFVG) holding without break
    """
    h1_feat = compute_h1_features(df_h1, cfg)
    m15 = df_m15.copy().sort_values("close_time").reset_index(drop=True)

    # Strict backward merge: M15 bar only sees H1 bars whose close_time <= M15 close_time
    df = pd.merge_asof(
        m15,
        h1_feat.sort_values("h1_close_time"),
        left_on="close_time",
        right_on="h1_close_time",
        direction="backward",
    )

    atr = _compute_atr(df, 14)
    df["m15_atr"] = atr
    df["m15_ret_1"] = np.log(df["close"] / df["close"].shift(1))
    df["m15_ret_4"] = np.log(df["close"] / df["close"].shift(4))
    df["m15_rsi14"] = _compute_rsi(df["close"], 14)
    df["m15_rsi14_slope"] = df["m15_rsi14"] - df["m15_rsi14"].shift(3)
    df["m15_stoch_k"], df["m15_stoch_d"] = _compute_stoch_kd(df, 14, 3)

    macd_hist = _compute_macd_hist(df["close"])
    df["m15_macd_hist_atr"] = macd_hist / atr
    df["m15_macd_hist_slope"] = df["m15_macd_hist_atr"] - df["m15_macd_hist_atr"].shift(2)

    df["m15_atr_pct"] = atr / df["close"]
    bar_range = (df["high"] - df["low"]).replace(0.0, np.nan)
    df["m15_range_atr"] = bar_range / atr
    df["m15_body_ratio"] = (df["close"] - df["open"]).abs() / bar_range
    df["m15_upper_wick_ratio"] = (df["high"] - df[["open", "close"]].max(axis=1)) / bar_range
    df["m15_lower_wick_ratio"] = (df[["open", "close"]].min(axis=1) - df["low"]) / bar_range
    df["m15_spread_ratio"] = df["spread"] / df["spread"].rolling(20, min_periods=5).mean()
    df["m15_vol_ratio"] = df["volume"] / df["volume"].rolling(20, min_periods=5).mean()

    hour = df["close_time"].dt.hour + df["close_time"].dt.minute / 60.0
    df["hour_sin"] = np.sin(2 * np.pi * hour / 24.0)
    df["hour_cos"] = np.cos(2 * np.pi * hour / 24.0)

    sh, sl = _causal_swings(df, cfg["strategy"]["swing_left"], cfg["strategy"]["swing_right"])
    df["m15_sh"] = sh
    df["m15_sl"] = sl

    n = len(df)
    signal_dir = np.zeros(n, dtype=int)
    sweep_depth_atr = np.zeros(n)
    mss_strength_atr = np.zeros(n)
    ifvg_width_atr = np.zeros(n)
    ifvg_age_bars = np.zeros(n)
    dist_to_ifvg_edge_atr = np.zeros(n)
    sl_price_arr = np.full(n, np.nan)
    tp_price_arr = np.full(n, np.nan)
    sl_dist_atr_arr = np.full(n, np.nan)
    effective_rr_arr = np.full(n, np.nan)

    bear_fvgs: list[dict] = []
    bull_fvgs: list[dict] = []

    active_long_setups: list[dict] = []
    active_short_setups: list[dict] = []
    max_active_setups = 12

    sweep_lb = cfg["strategy"]["sweep_lookback"]
    ifvg_max_age = cfg["strategy"]["ifvg_max_age"]
    sl_buf = cfg["strategy"]["sl_atr_buffer"]
    min_sl_atr = cfg["strategy"]["min_sl_atr"]
    max_sl_atr = cfg["strategy"]["max_sl_atr"]
    target_rr = cfg["strategy"]["target_rr_default"]
    min_rr = cfg["strategy"]["min_rr_allowed"]
    htf_clear = cfg["strategy"]["htf_structure_clearance_atr"]

    for i in range(30, n):
        curr_atr = df.at[i, "m15_atr"]
        h1_atr = df.at[i, "h1_atr"]
        if np.isnan(curr_atr) or curr_atr <= 0 or np.isnan(h1_atr) or h1_atr <= 0:
            continue

        o, h, l, c = df.at[i, "open"], df.at[i, "high"], df.at[i, "low"], df.at[i, "close"]
        prev_sl = df.at[i - 1, "m15_sl"]
        prev_sh = df.at[i - 1, "m15_sh"]

        # Record newly formed 3-candle FVGs at bar i (using i-2, i-1, i)
        if df.at[i, "high"] < df.at[i - 2, "low"]:
            bear_fvgs.append({"low": df.at[i, "high"], "high": df.at[i - 2, "low"], "idx": i})
        if df.at[i, "low"] > df.at[i - 2, "high"]:
            bull_fvgs.append({"low": df.at[i - 2, "high"], "high": df.at[i, "low"], "idx": i})

        bear_fvgs = [g for g in bear_fvgs if i - g["idx"] <= 24]
        bull_fvgs = [g for g in bull_fvgs if i - g["idx"] <= 24]

        # ---------------- LONG PIPELINE (PARALLEL SETUPS) ----------------
        if not np.isnan(prev_sl) and l < prev_sl and c > prev_sl:
            active_long_setups.append(
                {
                    "stage": 1,
                    "sweep_low": l,
                    "sweep_idx": i,
                    "prev_sl_ref": prev_sl,
                    "mss_idx": -1,
                    "mss_level": prev_sh,
                    "ifvg_low": np.nan,
                    "ifvg_high": np.nan,
                    "ifvg_idx": -1,
                }
            )
            if len(active_long_setups) > max_active_setups:
                active_long_setups = active_long_setups[-max_active_setups:]

        next_long_setups: list[dict] = []
        for setup in active_long_setups:
            if l < setup["sweep_low"]:
                continue

            if setup["stage"] == 1:
                if i - setup["sweep_idx"] > sweep_lb:
                    continue
                if i > setup["sweep_idx"] and not np.isnan(setup["mss_level"]) and c > setup["mss_level"]:
                    inverted = [g for g in bear_fvgs if g["idx"] < i and c > g["high"]]
                    if inverted:
                        chosen = inverted[-1]
                        setup["stage"] = 2
                        setup["mss_idx"] = i
                        setup["ifvg_low"] = chosen["low"]
                        setup["ifvg_high"] = chosen["high"]
                        setup["ifvg_idx"] = i
                next_long_setups.append(setup)

            elif setup["stage"] == 2:
                if i - setup["ifvg_idx"] > ifvg_max_age or c < setup["ifvg_low"]:
                    continue
                ifvg_mid = 0.5 * (setup["ifvg_low"] + setup["ifvg_high"])
                if i > setup["mss_idx"] and l <= setup["ifvg_high"] and c >= setup["ifvg_low"]:
                    if df.at[i, "h1_bias"] == 1:
                        sl_price = setup["sweep_low"] - sl_buf * curr_atr
                        sl_dist = c - sl_price
                        sl_atr_mult = sl_dist / curr_atr
                        if min_sl_atr <= sl_atr_mult <= max_sl_atr:
                            base_tp = c + target_rr * sl_dist
                            htf_cap = df.at[i, "h1_res_level"] - htf_clear * h1_atr
                            tp_price = min(base_tp, htf_cap) if not np.isnan(htf_cap) else base_tp
                            eff_rr = (tp_price - c) / sl_dist
                            if eff_rr >= min_rr and signal_dir[i] == 0:
                                mss_idx = setup["mss_idx"]
                                ref_sl = setup["prev_sl_ref"]
                                signal_dir[i] = 1
                                sweep_depth_atr[i] = max(0.0, (ref_sl - setup["sweep_low"]) / curr_atr) if not np.isnan(ref_sl) else 0.0
                                mss_strength_atr[i] = (
                                    max(0.0, (df.at[mss_idx, "close"] - setup["mss_level"]) / curr_atr)
                                    if mss_idx >= 0
                                    else 0.0
                                )
                                ifvg_width_atr[i] = (setup["ifvg_high"] - setup["ifvg_low"]) / curr_atr
                                ifvg_age_bars[i] = float(i - setup["ifvg_idx"])
                                dist_to_ifvg_edge_atr[i] = (c - setup["ifvg_low"]) / curr_atr
                                sl_price_arr[i] = sl_price
                                tp_price_arr[i] = tp_price
                                sl_dist_atr_arr[i] = sl_atr_mult
                                effective_rr_arr[i] = eff_rr
                                continue
                next_long_setups.append(setup)

        active_long_setups = next_long_setups

        # ---------------- SHORT PIPELINE (PARALLEL SETUPS) ----------------
        if not np.isnan(prev_sh) and h > prev_sh and c < prev_sh:
            active_short_setups.append(
                {
                    "stage": 1,
                    "sweep_high": h,
                    "sweep_idx": i,
                    "prev_sh_ref": prev_sh,
                    "mss_idx": -1,
                    "mss_level": prev_sl,
                    "ifvg_low": np.nan,
                    "ifvg_high": np.nan,
                    "ifvg_idx": -1,
                }
            )
            if len(active_short_setups) > max_active_setups:
                active_short_setups = active_short_setups[-max_active_setups:]

        next_short_setups: list[dict] = []
        for setup in active_short_setups:
            if h > setup["sweep_high"]:
                continue

            if setup["stage"] == 1:
                if i - setup["sweep_idx"] > sweep_lb:
                    continue
                if i > setup["sweep_idx"] and not np.isnan(setup["mss_level"]) and c < setup["mss_level"]:
                    inverted = [g for g in bull_fvgs if g["idx"] < i and c < g["low"]]
                    if inverted:
                        chosen = inverted[-1]
                        setup["stage"] = 2
                        setup["mss_idx"] = i
                        setup["ifvg_low"] = chosen["low"]
                        setup["ifvg_high"] = chosen["high"]
                        setup["ifvg_idx"] = i
                next_short_setups.append(setup)

            elif setup["stage"] == 2:
                if i - setup["ifvg_idx"] > ifvg_max_age or c > setup["ifvg_high"]:
                    continue
                ifvg_mid = 0.5 * (setup["ifvg_low"] + setup["ifvg_high"])
                if i > setup["mss_idx"] and h >= setup["ifvg_low"] and c <= setup["ifvg_high"]:
                    if df.at[i, "h1_bias"] == -1 and signal_dir[i] == 0:
                        sl_price = setup["sweep_high"] + sl_buf * curr_atr
                        sl_dist = sl_price - c
                        sl_atr_mult = sl_dist / curr_atr
                        if min_sl_atr <= sl_atr_mult <= max_sl_atr:
                            base_tp = c - target_rr * sl_dist
                            htf_floor = df.at[i, "h1_sup_level"] + htf_clear * h1_atr
                            tp_price = max(base_tp, htf_floor) if not np.isnan(htf_floor) else base_tp
                            eff_rr = (c - tp_price) / sl_dist
                            if eff_rr >= min_rr:
                                mss_idx = setup["mss_idx"]
                                ref_sh = setup["prev_sh_ref"]
                                signal_dir[i] = -1
                                sweep_depth_atr[i] = max(0.0, (setup["sweep_high"] - ref_sh) / curr_atr) if not np.isnan(ref_sh) else 0.0
                                mss_strength_atr[i] = (
                                    max(0.0, (setup["mss_level"] - df.at[mss_idx, "close"]) / curr_atr)
                                    if mss_idx >= 0
                                    else 0.0
                                )
                                ifvg_width_atr[i] = (setup["ifvg_high"] - setup["ifvg_low"]) / curr_atr
                                ifvg_age_bars[i] = float(i - setup["ifvg_idx"])
                                dist_to_ifvg_edge_atr[i] = (setup["ifvg_high"] - c) / curr_atr
                                sl_price_arr[i] = sl_price
                                tp_price_arr[i] = tp_price
                                sl_dist_atr_arr[i] = sl_atr_mult
                                effective_rr_arr[i] = eff_rr
                                continue
                next_short_setups.append(setup)

        active_short_setups = next_short_setups

    df["signal_dir"] = signal_dir
    df["sweep_depth_atr"] = sweep_depth_atr
    df["mss_strength_atr"] = mss_strength_atr
    df["ifvg_width_atr"] = ifvg_width_atr
    df["ifvg_age_bars"] = ifvg_age_bars
    df["dist_to_ifvg_edge_atr"] = dist_to_ifvg_edge_atr
    df["sl_price"] = sl_price_arr
    df["tp_price"] = tp_price_arr
    df["sl_dist_atr"] = sl_dist_atr_arr
    df["effective_rr"] = effective_rr_arr
    return df