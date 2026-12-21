from __future__ import annotations

import json
import logging
import math
import sys
import time
from pathlib import Path

# 確保專案根目錄在 sys.path 中，以便順利匯入 src 模組
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

# 確保 logs 目錄存在，供即時執行日誌與推論稽核檔使用
Path("logs").mkdir(parents=True, exist_ok=True)

import joblib
import MetaTrader5 as mt5
import numpy as np
import pandas as pd
import yaml

from src.features import FEATURE_COLUMNS, build_aligned_dataset
from src.mt5_connector import MT5Client, SymbolSpec

# 同時輸出日誌到終端機與 logs/live_execution.log
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("logs/live_execution.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)


def calculate_lot_size(
    equity: float,
    risk_pct: float,
    entry_price: float,
    sl_price: float,
    spec: SymbolSpec,
) -> float:
    """依帳戶淨值、單筆風險比例與停損距離計算合規下單手數。"""
    sl_distance = abs(entry_price - sl_price)
    if sl_distance <= 0 or spec.trade_tick_size <= 0 or spec.trade_tick_value <= 0:
        return 0.0

    # 本筆交易允許承受的最大虧損金額
    risk_money = equity * risk_pct
    # 1 標準手在目前停損距離下的預估虧損金額
    loss_per_lot = (sl_distance / spec.trade_tick_size) * spec.trade_tick_value
    if loss_per_lot <= 0:
        return 0.0

    # 依手數步進（volume_step）向下取整，並限制在最小／最大手數區間內
    raw_lots = risk_money / loss_per_lot
    stepped_lots = math.floor(raw_lots / spec.volume_step) * spec.volume_step
    lots = max(spec.volume_min, min(spec.volume_max, round(stepped_lots, 4)))
    return lots if stepped_lots >= spec.volume_min else 0.0


def check_feature_drift(row: pd.Series, feature_stats: dict, z_alert: float = 3.0) -> list[str]:
    """比對即時特徵與訓練期均值／標準差，找出 z-score 超過門檻的特徵。"""
    drifted = []
    for col, stats in feature_stats.items():
        val = float(row[col])
        z = abs((val - stats["mean"]) / max(stats["std"], 1e-8))
        if z > z_alert:
            drifted.append(f"{col}(z={z:.2f})")
    return drifted


def send_market_order(
    symbol: str,
    direction: int,
    lots: float,
    sl_price: float,
    tp_price: float,
    spec: SymbolSpec,
    magic: int,
    deviation: int,
) -> bool:
    """驗證经纪商 stops_level 限制後，送出 MT5 市價單。"""
    tick = mt5.symbol_info_tick(symbol)
    if tick is None:
        logger.error("Tick unavailable for %s", symbol)
        return False

    order_type = mt5.ORDER_TYPE_BUY if direction == 1 else mt5.ORDER_TYPE_SELL
    price = tick.ask if direction == 1 else tick.bid

    # 確保 SL / TP 距離大於券商規定的最小停損點數，避免 retcode 10016
    min_stop_dist = spec.stops_level * spec.point
    if abs(price - sl_price) <= min_stop_dist or abs(tp_price - price) <= min_stop_dist:
        logger.warning("SL/TP violates broker stops_level (%s points). Order skipped.", spec.stops_level)
        return False

    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": lots,
        "type": order_type,
        "price": round(price, spec.digits),
        "sl": round(sl_price, spec.digits),
        "tp": round(tp_price, spec.digits),
        "deviation": deviation,
        "magic": magic,
        "comment": "MLOps_SMC_iFVG",
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }
    result = mt5.order_send(request)
    if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
        logger.error("Order failed: %s", result)
        return False

    logger.info(
        "ORDER EXECUTED | %s | Dir=%s | Lots=%.2f | Price=%.3f | SL=%.3f | TP=%.3f | Ticket=%s",
        symbol,
        "BUY" if direction == 1 else "SELL",
        lots,
        result.price,
        sl_price,
        tp_price,
        result.order,
    )
    return True


def run_live_loop() -> None:
    """執行即時 K 線收盤監控、模型推論、稽核寫入與風控下單主迴圈。"""
    Path("logs").mkdir(exist_ok=True)

    # Step 1: 讀取設定檔、已訓練模型與中繼資料
    with open("config.yaml", "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    model_dir = Path(cfg["mlops"]["model_dir"])
    model = joblib.load(model_dir / "production_model.joblib")
    with open(model_dir / "production_metadata.json", "r", encoding="utf-8") as f:
        meta = json.load(f)

    # Step 2: 初始化 MT5 連線與商品規格
    symbol = cfg["broker"]["symbol"]
    magic = cfg["broker"]["magic_number"]
    client = MT5Client(symbol=symbol, magic=magic)
    client.connect()
    spec = client.get_symbol_spec()

    last_processed_m15_close: pd.Timestamp | None = None
    audit_path = Path(cfg["mlops"]["log_dir"]) / "inference_audit.csv"

    logger.info("Started live M15 bar-close loop for %s (One-Position-Only enabled).", symbol)
    try:
        while True:
            # Step 3: 若已有持倉或掛單，暫停新進場並短暫休眠
            if client.has_open_position_or_order():
                time.sleep(5)
                continue

            # Step 4: 抓取最新已收盤低週期 K 線，確認是否出現新的收盤時間點
            df_m15 = client.fetch_closed_bars(cfg["timeframes"]["ltf"], cfg["timeframes"]["live_bars_m15"])
            latest_close_time = df_m15["close_time"].iloc[-1]

            if last_processed_m15_close is not None and latest_close_time <= last_processed_m15_close:
                time.sleep(3)
                continue

            # 標記此根收盤 K 線已進入處理，避免同一根 K 線重複推論
            last_processed_m15_close = latest_close_time

            # Step 5: 檢查前次平倉後的冷卻期（Cooldown）
            last_exit = client.get_last_closed_deal_time()
            if last_exit is not None:
                cooldown_td = pd.Timedelta(minutes=15 * cfg["risk"]["cooldown_bars_after_close"]) # 15*1 分鐘
                if latest_close_time - last_exit < cooldown_td:
                    logger.info("In cooldown period after previous close (%s).", last_exit)
                    continue

            # Step 6: 檢查當日已實現虧損是否達到每日最大虧損上限
            equity = client.get_account_equity()
            daily_pnl = client.get_daily_realized_pnl()
            if daily_pnl <= -equity * cfg["risk"]["daily_max_loss_pct"]:
                logger.warning("Daily loss limit hit (PnL=%.2f, Equity=%.2f). Halting new entries today.", daily_pnl, equity)
                time.sleep(30)
                continue

            # Step 7: 檢查目前報價點差是否在允許範圍內
            tick = client.get_current_tick()
            spread_points = round((tick.ask - tick.bid) / spec.point)
            if spread_points > cfg["broker"]["max_spread_points"]:
                logger.info("Spread too wide (%d > %d pts). Skipping bar.", spread_points, cfg["broker"]["max_spread_points"])
                continue

            # Step 8: 抓取高週期 K 線並對齊特徵，檢查最新一根是否有進場候選訊號
            df_h1 = client.fetch_closed_bars(cfg["timeframes"]["htf"], cfg["timeframes"]["live_bars_h1"])
            aligned = build_aligned_dataset(df_m15, df_h1, cfg)
            latest_row = aligned.iloc[-1]

            direction = int(latest_row["signal_dir"])
            if direction == 0:
                continue

            # 若最新特徵列含有缺值，跳過該次推論以避免異常
            if latest_row[FEATURE_COLUMNS].isna().any():
                logger.warning("NaN detected in latest feature vector at %s. Skipping.", latest_close_time)
                continue

            # Step 9: 檢查特徵偏移並執行模型機率推論
            drifted_cols = check_feature_drift(latest_row, meta["feature_stats"], cfg["mlops"]["drift_zscore_alert"])
            if drifted_cols:
                logger.warning("Feature drift alert at %s: %s", latest_close_time, ", ".join(drifted_cols))

            X_live = pd.DataFrame([latest_row[FEATURE_COLUMNS].to_dict()])
            win_prob = float(model.predict_proba(X_live)[0, 1])

            # Step 10: 將每次候選訊號的推論結果與風控欄位追加寫入稽核 CSV
            audit_row = pd.DataFrame(
                [
                    {
                        "close_time": str(latest_close_time),
                        "direction": direction,
                        "win_prob": win_prob,
                        "threshold": meta["prob_threshold"],
                        "spread_points": spread_points,
                        "sl_price": latest_row["sl_price"],
                        "tp_price": latest_row["tp_price"],
                        "effective_rr": latest_row["effective_rr"],
                        "drifted_features": ";".join(drifted_cols),
                    }
                ]
            )
            audit_row.to_csv(audit_path, mode="a", header=not audit_path.exists(), index=False)

            # Step 11: 判斷預測勝率是否達到進場門檻，若達標則計算手數並下單
            logger.info("Setup detected at %s | Dir=%d | Prob=%.4f (Thresh=%.2f)", latest_close_time, direction, win_prob, meta["prob_threshold"])
            if win_prob < meta["prob_threshold"]:
                continue

            entry_ref = tick.ask if direction == 1 else tick.bid
            lots = calculate_lot_size(
                equity=equity,
                risk_pct=cfg["risk"]["risk_per_trade_pct"],
                entry_price=entry_ref,
                sl_price=float(latest_row["sl_price"]),
                spec=spec,
            )
            if lots <= 0:
                logger.warning("Calculated lot size is 0 (risk too small for SL distance). Skipping.")
                continue

            send_market_order(
                symbol=symbol,
                direction=direction,
                lots=lots,
                sl_price=float(latest_row["sl_price"]),
                tp_price=float(latest_row["tp_price"]),
                spec=spec,
                magic=magic,
                deviation=cfg["broker"]["deviation_points"],
            )
    finally:
        # 程式中斷或結束時安全關閉 MT5 連線
        client.shutdown()


if __name__ == "__main__":
    run_live_loop()
    
# ```[cite: 10]

# ### 順便留意切換到 `M5` 時的兩個細節
# * 目前冷卻時間寫死為 `15 * cfg["risk"]["cooldown_bars_after_close"]` 分鐘，且 K 線變數命名為 `df_m15` / `last_processed_m15_close`；若正式改以 `M5` 跑收盤迴圈，冷卻分鐘數也建議改為依實際週期分鐘數（例如 `5` 分鐘）換算，避免冷卻時間放大三倍[cite: 10]。
# * 稽核檔 `inference_audit.csv` 目前只在 `direction != 0` 且特徵無 `NaN` 時才寫入；若想在 `src/mlops_plots.py` 看到更完整的分佈與時段熱力圖，可確認目前累積的樣本數是否足夠[cite: 10]。