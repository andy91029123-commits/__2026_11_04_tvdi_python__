# 課堂練習密碼規則檢查函式實作計畫（PLAN）

依據 [SPEC.md](file:///Users/roberthsu2003/Documents/暫存資料夾/2026_11_04_tvdi_python/2026_12_21_下午/SPEC.md) 制定本實作計畫。

## 階段 1：更新密碼規則檢查函式

- [x] P1.1 更新 `2026_12_21_下午/password_validator.py` 中的 `is_valid_password(password: str) -> bool`，將長度下限調整為 `>= 9`，並維持嚴格檢查至少包含 1 個 ASCII `A`–`Z`、`a`–`z`、`0`–`9`，其他字元允許出現並計入長度

## 階段 2：更新自動化單元測試

- [x] P2.1 更新 `2026_12_21_下午/test_password_validator.py`，使用 Python 標準函式庫 `unittest` 涵蓋新版 `SPEC.md` 驗收案例表全部 12 條案例（`TC-01` 至 `TC-12`，基準長度 9 字元）

## 階段 3：測試執行與規格驗收

- [x] P3.1 透過 `uv run python -m unittest discover -s 2026_12_21_下午 -v` 執行單元測試並確認全數通過（12/12，0 失敗）
- [x] P3.2 確認範圍僅限規則檢查函式與測試，完成 Supervisor 驗收評分（>= 90 分）、進度更新、關閉 `opencode` pane 與 Telegram 完成通知
