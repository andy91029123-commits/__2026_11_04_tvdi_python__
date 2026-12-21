# 課堂練習密碼規則檢查函式任務清單（TASKS）

依據 [PLAN.md](file:///Users/roberthsu2003/Documents/暫存資料夾/2026_11_04_tvdi_python/2026_12_21_下午/PLAN.md) 編號拆解以下具體任務：

- [x] T1（對應 P1.1）：更新 `2026_12_21_下午/password_validator.py`，將長度檢查改為至少 9 個字元（`len(password) >= 9`），並維持明確 ASCII 範圍檢查（`'A' <= ch <= 'Z'`、`'a' <= ch <= 'z'`、`'0' <= ch <= '9'`）與其他字元計入長度
- [x] T2（對應 P2.1）：更新 `2026_12_21_下午/test_password_validator.py`，依據新版 `SPEC.md` 更新 `TC-01` 至 `TC-12` 全部 12 條測試案例與註解
- [x] T3（對應 P3.1）：執行 `uv run python -m unittest discover -s 2026_12_21_下午 -v`，確認 12 條測試 100% 通過（0 失敗）
- [x] T4（對應 P3.2）：Supervisor 進行程式碼與測試驗收、給出評分、更新 `PLAN.md` 與 `TASKS.md` 為已完成、關閉 `opencode` pane 並發送 Telegram 完成通知
