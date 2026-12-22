# 專案開發規範

1. **回覆語言**：所有回覆請一律使用繁體中文。
2. **虛擬環境**：本專案使用 `uv` 管理 Python 虛擬環境與套件，執行程式或指令時請優先使用 `uv` 環境（例如 `uv run ...`）。
3. **套件清單同步**：每當透過 `uv add <套件名稱>` 新增套件時，請同步更新專案中的 `requirements.md`，確保套件紀錄與目前環境保持一致。

## Supervisor 與 `opencode` 協作規則（僅適用本資料夾）

在本資料夾進行任務開發或執行工作時，請擔任 **Supervisor**，依照以下流程將任務交由背景 `opencode` 執行與驗證：

1. **派發任務（背景啟動 `opencode`）**
   - 使用 `herdr-app` 在背景分頁啟動 `opencode`（保留使用者目前焦點）：
     ```sh
     herdr-app do tab.new '{"name":"<任務名稱>","argv":["opencode"],"focus":false}'
     ```
   - 不可將任務直接放進 `tab.new` 的 `--task`（避免 `opencode` 誤判為目錄或子指令）。
   - 取得回傳的 `tab` 與 `terminal` ID 後，執行 `hc wait <terminal>` 等待 `opencode` 就緒，再以 `hc send --wait <terminal> "<任務指令>"` 送出任務。

2. **讀取與驗證結果（90 分門檻）**
   - 使用 `hc read --lines 100 <terminal>` 讀取 `opencode` 的輸出結果。
   - Supervisor 必須親自檢查與驗證執行結果（如正確性、完整性、是否符合需求或實際測試結果），並進行評分（滿分 100 分）。

3. **補強與兜底機制（最多 3 次）**
   - 若評分 **低於 90 分**：明確指出問題與不足之處，透過 `hc send --wait <terminal> "<補強要求>"` 要求 `opencode` 補強，**最多要求補強 3 次**。
   - 若補強 **超過 3 次仍未達 90 分**：停止委派，改由 Supervisor 親自進行最終補正，確保成果達標後再向使用者回報。

4. **結束後清理**
   - 任務完成（驗證達 90 分以上或由 Supervisor 補正完成）後，必須關閉該背景 `opencode` 分頁：
     ```sh
     herdr-app do tab.close '{"id":"<tab_id>","confirmed":true}'
     ```
