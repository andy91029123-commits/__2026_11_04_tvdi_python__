from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Optional

import MetaTrader5 as mt5
import pandas as pd

logger = logging.getLogger(__name__)

# 將設定檔中的時間框架字串映射到 MetaTrader 5 的內建常數
TF_MAP = {
    "M15": mt5.TIMEFRAME_M15,
    "H1": mt5.TIMEFRAME_H1,
}


@dataclass(frozen=True)
class SymbolSpec:
    """封裝交易商品在 MT5 的報價精度、手數規則與停損距離限制。"""

    name: str
    digits: int
    point: float
    trade_tick_size: float
    trade_tick_value: float
    volume_min: float
    volume_max: float
    volume_step: float
    contract_size: float
    stops_level: int


class MT5Client:
    """封裝與 MetaTrader 5 終端機互動的常用查詢與連線操作。"""

    def __init__(self, symbol: str = "XAUUSDm", magic: int = 20261213) -> None:
        # 目標交易商品名稱與 EA/策略專屬 Magic Number，用於區分本策略的單與成交紀錄
        self.symbol = symbol
        self.magic = magic

    def connect(self) -> None:
        """初始化 MT5 連線，並確保目標商品已啟用與顯示。"""
        if not mt5.initialize():
            raise RuntimeError(f"MT5 initialize() failed: {mt5.last_error()}")
        info = mt5.symbol_info(self.symbol)
        if info is None:
            raise RuntimeError(f"Symbol {self.symbol} not found in MT5.")
        # 若商品尚未在市場報價（Market Watch）顯示，嘗試自動訂閱啟用
        if not info.visible:
            if not mt5.symbol_select(self.symbol, True):
                raise RuntimeError(f"Failed to select symbol {self.symbol}.")
        logger.info("Connected to MT5 terminal. Symbol %s ready.", self.symbol)

    def shutdown(self) -> None:
        """關閉與 MT5 終端機的連線。"""
        mt5.shutdown()

    def get_symbol_spec(self) -> SymbolSpec:
        """取得目前商品的最新規格資料，供手數計算與 SL/TP 驗證使用。"""
        info = mt5.symbol_info(self.symbol)
        if info is None:
            raise RuntimeError(f"Cannot fetch symbol_info for {self.symbol}")
        return SymbolSpec(
            name=info.name,
            digits=info.digits,
            point=info.point,
            trade_tick_size=info.trade_tick_size,
            trade_tick_value=info.trade_tick_value,
            volume_min=info.volume_min,
            volume_max=info.volume_max,
            volume_step=info.volume_step,
            contract_size=info.trade_contract_size,
            stops_level=info.trade_stops_level,
        )

    def fetch_closed_bars(self, timeframe: str, count: int) -> pd.DataFrame:
        """抓取指定週期的已收盤 K 線資料（排除目前仍在跳動中的最新 K 棒）。"""
        tf = TF_MAP[timeframe]
        # start_pos=1 表示從前一筆已收盤 K 線往前抓 count 根，避免抓到尚未收盤的第 0 根
        rates = mt5.copy_rates_from_pos(self.symbol, tf, 1, count)
        if rates is None or len(rates) == 0:
            raise RuntimeError(f"Failed to fetch {timeframe} bars: {mt5.last_error()}")

        df = pd.DataFrame(rates)
        # MT5 時間戳記為秒級 Unix 時間，統一轉為 UTC 時區
        df["open_time"] = pd.to_datetime(df["time"], unit="s", utc=True)
        delta = pd.Timedelta(minutes=15 if timeframe == "M15" else 60)
        df["close_time"] = df["open_time"] + delta
        df = df.rename(columns={"tick_volume": "volume"})

        # 保留標準化欄位，並依 close_time 去重與由舊到新排序
        cols = ["open_time", "close_time", "open", "high", "low", "close", "volume", "spread"]
        df = df[cols].drop_duplicates(subset=["close_time"]).sort_values("close_time").reset_index(drop=True)
        return df

    def has_open_position_or_order(self) -> bool:
        """檢查該商品目前是否有未平倉部位或未成交掛單。"""
        positions = mt5.positions_get(symbol=self.symbol)
        if positions is not None and len(positions) > 0:
            return True
        orders = mt5.orders_get(symbol=self.symbol)
        if orders is not None and len(orders) > 0:
            return True
        return False

    def get_last_closed_deal_time(self) -> Optional[pd.Timestamp]:
        """查詢近 7 天內本策略（相同 magic）最近一筆出場成交的 UTC 時間。"""
        now = pd.Timestamp.now(tz="UTC")
        start = now - pd.Timedelta(days=7)
        deals = mt5.history_deals_get(start.to_pydatetime(), now.to_pydatetime(), group=f"*{self.symbol}*")
        if not deals:
            return None

        # 只篩選屬於本策略 magic 且為出場（DEAL_ENTRY_OUT）的成交紀錄
        exit_deals = [d for d in deals if d.entry == mt5.DEAL_ENTRY_OUT and d.magic == self.magic]
        if not exit_deals:
            return None

        latest_ts = max(d.time for d in exit_deals)
        return pd.to_datetime(latest_ts, unit="s", utc=True)

    def get_daily_realized_pnl(self) -> float:
        """計算今天 UTC 零點至今本策略（相同 magic）的已實現損益總和（含庫存息與手續費）。"""
        now = pd.Timestamp.now(tz="UTC")
        day_start = now.floor("D")
        deals = mt5.history_deals_get(day_start.to_pydatetime(), now.to_pydatetime(), group=f"*{self.symbol}*")
        if not deals:
            return 0.0
        return float(sum(d.profit + d.swap + d.commission for d in deals if d.magic == self.magic))

    def get_account_equity(self) -> float:
        """取得目前 MT5 帳戶淨值（Equity），供動態手數與每日虧損風控計算。"""
        acc = mt5.account_info()
        if acc is None:
            raise RuntimeError("Failed to retrieve MT5 account_info.")
        return float(acc.equity)

    def get_current_tick(self):
        """取得目前商品的最新即時報價（bid / ask 等）。"""
        tick = mt5.symbol_info_tick(self.symbol)
        if tick is None:
            raise RuntimeError(f"Failed to retrieve tick for {self.symbol}")
        return tick