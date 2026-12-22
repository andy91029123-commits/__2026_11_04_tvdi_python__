# 集成學習教學指南（Ensemble Learning）

> 給機器學習初學者的繁體中文自學文件：從生活比喻建立直覺，再到可以動手執行的 scikit-learn 範例。

## 這份文件適合誰？

- 學過基本分類模型（例如決策樹、邏輯回歸），想理解「為什麼好多模型一起投票會比較準」。
- 想在課堂或自學時，循序漸進地認識 Bagging、Boosting、Voting 與 Stacking 的同學。
- 需要搭配範例筆記本實作驗證概念的同學。

## 學習目標

讀完並完成本指南與筆記本後，你應該能：

1. 用生活化比喻說明「群眾智慧」與 Condorcet 陪審團定理的直覺。
2. 說明 Bias-Variance Tradeoff，以及 Bagging、Boosting 分別主要改善哪一邊。
3. 區分 Bagging、Random Forest、AdaBoost、Gradient Boosting、Voting 與 Stacking 的做法與取捨。
4. 用 scikit-learn 在 Wine 與 Breast Cancer 上實作並比較上述方法。
5. 看懂 5-fold 交叉驗證、特徵重要性與混淆矩陣，並用它們判斷模型表現。

## 目錄

- [1. 核心概念與生活化比喻](#1-核心概念與生活化比喻)
- [2. 偏差與變異權衡（Bias-Variance Tradeoff）](#2-偏差與變異權衡bias-variance-tradeoff)
- [3. 三大主流策略詳解](#3-三大主流策略詳解)
- [4. 方法比較表](#4-方法比較表)
- [5. 經典範例資料集介紹](#5-經典範例資料集介紹)
- [6. 常見迷思](#6-常見迷思)
- [7. 自我測驗（4 題）](#7-自我測驗4-題)
- [8. 延伸實作使用指南](#8-延伸實作使用指南)

---

## 1. 核心概念與生活化比喻

### 1.1 單一模型 vs. 一群模型

想像你要判斷一張照片是貓還是狗。你可以只請一位同學回答，也可以請班上十位同學各自判斷，再用「多數人說貓就判貓」。

單一模型像是「一位專家」：有時候很準，但他心情不好、資料看錯一點，整場比賽就輸了。集成學習（Ensemble Learning）則像是「召開一個小組討論」：先訓練很多個基礎模型（base learner），最後把大家的預測「合起來」做決定。

> **一句話定義**：集成學習是把多個基礎模型的預測組合起來，通常能比單一模型更穩定、更準確。

### 1.2 三個臭皮匠勝過一個諸葛亮

老話說「三個臭皮匠，賽過諸葛亮」。放到機器學習就是：三個各自都不完美的簡單模型，如果他們的錯誤不是完全一樣的樣子，合起來投票反而可能比一個複雜又容易過度自信的單一模型更可靠。

重點不在「人多」本身，而在三件事：

1. **每個成員都要比亂猜好一點**：如果一個模型準確率只有 40%（還不如亂猜的 50%），人越多反而越糟（見 1.4）。
2. **成員的錯誤要夠「多樣」**：大家都錯在同一批樣本上，投票也救不回來。
3. **要有合理的合併規則**：最常見是多數決投票，或用機率加權平均。

### 1.3 群眾智慧

「群眾智慧」指的是：很多普通個體的判斷合起來，有時比少數專家更準。經典例子包括：賽馬比賽中，賭客平均下注常比單一專家更接近最終賠率；維基百科由許多編輯共同維護，卻能達到相當高的資訊品質。

在機器學習裡，群眾智慧的「群眾」就是一群基礎模型。我們故意讓他們從不同的資料抽樣或不同的特徵子集出發，製造多樣性，再用投票把個別的偶然錯誤互相抵銷。

### 1.4 Condorcet 陪審團定理（直覺版）

Condorcet 陪審團定理（Condorcet's Jury Theorem）是群眾智慧背後的數學直覺：

> 假設有 N 位陪審員，每位獨立判斷「正確」的機率都是 p。若 p > 50%，隨著 N 變大，多數決正確的機率會越來越接近 100%。

用二項分布可以算出多數決正確率。舉例（各位獨立、p 相同）：

| 單一模型準確率 p | N = 1 | N = 11 | N = 21 | N = 51 | N = 101 |
| --- | --- | --- | --- | --- | --- |
| 0.4 | 0.400 | 0.247 | 0.174 | 0.074 | 0.021 |
| 0.5 | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 |
| 0.6 | 0.600 | 0.754 | 0.826 | 0.927 | 0.979 |
| 0.7 | 0.700 | 0.922 | 0.974 | 0.999 | 1.000 |

請注意三個關鍵結論：

- **p > 0.5 時，人多有幫助**：p = 0.6 的單一模型只有 60% 準確率，11 人多數決可提升到約 75%，51 人可提升到約 93%。
- **p = 0.5 時，人多沒幫助**：大家都在亂猜，多數決還是 50%。
- **p < 0.5 時，人多反而更糟**：p = 0.4 時，51 人多數決只剩約 7% 準確率，因為多數人系統性地猜錯。

> **現實提醒**：真實模型不是完全獨立的——他們常看同一份資料、犯類似的錯誤。所以集成學習真正的功夫，在於製造「多樣性」，而不是盲目增加模型數量。筆記本 Step 3 會讓你親手畫出上表背後的曲線。

### 1.5 集成學習的通用流程

```mermaid
flowchart LR
    A[訓練資料] --> B[訓練多個基礎模型]
    B --> C[各模型對新資料預測]
    C --> D[合併規則<br/>投票 / 加權 / Meta-learner]
    D --> E[最終預測]
```

接下來三大策略的差異，主要就是：基礎模型怎麼產生（平行還是序列）？合併規則是什麼？

---

## 2. 偏差與變異權衡（Bias-Variance Tradeoff）

### 2.1 欠擬合、剛剛好、過擬合

想像你為了期末考試複習：

- **欠擬合（Underfitting）**：只背了第一章，考題幾乎都答錯。模型太簡單（例如決策樹深度只有 1），連訓練資料都學不好。
- **剛剛好**：抓到題型的重點，新題目也能答對。這是我們想要的狀態。
- **過擬合（Overfitting）**：把考古題答案死背下來，連老師改了一字也慌了。模型太複雜（例如決策樹長到把每筆訓練資料都分對），訓練分數漂亮，遇到新資料卻翻車。

### 2.2 偏差（Bias）與變異（Variance）

預測誤差大致可以拆成三部分：

- **偏差（Bias）**：模型本身太「粗糙」，學不到真實規律，導致系統性地猜錯。欠擬合就是高偏差。
- **變異（Variance）**：模型太敏感，訓練資料換一批，學到的模型就大變樣。過擬合就是高變異。
- **不可約誤差（Irreducible Noise）**：資料本身的雜訊，任何模型都無法完全消除。

目標不是把偏差或變異其中一項壓到零，而是找到兩者加起來最小的平衡點。筆記本 Step 2 會讓你改變決策樹的 `max_depth`，親眼看到訓練準確率一路上升、測試準確率卻在某個點之後掉頭向下。

### 2.3 集成學習如何降低誤差

集成學習像是在偏差與變異之間「各有一招」：

| 策略 | 主要改善 | 直覺 |
| --- | --- | --- |
| Bagging / Random Forest | 降低變異 | 多棵樹各自「搖晃」，平均之後比較穩 |
| Boosting | 降低偏差 | 一個接一個修正前一個模型的錯誤 |
| Voting / Stacking | 兩者兼顧 | 把不同種類的模型合起來，取長補短 |

這個分工是理解三大策略最重要的地圖。接下來逐一拆解。

---

## 3. 三大主流策略詳解

### 3.1 Bagging 與 Random Forest

#### 什麼是 Bagging（裝袋法）？

Bagging 的全名是 Bootstrap Aggregating。做法像「裝袋抽籤」：

1. 從原始訓練資料中**有放回地抽樣**，抽出與原資料一樣多的樣本（這叫 Bootstrap 樣本）。有些樣本會被抽到多次，有些一次都沒被抽到。
2. 對每個 Bootstrap 樣本訓練一個基礎模型（常用決策樹）。
3. 預測時用多數決（分類）或平均（迴歸）合併所有模型的結果。

因為每棵樹看到的資料略有不同，樹與樹之間就會產生差異；把這麼多棵樹的結果平均，就像把很多次「搖晃」的結果平均，整體變異被沖淡了。

#### Random Forest 多做了什麼？

Random Forest 是 Bagging 的增強版，除了資料抽樣隨機之外，還加上**特徵隨機性**：每一次長樹分枝時，只從隨機挑出的少數特徵中選最佳切割點（預設 `max_features="sqrt"`）。

```mermaid
flowchart TD
    A[原始訓練資料] --> B1[Bootstrap 抽樣 1]
    A --> B2[Bootstrap 抽樣 2]
    A --> B3[Bootstrap 抽樣 N]
    B1 --> C1[訓練決策樹 1<br/>每枝只看隨機子集特徵]
    B2 --> C2[訓練決策樹 2<br/>每枝只看隨機子集特徵]
    B3 --> C3[訓練決策樹 N<br/>每枝只看隨機子集特徵]
    C1 --> D[多數決投票]
    C2 --> D
    C3 --> D
    D --> E[最終預測]
```

#### 為什麼有效？

- **降低變異**：單棵深樹的預測很不穩定，平均多棵樹後，偶然的錯誤會互相抵銷。
- **抗過擬合**：特徵隨機性讓樹之間更不一樣，單一強勢特徵也不會主導所有樹。
- **好處**：不需要太多調參即可表現不錯；平行訓練，快。
- **代價**：樹很多時模型變大、難以解釋；若基礎模型本身偏差很高（例如只用深度 1 的樹），Bagging 也救不了偏差。

```python
from sklearn.ensemble import BaggingClassifier, RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier

bagging = BaggingClassifier(
    estimator=DecisionTreeClassifier(random_state=42),
    n_estimators=50, bootstrap=True, random_state=42, n_jobs=-1,
)
random_forest = RandomForestClassifier(
    n_estimators=100, random_state=42, n_jobs=-1,
)
```

### 3.2 Boosting：AdaBoost 與 Gradient Boosting

#### Boosting 的基本精神

Boosting 採取完全不同的路線：模型**一個接一個地序列訓練**，後面的模型專門修正前面的錯誤。

```mermaid
flowchart LR
    A[訓練資料] --> B[模型 1 預測]
    B --> C[找出錯誤樣本<br/>加重權重 / 計算殘差]
    C --> D[模型 2 專攻錯誤樣本]
    D --> E[找出新的錯誤樣本]
    E --> F[模型 3 ...]
    F --> G[所有模型加權合併]
    G --> H[最終預測]
```

#### AdaBoost：讓錯誤樣本「更顯眼」

AdaBoost（Adaptive Boosting）會給每個樣本一個權重，起初大家權重相同：

1. 訓練一個弱學習器（常用深度 1 的決策樹，也就是決策樹樁）。
2. 預測錯的樣本**加重權重**，預測對的樣本**減輕權重**。
3. 下一個弱學習器會更關注被加重的難題。
4. 最後把所有弱學習器用權重加總投票，權重高的模型（過去表現好的）影響力更大。

```python
from sklearn.ensemble import AdaBoostClassifier
from sklearn.tree import DecisionTreeClassifier

adaboost = AdaBoostClassifier(
    estimator=DecisionTreeClassifier(max_depth=1, random_state=42),
    n_estimators=50, learning_rate=1.0, random_state=42,
)
```

#### Gradient Boosting：擬合「殘差」

Gradient Boosting 把每個新模型看作在修正前一個模型的**殘差**（真實值與目前預測的差距），就像梯度下降一樣，一步步把誤差「推」往正確方向：

1. 先用一個簡單預測（例如所有標籤的平均或多數類別）當起點。
2. 計算目前預測的誤差（殘差），訓練一個淺樹去擬合這些殘差。
3. 把新樹的預測乘上學習率 `learning_rate` 後加到目前預測上。
4. 重複 `n_estimators` 次，每次都修正一點點。

`learning_rate` 越小，通常需要越多棵樹，但模型越平穩、越不易過擬合；兩者要一起調整。

```python
from sklearn.ensemble import GradientBoostingClassifier

gradient_boosting = GradientBoostingClassifier(
    n_estimators=100, learning_rate=0.1, max_depth=3, random_state=42,
)
```

#### Boosting 的定位

- **主要降低偏差**：即使起點是弱學習器，序列修正也能把複雜規律一步步學出來。
- **風險**：模型會一直追著錯誤跑，遇到標籤雜訊時可能過擬合；訓練是序列的，不能平行加速，速度較慢。
- **優點**：模型通常比 Bagging 更強，適合在表現優先的場景。


### 3.3 Voting 與 Stacking

前兩種策略通常使用同一種類型的基礎模型（都是樹）。Voting 與 Stacking 則是把**不同種類**的模型放在一起：例如邏輯回歸、隨機森林與梯度提升一起上場，取長補短。

#### Voting：Hard vs. Soft

```mermaid
flowchart TD
    A[新樣本] --> B1[模型 1：邏輯回歸]
    A --> B2[模型 2：隨機森林]
    A --> B3[模型 3：梯度提升]
    B1 --> C[Hard Voting：各投一票<br/>看多數決]
    B2 --> C
    B3 --> C
    B1 --> D[Soft Voting：輸出各類別機率<br/>加權平均後取最大值]
    B2 --> D
    B3 --> D
    C --> E[最終預測]
    D --> E
```

- **Hard Voting（硬投票）**：每個模型只投一票「我認為是哪一類」，最後取票數最多者。簡單，但浪費了信心程度的資訊。
- **Soft Voting（軟投票）**：每個模型輸出各類別的機率（需要 `predict_proba`），把機率加權平均，再取平均機率最大的類別。一個「很有把握」的模型可以拉高該類別的總機率。**前提是每個基礎模型都要能輸出機率。**

```python
from sklearn.ensemble import VotingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier

estimators = [
    ("lr", LogisticRegression(max_iter=1000)),
    ("rf", RandomForestClassifier(n_estimators=100, random_state=42)),
    ("gb", GradientBoostingClassifier(n_estimators=100, random_state=42)),
]
voting_hard = VotingClassifier(estimators=estimators, voting="hard")
voting_soft = VotingClassifier(estimators=estimators, voting="soft")
```

#### Stacking：讓 Meta-learner 學會「誰比較可信」

Voting 的合併規則是固定的（人人一票或機率平均）。Stacking 更進一步：**再訓練一個模型（Meta-learner）來決定怎麼合併**。

```mermaid
flowchart TD
    A[訓練資料] --> B[交叉驗證：產生 Out-of-Fold 預測]
    B --> C1[基礎模型 1 的 OOF 預測]
    B --> C2[基礎模型 2 的 OOF 預測]
    B --> C3[基礎模型 3 的 OOF 預測]
    C1 --> D[Meta-learner 訓練<br/>輸入：各基礎模型的預測<br/>輸出：最終標籤]
    C2 --> D
    C3 --> D
    D --> E[新樣本：先經基礎模型，再經 Meta-learner]
```

關鍵細節：Meta-learner 的訓練資料**不能**直接用基礎模型在同一份訓練資料上的預測（那會讓基礎模型「背答案」，Meta-learner 誤以為它永遠正確）。正確做法是用交叉驗證產生 Out-of-Fold（OOF）預測，也就是每筆資料的預測都來自「沒見過這筆資料」的模型。scikit-learn 的 `StackingClassifier(..., cv=5)` 就幫你處理這件事。

```python
from sklearn.ensemble import StackingClassifier

stacking = StackingClassifier(
    estimators=estimators,
    final_estimator=LogisticRegression(max_iter=1000),
    cv=5,
    stack_method="predict_proba",
)
```

- **優點**：合併規則可以由資料學習，理論上最靈活。
- **代價**：訓練成本最高（要做交叉驗證），模型最難解釋，且基礎模型越多越容易過擬合。

### 3.4 三大策略一分鐘總結

| 策略 | 關鍵詞 | 訓練方式 | 主要降低 |
| --- | --- | --- | --- |
| Bagging / Random Forest | 抽樣 + 平均 | 平行 | 變異 |
| Boosting | 序列修正錯誤 | 序列 | 偏差 |
| Voting / Stacking | 異質模型合併 | 平行（Stacking 需 CV） | 視組合而定 |

---

## 4. 方法比較表

| 方法 | 訓練方式 | 基礎模型 | 對偏差／變異的影響 | 抗過擬合能力 | 訓練成本 | 適用情境 | 優點 | 缺點 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 單一決策樹 | 單一模型 | 決策樹 | 深樹：低偏差、高變異 | 弱 | 很低 | 快速探索、教學示範 | 易解釋、好上手 | 容易過擬合 |
| Bagging | 平行（Bootstrap 抽樣） | 多棵決策樹 | 顯著降低變異，偏差大致不變 | 中上 | 中 | 樹模型不穩定的場景 | 穩定、平行快 | 難解釋；無法降低偏差 |
| Random Forest | 平行（Bootstrap + 特徵隨機） | 多棵決策樹 | 顯著降低變異，偏差大致不變 | 高 | 中 | 通用分類／迴歸入門首選 | 穩健、少調參、能看特徵重要性 | 模型大、難解釋 |
| AdaBoost | 序列（錯誤加權） | 弱決策樹（樹樁） | 顯著降低偏差，變異可能上升 | 中 | 中 | 樣本量不大、要從弱學習器開始 | 從弱模型也能變強 | 對雜訊敏感、速度慢 |
| Gradient Boosting | 序列（殘差擬合） | 淺決策樹 | 顯著降低偏差 | 中（需調參） | 高 | 競賽與表現優先的場景 | 表現通常最強 | 調參多、容易過擬合 |
| Voting（Hard / Soft） | 平行（異質模型） | 任意不同模型 | 視組合而定，整體更穩 | 中上 | 中 | 手上已有幾種表現不錯的模型 | 實作簡單、容易理解 | Hard 忽略信心；Soft 需機率輸出 |
| Stacking | 平行 + 交叉驗證訓練 Meta-learner | 異質模型 + Meta-learner | 視組合與 Meta-learner 而定 | 中（需小心 OOF） | 最高 | 追求最佳表現且資料足夠 | 合併規則可由資料學習 | 訓練慢、難解釋、容易過擬合 |

> **閱讀表格的小提醒**：沒有「永遠最好」的方法。資料量、雜訊程度與你對解釋性的要求都會改變答案。筆記本 Step 7 用 5-fold 交叉驗證在兩個資料集上實際比較，這比背表格更重要。

---

## 5. 經典範例資料集介紹

本指南與筆記本全部使用 scikit-learn 內建資料集，**不需要連網下載**，適合課堂與離線環境。

| 資料集 | 樣本數 | 特徵數 | 類別數 | 類別分布 |
| --- | --- | --- | --- | --- |
| Iris（鳶尾花） | 150 | 4 | 3 | 每類 50 筆，完全平衡 |
| Wine（葡萄酒） | 178 | 13 | 3 | class_0：59、class_1：71、class_2：48 |
| Breast Cancer（乳癌診斷） | 569 | 30 | 2 | malignant（惡性）：212、benign（良性）：357 |

### 5.1 Iris：最適合第一堂課的資料集

- **背景**：由 Fisher 在 1936 年提出，量測三種鳶尾花的花萼與花瓣長寬。
- **特徵**：花萼長、花萼寬、花瓣長、花瓣寬（單位 cm）。
- **教學亮點**：資料小、特徵少、類別平衡，幾乎所有分類模型都能達到很高準確率。setosa 與其他兩類幾乎完全可分，適合先建立「分類是什麼」的直覺。
- **限制**：太簡單了——大多數模型都能拿到 95% 以上，幾乎看不出集成學習的優勢。所以本筆記本的實驗主軸改用 Wine 與 Breast Cancer。

### 5.2 Wine：集成學習的好試金石

- **背景**：義大利三種不同品種葡萄的化學分析，目標是判斷葡萄酒的品種（類別編碼為 `class_0`、`class_1`、`class_2`）。
- **特徵**：酒精含量、蘋果酸、灰分、鎂、酚類物質等 13 個化學成分。
- **教學亮點**：類別不平衡但不嚴重，特徵尺度差異大（適合討論是否要標準化）。單一決策樹容易過擬合，Random Forest、Boosting 與 Voting 之間的差異比較容易觀察到。
- **限制**：類別名稱只有編碼，沒有品種名稱，解讀結果時記得對照 `target_names`。

### 5.3 Breast Cancer：貼近真實診斷任務

- **背景**：威斯康辛乳癌診斷資料集，依據細胞核的影像特徵預測腫瘤是惡性（`malignant`）還是良性（`benign`）。
- **特徵**：細胞核半徑、紋理、周長、面積、平滑度等 30 個特徵（平均值、標準差、最大值）。
- **教學亮點**：樣本較多（569 筆），特徵較多（30 個），適合討論特徵重要性與交叉驗證；類別不平衡（惡性 212 筆 vs. 良性 357 筆），適合提醒自己不能只看準確率，還要看混淆矩陣。
- **限制**：這是教學資料，不是醫療決策工具。任何健康判斷都必須由專業醫師負責。

> **筆記本的安排**：Step 1 會載入三個資料集並比較；Step 2 至 Step 7 的實驗以 Wine（多分類）與 Breast Cancer（二分類）為主，讓你同時看到兩種任務。

---

## 6. 常見迷思

### 迷思 1：「模型越多，準確率一定越高」

**正確觀念**：只有當每個模型比亂猜好（p > 0.5）且錯誤夠多樣時，增加數量才有幫助。若基礎模型本身很差（p < 0.5），人越多越糟；若所有模型都犯一樣的錯，多加幾個也沒用。增加 `n_estimators` 到某個點後，表現通常會趨於飽和。

### 迷思 2：「集成學習永遠打敗單一模型」

**正確觀念**：不一定。資料太少、雜訊太大、或基礎模型選得不好時，集成模型可能表現不如一個調得好的單一模型。正確做法是保留單一模型作為基準（baseline），用交叉驗證比較，而不是預設集成就贏。

### 迷思 3：「Bagging 與 Boosting 只是換個名字的平行訓練」

**正確觀念**：兩者本質不同。Bagging 是**平行**的：每個模型獨立從 Bootstrap 樣本訓練，目標是降低變異。Boosting 是**序列**的：後面的模型必須等前一個模型算出錯誤後才能訓練，目標是降低偏差。

### 迷思 4：「Soft Voting 只要模型不同就能用」

**正確觀念**：Soft Voting 要求每個基礎模型都能輸出機率（`predict_proba`）。如果某個模型只有硬預測，就只能用 Hard Voting，或改用有機率輸出的版本。

### 迷思 5：「Stacking 可以直接把基礎模型的訓練預測餵給 Meta-learner」

**正確觀念**：不可以。那會造成資料外洩（leakage）——基礎模型在訓練資料上常常「背過答案」，Meta-learner 會誤判它永遠正確，實際上在新資料上表現大打折扣。必須用交叉驗證產生 Out-of-Fold 預測。

### 迷思 6：「集成模型比較容易解釋」

**正確觀念**：恰恰相反。單棵決策樹可以畫出來逐步解釋，但一百棵樹投票的結果幾乎無法用自然語言說清楚。集成學習用「可解釋性」換取「穩定與準確率」，要看特徵重要性也只能得到概略排序。

---

## 7. 自我測驗（4 題）

先不要偷看答案：全部做完後，再翻到下一節對照解析。

### 第 1 題：Condorcet 陪審團定理

假設每位陪審員獨立判斷正確的機率 p = 0.6。隨著投票人數 N 從 1 增加到 51，多數決正確的機率會如何變化？

- A. 變差，趨近 0%
- B. 保持不變，永遠是 60%
- C. 變好，趨近 100%
- D. 先變好再變差，最後回到 60%

### 第 2 題：Random Forest 與 Bagging 的差異

Random Forest 在 Bagging 的基礎上，額外加入了哪一種隨機性？

- A. 隨機打亂訓練資料的順序
- B. 每棵樹訓練時隨機挑選子集特徵
- C. 隨機刪除一半的訓練樣本
- D. 隨機改變每個樣本的標籤

### 第 3 題：Boosting 的主要作用

AdaBoost 與 Gradient Boosting 這類 Boosting 方法，主要透過序列修正錯誤來降低哪一種誤差？

- A. 變異（Variance）
- B. 偏差（Bias）
- C. 不可約誤差（Irreducible Noise）
- D. 偏差與變異都不降低，只是變慢

### 第 4 題：Hard Voting 與 Soft Voting

下列哪個描述正確？

- A. Hard Voting 需要每個模型輸出機率，Soft Voting 不需要
- B. Soft Voting 用各模型輸出機率的加權平均決定類別，Hard Voting 只看票數
- C. 兩者完全相同，scikit-learn 只是提供兩種寫法
- D. Hard Voting 只能用於二分類，Soft Voting 只能用於多分類

---

### 解答與解析

**第 1 題：C**

因為 p = 0.6 > 0.5，Condorcet 定理告訴我們：投票人數增加時，多數決正確率會上升。實際數值為 N = 1 時 60%、N = 11 時約 75%、N = 51 時約 93%，趨近 100%。若 p < 0.5，答案反而會趨近 0%；這正是 A 選項描述的情況，但那是 p < 0.5 的故事。

**第 2 題：B**

Bagging 只做「樣本隨機」（Bootstrap 有放回抽樣）。Random Forest 再加一層「特徵隨機性」：每棵樹每次分枝時，只從隨機挑出的少數特徵中選切割點（`max_features`）。雙重隨機讓樹之間更不一樣，進一步降低變異。

**第 3 題：B**

Boosting 從弱學習器出發，一個接一個地修正前一個模型的錯誤，等於一步步把模型「推」向真實規律，因此主要降低**偏差**。相對地，Bagging 透過平行平均降低**變異**。C 選項的不可約誤差來自資料雜訊，任何方法都無法消除。

**第 4 題：B**

Hard Voting 只看每個模型的硬預測票數（多數決）；Soft Voting 把各模型輸出各類別的機率加權平均，再取平均機率最大的類別。因此 Soft Voting 要求模型支援 `predict_proba`，Hard Voting 不需要。A 選項正好說反；D 選項錯誤，兩種投票都適用於二分類與多分類。

> 全部答對？恭喜你，核心概念已經穩固了。錯了也沒關係，回到對應章節再讀一次，然後重做筆記本的相關 Step。

---

## 8. 延伸實作使用指南

### 8.1 前置準備

本專案使用 `uv` 管理 Python 虛擬環境。所有 Python 指令請一律以 `uv run` 開頭，以確保使用專案設定的套件版本（scikit-learn、pandas、matplotlib、seaborn、mplfonts 等皆已列在 `pyproject.toml`）。

資料集全部來自 scikit-learn 內建資料，**不需要連網下載**。

### 8.2 執行教學筆記本

在專案根目錄執行下列任一指令開啟 Jupyter：

```bash
uv run jupyter lab
# 或
uv run jupyter notebook
```

開啟 `2026_12_22_早上/ensemble_learning_tutorial.ipynb` 後，建議使用「Restart Kernel and Run All（重新啟動 Kernel 並全部執行）」，確保 Step 1 至 Step 7 依序執行。筆記本共分七個步驟：

| Step | 內容 |
| --- | --- |
| Step 1 | 載入 Wine、Breast Cancer（並簡介 Iris）與資料探索 |
| Step 2 | 單一決策樹基準模型與 `max_depth` 過擬合觀察 |
| Step 3 | 群眾智慧數學模擬：p 與 N 對多數決準確率的影響 |
| Step 4 | Bagging 與 Random Forest 對比 |
| Step 5 | AdaBoost 與 Gradient Boosting 對比 |
| Step 6 | Voting（Hard vs. Soft）與 Stacking 實作 |
| Step 7 | 5-fold 交叉驗證比較、特徵重要性與混淆矩陣 |

若要確認筆記本可以零錯誤完整執行，可用下列指令（執行後會保留所有輸出）：

```bash
uv run jupyter nbconvert --to notebook --execute --inplace 2026_12_22_早上/ensemble_learning_tutorial.ipynb
```

### 8.3 啟動 Streamlit 互動實驗室

同日期另有子任務提供互動實驗室 `2026_12_22_早上/app.py`。確認該檔案已建立後，在專案根目錄執行：

```bash
uv run streamlit run 2026_12_22_早上/app.py
```

瀏覽器開啟後即可用滑桿調整 `n_estimators`、`max_depth`、`learning_rate` 等參數，親手觀察模型表現如何變化。建議先讀本指南的概念章節，再進實驗室調整參數，會更容易理解每個參數背後的取捨。

### 8.4 建議練習

1. **改參數觀察**：在 Step 2 把 `max_depth` 列表擴充到 15，看看測試準確率是否繼續下降。
2. **換資料集**：把 Step 4 的實驗改在 Iris 上執行，比較「太容易的資料集」與 Wine 的差異。
3. **換投票方式**：在 Step 6 比較 Hard 與 Soft Voting 在兩個資料集上的差異，並思考為什麼。
4. **查特徵重要性**：在 Step 7 檢查 Breast Cancer 的前 10 名特徵，你覺得這些特徵合理嗎？
5. **寫出結論**：用三句話總結「在 Wine 上哪種方法最好？在 Breast Cancer 上呢？為什麼可能不同？」

### 8.5 常見問題

- **圖表出現中文亂碼**：筆記本優先嘗試 `mplfonts` 設定中文字型，並在圖表座標與圖例使用英文標籤、中文說明放在 Markdown 中。若你的電腦沒有中文字型，仍可正常閱讀。
- **Cell 執行結果不一致**：筆記本已固定 `random_state=42`。若你改了參數或隨機種子，結果會有變化，這是正常的。
- **執行太慢**：Step 7 的 Stacking 需要內部交叉驗證，執行時間會比其他步驟長一些，請耐心等候。

---

## 總結

集成學習的核心，不是「模型越多越好」，而是：**先讓每個模型比亂猜好一點，再製造多樣性，最後用合理的合併規則讓錯誤互相抵銷。** Bagging 降變異、Boosting 降偏差、Voting 與 Stacking 把異質模型合起來——掌握這張地圖，你就已經看懂了機器學習最重要的策略之一。

祝學習愉快！

*本文件資料集說明依據 scikit-learn 內建資料集（Iris、Wine、Breast Cancer）撰寫；範例程式碼皆可在離線環境以 `uv run` 執行。*
