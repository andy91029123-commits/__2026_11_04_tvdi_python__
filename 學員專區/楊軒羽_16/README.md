# 全端網站 Monorepo 架構指南

> **YouTube 展示影片**：https://youtu.be/15sQZC-zM2s

本專案為整合多項 Web 與 AI 應用的 **Monorepo**，透過 **Docker Compose 雙檔分離架構**（Production / Development）、**Profile 服務隔離**、中央 **Nginx 反向代理閘道** 與 **Cloudflare Tunnel** 進行統一編排與部署。

---

## 專案網站詳細說明

### 1. `portfolio`（個人作品集與聯絡入口網站）

- **正式公開網址**：https://shenyang.win

#### 使用的技術清單

| 類別 | 技術與工具 |
| :--- | :--- |
| **前端框架與介面** | Next.js 16（App Router & React Server Components）、React 19、TypeScript 5.6、Tailwind CSS v4、shadcn/ui（Radix UI 全套元件庫）、`framer-motion`、`lucide-react`、`next-themes`、`recharts`、`@vercel/analytics` |
| **表單驗證與伺服器邏輯** | React 19 Server Actions（`'use server'`）、`react-hook-form`、`@hookform/resolvers`、`zod` v4 |
| **資料庫與郵件服務** | Supabase（PostgreSQL + RLS 權限控管）、Resend（HTML 聯絡通知信件寄送） |
| **外部資料串接與快取** | GitHub REST API + Next.js ISR（`revalidate: 3600`）+ On-Demand Revalidation（`/api/revalidate`） |
| **容器化與部署** | Docker / Docker Compose、Nginx 反向代理、Cloudflare Tunnel |

#### 系統架構與標準開發流程之解決方法

> 本網站定位為 Monorepo 入口門戶與個人作品集展示平台（本身未直接訓練或推論機器學習模型，而是統整展示並導流至 `ai-dashboard` 與 `ai-platform`），其標準全端開發流程所採用的工程解決方法如下：

1. **首屏渲染與效能最佳化（Next.js 16 App Router + RSC）**
   - 首頁與靜態展示區塊優先採用 React Server Components（RSC）在伺服器端渲染，減少瀏覽器端 JavaScript 下載量，兼顧 SEO 檢索與首屏載入速度。
2. **外部專案資料串接與增量快取（GitHub REST API + ISR）**
   - 專案列表頁透過 `fetch` 串接 GitHub REST API 並設定 `revalidate: 3600` 實現每小時增量靜態再生（ISR），同時提供 `/api/revalidate` 按需清除快取端點與本地 `mockRepos` 降級備援資料。
3. **前後端雙重驗證與無端點變更（Zod + React 19 Server Actions）**
   - 聯絡表單結合 `react-hook-form` 與 `zod`（v4）驗證姓名、Email、電話與訊息長度，並透過 React 19 Server Actions（`submitContactForm`）直接在伺服器端執行資料寫入，無需額外維護傳統 REST API 路由。
4. **資料持久化與最小權限隔離（Supabase PostgreSQL + RLS）**
   - 聯絡訊息儲存於 `contact_messages` 資料表，並透過 Supabase Row Level Security（RLS）僅開放 `anon` / `authenticated` 角色進行 `INSERT`，完全封鎖公開 `SELECT`、`UPDATE`、`DELETE`，防止訪客資料外洩。
5. **非同步郵件通知與現代化介面（Resend + Tailwind CSS v4）**
   - 訊息寫入資料庫後透過 Resend 寄送格式化 HTML 通知信件；介面採用 Tailwind CSS v4、shadcn/ui 與 Framer Motion 打造深淺色主題切換與響應式排版。

---

### 2. `ai-dashboard`（AI 客戶流失預測與營運遙測儀表板）

- **正式公開網址**：https://ai-dashboard.shenyang.win

#### 使用的技術清單

| 類別 | 技術與工具 |
| :--- | :--- |
| **前端框架與介面** | Next.js 16.4.3、React 19.3.1、TypeScript 5.7.3、Tailwind CSS v4、shadcn/ui、`@base-ui/react`、`lucide-react`、`zod`、`@vercel/analytics`、`pnpm@12.3.4` |
| **後端 API 框架** | FastAPI、Uvicorn、Pydantic v2 |
| **機器學習與資料處理** | `scikit-learn`（`LogisticRegression`、`DictVectorizer`、`StandardScaler`、`Pipeline`、`StratifiedKFold`、`train_test_split`、`cross_val_predict`） |
| **模型評估指標** | ROC AUC（`roc_auc_score`）、Accuracy（`accuracy_score`）、Brier Score（`brier_score_loss`）、機率分桶校準表 |
| **資料來源** | Kaggle Telco Customer Churn（`WA_Fn-UseC_-Telco-Customer-Churn.csv`） |
| **生成式 AI（營運摘要）** | Anthropic Claude（`claude-sonnet-5-5`、`claude-sonnet-5`、`claude-sonnet-4-6`）、OpenAI（`gpt-4o`）、本機 Ollama（`qwen2.5:3b`） |
| **資料庫與遙測紀錄** | SQLite（`backend/data/modelops.db`，保存 ModelOps 呼叫紀錄與客戶挽留工作佇列） |
| **容器化與部署** | Docker / Docker Compose、Nginx 反向代理、Cloudflare Tunnel |

#### 機器學習模型產生的標準流程步驟與解決方法

1. **資料蒐集與載入（Data Collection & Ingestion）**
   - 採用真實的 Kaggle Telco Customer Churn 資料集（`WA_Fn-UseC_-Telco-Customer-Churn.csv`），透過 `csv.DictReader` 逐筆讀取客戶紀錄，並過濾缺少 `customerID` 或數值解析失敗的異常資料。
2. **資料清理與特徵工程（Data Cleaning & Feature Engineering）**
   - 透過 `build_features` 萃取 7 項核心預測特徵：
     - **數值特徵**：`tenure`（在網月數）、`monthly_charges`（月費）。
     - **布林正規化特徵**：`senior_citizen` 透過 `_is_senior` 將 `"1"` / `"Yes"` / `"True"` 等異質格式統一轉換為 `1.0` 或 `0.0`。
     - **類別特徵**：`contract`（合約類型）、`internet_service`（網路服務）、`payment_method`（付款方式）、`paperless_billing`（無紙化帳單）。
   - 將目標欄位 `Churn` 轉換為二元分類標籤（`1` / `0`）。
3. **特徵編碼與標準化管線（Preprocessing Pipeline）**
   - 使用 `scikit-learn` 的 `make_pipeline` 串接三個步驟：
     1. `DictVectorizer(sparse=False)`：自動將文字類別特徵轉換為 One-Hot 編碼。
     2. `StandardScaler()`：對所有特徵進行標準化縮放，消除不同數值量綱對模型權重的影響。
     3. `LogisticRegression(max_iter=1000)`：以邏輯迴歸作為分類器，天然輸出具備機率意義的預測值，無需額外硬調校準。
4. **資料切分與交叉驗證（Data Splitting & Cross-Validation）**
   - **分層抽樣切分**：使用 `train_test_split(..., test_size=0.2, stratify=labels, random_state=42)` 依實際流失比例保留 20% 測試集與 80% 訓練集，確保評估結果客觀且可重現。
   - **5 折分層交叉驗證（Out-of-Fold）**：使用 `StratifiedKFold(n_splits=5, shuffle=True, random_state=42)` 搭配 `cross_val_predict(..., method="predict_proba")` 計算每位歷史客戶的「交叉驗證外」預測機率，避免模型「自己預測自己」造成指標灌水。
5. **模型訓練與多維度評估（Training & Evaluation）**
   - 在未參與訓練的 20% 測試集上計算 `ROC AUC`（排序能力）、`Accuracy`（0.5 門檻準確率）、`Brier Score`（機率校準誤差）、高風險（`>= 70%`）標記人數與高風險精確率（Precision），並透過 `_calibration_table` 將預測機率分為 6 個區間比對「預測平均機率」與「實際流失比例」。
   - 評估完成後，使用全量資料重新擬合最終 `final_pipeline` 供新客戶推論使用。
6. **模型快取、服務預熱與降級備援（Deployment, Warm-up & Fallback）**
   - 透過 `@lru_cache(maxsize=1)` 快取訓練完成的模型物件，並在 FastAPI 啟動事件（`warm_up_churn_model`）中以非同步背景執行緒預熱訓練，避免首位使用者請求等待。
   - 風險分級定義為：高風險（`>= 70%`）、中風險（`40%–70%`）、低風險（`< 40%`）；若資料檔缺失或訓練失敗，系統自動降級為規則式啟發評分（`heuristic_not_calibrated`），確保 API 服務不中斷。
7. **模型維運監控與業務閉環（ModelOps & Retention Workflow）**
   - 每次呼叫 LLM 產生營運摘要時，將 Token 用量、延遲與成敗寫入 SQLite（`modelops.db`），累積達 7 筆以上即進行異常偵測；同時提供高風險客戶挽留處理佇列（`queued` → `in_progress` → `completed`）形成預測到行動的完整閉環。

---

### 3. `ai-platform`（AI 工作區與 RAG 知識庫平台）

- **正式公開網址**：https://ai-platform.shenyang.win

#### 使用的技術清單

| 類別 | 技術與工具 |
| :--- | :--- |
| **前端框架與介面** | Next.js 16.4.2、React 19.3.1、TypeScript 5.9.3、Tailwind CSS v4、Radix UI（Dialog / Slider / Tabs / Icons）、`react-markdown`、`remark-gfm`、`sonner` |
| **後端 API 框架** | FastAPI 0.156.4、Uvicorn 0.54.0、`httpx`（非同步串流 HTTP 用戶端）、Pydantic v2、`pydantic-settings` |
| **身分驗證與安全機制** | Supabase Auth（`PyJWT` + `cryptography` 驗證 JWKS `ES256`/`RS256`）、Google OAuth（`google-auth`）、HS256 訪客 JWT、FastAPI 安全標頭中介層（CSP / `X-Frame-Options` / `nosniff`）、速率限制與每日額度控管 |
| **資料庫與向量檢索** | PostgreSQL + `pgvector` 擴充套件（`psycopg`、`psycopg-pool`）、HNSW 餘弦相似度索引、Supabase Row Level Security（RLS） |
| **大語言模型與向量化** | Google Gemini API（`gemini-3.5-flash-lite` 對話串流、`gemini-embedding-001` 1536 維向量化）、本機 Ollama（`qwen2.5:3b`） |
| **文件解析與語言後處理** | `pypdf`（PDF 文字抽取）、`python-multipart`、`opencc-python-reimplemented`（`s2twp` 簡體轉台灣繁體慣用詞） |
| **容器化與部署** | Docker / Docker Compose、Nginx 反向代理、Cloudflare Tunnel |

#### 機器學習／AI 模型應用流程步驟與解決方法

> 本專案採用「**預訓練大語言模型 + RAG（檢索增強生成）+ 雙模型超參數調校比較**」架構，對應標準模型產生與推論管線各階段之解決方法如下：

1. **資料蒐集與檔案安全驗證（Data Ingestion & Validation）**
   - 支援上傳 `.pdf`、`.md`、`.txt` 格式文件；透過 `detect_mime` 驗證檔頭魔數（PDF 須為 `%PDF-` 開頭）、UTF-8 編碼與二進位空位元組過濾，並限制單檔上限 10 MB、PDF 最多 300 頁及總字元數上限 500,000，防止惡意檔案或資源耗盡。
2. **資料清理與滑動視窗切片（Text Extraction & Chunking）**
   - 使用 `pypdf` 逐頁抽取 PDF 文字（或直接解碼 Markdown/TXT），去除多餘空白行後，透過 `chunk_text` 進行固定視窗切片（`_CHUNK_SIZE = 800` 字元、相鄰切片重疊 `_CHUNK_OVERLAP = 100` 字元），避免語句在邊界被硬切斷而遺失上下文。
3. **特徵向量化／語意嵌入（Feature Extraction / Embedding）**
   - 呼叫 Gemini `gemini-embedding-001`（`batchEmbedContents`，每批上限 100 筆）將文本切片轉為語意向量。
   - 依據用途區分 `taskType`（文件入庫使用 `RETRIEVAL_DOCUMENT`、問題查詢使用 `RETRIEVAL_QUERY`）提升檢索精準度，並強制輸出與校驗 `1536` 維向量。
4. **向量索引建置與儲存（Vector Indexing & Storage）**
   - 將切片文字與 1536 維向量寫入 PostgreSQL `pgvector`（`extensions.vector(1536)`），建立 **HNSW 索引**（`vector_cosine_ops`）加速高維餘弦相似度搜尋，並搭配 RLS 與 `user_id` 隔離各使用者的私有知識庫。
5. **語意檢索與提示詞增強（Retrieval & Prompt Augmentation / RAG）**
   - 對話啟用知識庫時，先將使用者問題向量化，透過餘弦距離運算子（`<=>`）檢索最相近的 Top-K（`_RAG_TOP_K = 4`）文件切片，組裝為 `<參考資料>` 區塊注入至最近 20 筆歷史對話（`_HISTORY_LIMIT = 20`）的最後一則訊息中，引導模型優先依據文件內容回答。
6. **模型推論、超參數調校與備援切換（Inference, Hyperparameter Tuning & Fallback）**
   - **模型調校比較（`/api/tuning/compare`）**：透過 `asyncio.Queue` 平行串流呼叫雲端 `gemini-3.5-flash-lite` 與本機 `ollama`（`qwen2.5:3b`），讓使用者在同一問題與相同的 `temperature`、`max_tokens` 超參數下即時對比兩端輸出品質與延遲。
   - **自動備援機制（`stream_with_fallback`）**：預設使用 Gemini 免費層（設定 `thinkingConfig.thinkingLevel = "minimal"` 避免思考 Token 耗盡輸出額度）；若在開始輸出前遭遇 `429` 額度限制或 `5xx` 異常，自動無縫切換至本機 Ollama 接手推論。
7. **輸出後處理與系統維運控管（Post-Processing & Guardrails）**
   - **語言風格正規化**：針對本機 Ollama 偶發混入簡體字的問題，於串流緩衝區結合 `unicodedata` 標點切點與 `OpenCC("s2twp")` 即時轉為台灣繁體慣用詞。
   - **用量與速率防護**：透過 `usage_daily` 資料表與速率限制（每位使用者每分鐘 10 次、全站每分鐘 30 次、每日 Token 與上傳次數上限）控管推論成本與系統穩定性。

---

## 系統架構與服務總覽

### 流量與依賴架構

```mermaid
flowchart LR
    Client["External / Local Client"] --> CF["cloudflared (Cloudflare Tunnel)"]
    Client -->|":80 / :443"| GW["gateway (Nginx)"]
    CF --> GW

    GW -->|"shenyang.win / portfolio.local"| PF["portfolio (:3000)"]
    GW -->|"ai-platform.shenyang.win / ai-platform.local"| AIPF["ai-platform-frontend (:3000)"]
    GW -->|"ai-platform.*/api/"| AIPB["ai-platform-backend (:8000)"]
    GW -->|"ai-dashboard.shenyang.win / ai-dashboard.local"| AIDB_F["ai-dashboard-frontend (:3000)"]
    GW -->|"ai-dashboard.*/api/"| AIDB_B["ai-dashboard-backend (:8000)"]

    AIPF -.->|"Server Proxy"| AIPB
    AIPB -->|"Local LLM"| OLL["ollama (:11434)"]
```

### 服務矩陣

| 服務 / 專案 | Profile | 正式公開網址 | 技術棧 | 說明 |
| :--- | :--- | :--- | :--- | :--- |
| **`portfolio`** | `portfolio` | https://shenyang.win | Next.js 16 (React 19), Tailwind CSS v4, Supabase, Resend | 個人作品集與聯絡入口網站 |
| **`ai-platform`** | `ai-platform` | https://ai-platform.shenyang.win | Next.js 16 + FastAPI, Supabase (Auth / Postgres), Gemini, Ollama | AI 工作區（多模型對話、RAG、提示詞庫、JWT / Google / 訪客驗證） |
| **`ollama`** | `ai-platform` | *(內部服務)* | Ollama (`qwen2.5:3b` 預設) | 本機 LLM 推論引擎，供 `ai-platform-backend` 呼叫 |
| **`ai-dashboard`** | `ai-dashboard` | https://ai-dashboard.shenyang.win | Next.js 16 (`pnpm`) + FastAPI, scikit-learn, OpenAI / Anthropic | AI 客戶流失預測與營運遙測儀表板 |
| **`gateway`** | *(預設啟動)* | — | Nginx | 中央反向代理，負責網域分流、WebSocket 升級與 SSE 串流轉發 |
| **`cloudflared`** | *(預設啟動)* | — | Cloudflare Tunnel | 安全內網穿透對外入口（無需暴露實體主機連接埠） |

---

## 目錄結構

```text
Shen-Web/
├── docker-compose.yml          # 基礎生產環境編排（Standalone、Healthcheck、無開發埠映射）
├── docker-compose.dev.yml      # 本機開發補丁（程式碼掛載 Hot-Reload、127.0.0.1 開發埠）
├── nginx.conf                  # 中央 Nginx 反向代理與子網域路由設定
├── .env                        # 全局環境變數（TUNNEL_TOKEN、OLLAMA_CHAT_MODEL 等）
├── .gitattributes              # 強制 *.sh / Dockerfile* / *.yml / nginx.conf 使用 LF 換行
├── docker/ollama/              # Ollama 客製映像與啟動腳本
├── supabase/                   # 本機 Supabase CLI 設定
├── portfolio/                  # 主作品集專案 (Next.js)
├── ai-platform/                # AI 平台專案 (frontend/ + backend/ + supabase/ + .env.example)
└── ai-dashboard/               # AI 儀表板專案 (frontend/ + backend/)
```

---

## 環境準備與變數設定

### 前置需求
- **Docker Engine / Docker Desktop**（含 Docker Compose v2）
- 若需操作本機資料庫遷移，需安裝 **Supabase CLI**

### 環境變數檔案
啟動前請確認以下 `.env` 檔案已就緒（皆已納入 `.gitignore`，請勿提交至版本庫）：

1. **根目錄 `.env`**：設定 `TUNNEL_TOKEN`（Cloudflare Tunnel），可選 `OLLAMA_CHAT_MODEL`（預設 `qwen2.5:3b`）、`OLLAMA_HOST_PORT`（預設 `11434`）。
2. **`portfolio/.env`**：Supabase 與 Resend 等作品集所需變數。
3. **`ai-platform/.env`**：請複製 `ai-platform/.env.example` 並填入實際值：
   - **建置期變數**（Next.js 會在 `docker build` 階段內嵌）：`NEXT_PUBLIC_SUPABASE_URL`、`NEXT_PUBLIC_SUPABASE_ANON_KEY`、`NEXT_PUBLIC_GOOGLE_CLIENT_ID`、`NEXT_PUBLIC_API_BASE_URL`。
   - **執行期變數**：`DATABASE_URL`（Docker 內請使用 Supabase **Session pooler** 連線字串，避免純 IPv6 直連問題）、`SUPABASE_JWKS_URL`、`SUPABASE_JWT_ISSUER`、`APP_JWT_SECRET`（至少 32 字元隨機密鑰）、`GEMINI_API_KEY`、`CORS_ALLOWED_ORIGINS`。
4. **`ai-dashboard/.env`**：後端 LLM API 金鑰與相關設定。

---

## 本機開發指南

開發模式需同時載入 `docker-compose.yml` 與 `docker-compose.dev.yml`，並透過 `--profile` 指定欲啟動的服務群組。

### 啟動服務

```bash
# 啟動所有服務（含熱重載與本機開發埠）
docker compose -f docker-compose.yml -f docker-compose.dev.yml --profile "*" up --build -d

# 僅啟動特定專案（可替換為 portfolio / ai-platform / ai-dashboard）
docker compose -f docker-compose.yml -f docker-compose.dev.yml --profile ai-platform up --build -d
```

### 開發端點對照表

所有開發埠皆僅綁定 `127.0.0.1`：

| 專案 | 前端直連網址 | 後端 API 文件 (Swagger) | Nginx 本機網域（需設定 `hosts`） |
| :--- | :--- | :--- | :--- |
| **`portfolio`** | `http://localhost:3000` | N/A | `http://portfolio.local` |
| **`ai-platform`** | `http://localhost:3001` | `http://localhost:8000/docs` | `http://ai-platform.local` |
| **`ai-dashboard`** | `http://localhost:3002` | `http://localhost:8002/docs` | `http://ai-dashboard.local` |

### 常用開發維運指令

```bash
# 查看即時日誌
docker compose -f docker-compose.yml -f docker-compose.dev.yml --profile "*" logs -f

# 停止並移除開發容器與孤兒網路
docker compose -f docker-compose.yml -f docker-compose.dev.yml --profile "*" down --remove-orphans

# 修改 Dockerfile 後強制無快取重建
docker compose -f docker-compose.yml -f docker-compose.dev.yml --profile "*" build --no-cache
```

---

## 正式環境部署

正式部署**不可載入 `docker-compose.dev.yml`**，且須同時傳入 `.env` 與 `ai-platform/.env`，確保 Next.js 建置期可正確讀取 `NEXT_PUBLIC_*` 變數：

```bash
# 若先前曾執行過開發模式，請先清除開發容器
docker compose -f docker-compose.yml -f docker-compose.dev.yml --profile "*" down --remove-orphans

# 建置並啟動正式環境
docker compose --env-file .env --env-file ai-platform/.env --profile "*" up --build -d
```

### 正式環境維運指令

```bash
# 僅驗證映像檔建置
docker compose --env-file .env --env-file ai-platform/.env --profile "*" build

# 檢查各服務與 Healthcheck 狀態
docker compose --profile "*" ps

# 檢視中央 Nginx 閘道器日誌
docker compose --profile "*" logs -f gateway

# 停止所有服務
docker compose --profile "*" down --remove-orphans
```

> **啟動順序**：各服務皆透過 `healthcheck` 串接依賴：`ollama` → `ai-platform-backend` → `ai-platform-frontend`；`ai-dashboard-backend` → `ai-dashboard-frontend`。首次啟動 `ollama` 時會在背景拉取 `OLLAMA_CHAT_MODEL`，需稍候片刻。

---

## 重要架構規範與疑難排解

- **為何 `docker compose up -d` 沒有啟動應用服務？**
  所有應用服務皆設有 `profiles` 隔離，執行時必須加上 `--profile "*"` 或指定單一 profile（如 `--profile portfolio`）。
- **`.local` 網域無法連線**
  請確認本機 `hosts`（Windows：`C:\Windows\System32\drivers\etc\hosts`；Linux/macOS：`/etc/hosts`）已加入：
  `127.0.0.1 portfolio.local ai-platform.local ai-dashboard.local`
- **Windows 環境下 Ollama 出現 `exec /entrypoint.sh: no such file or directory`**
  此為 CRLF 換行問題。專案已於 `.gitattributes` 強制相關腳本使用 LF，若仍發生請執行 `git add --renormalize .` 後執行 `docker compose build --no-cache ollama`。
- **`ai-platform` 認證與重設密碼設定**
  - **登入驗證**：前後端必須指向同一個 Supabase 專案（檢查 `NEXT_PUBLIC_SUPABASE_URL`、`SUPABASE_JWKS_URL`、`SUPABASE_JWT_ISSUER` 與 `DATABASE_URL`）。
  - **忘記密碼（OTP 驗證碼流程）**：請至 Supabase Dashboard → **Authentication → Email Templates → Reset Password**，將範本改為顯示 `{{ .Token }}`；並於 **URL Configuration → Redirect URLs** 加入實際前端來源網址。
  - **訪客登入**：由後端以 `APP_JWT_SECRET` 簽發系統 JWT（預設 12 小時有效），所有訪客共用展示帳號資料，請勿存放敏感資訊。
  - **提示詞庫限制**：前後端皆限制最多儲存 10 筆，超過時後端回傳 HTTP `409`。
- **靜態資源授權**
  `ai-platform/frontend/public/bg-light.jpg` 與 `bg-dark.jpg` 採用 Unsplash 授權，可免費商用。
