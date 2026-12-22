# 智慧麵包辨識與POS自動計價系統

![Python](https://img.shields.io/badge/Python-3.12-blue)
![YOLO](https://img.shields.io/badge/Model-YOLOv9t-blue)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-red)
![Status](https://img.shields.io/badge/Status-Demo-orange)

**2026年 台北市職能發展學院　Python 整合生成式 AI 應用班**  
**學生：陳錦煌**

## 專案簡介

本專題使用 **YOLOv9t 物件偵測模型**，從照片中辨識麵包的種類、位置與數量，並搭配 **Streamlit 網頁介面**及展示用 **POS 金額試算**，探索 AI 在智慧麵包店的應用。

## 開發與執行環境

本專案使用 Windows 11 搭配 WSL 2（Ubuntu 26.04），
透過 NVIDIA RTX 4060 Laptop GPU 加速深度學習模型運算。

### 環境架構圖

```mermaid
flowchart TB
    subgraph WIN["Windows 11（主機）"]
        direction LR
        A["VS Code<br/>WSL 擴充功能"]
        G["NVIDIA RTX 4060 Laptop GPU<br/>Windows NVIDIA 驅動程式"]
    end

    subgraph WSL["Ubuntu 26.04（WSL 2）"]
        direction LR
        B["VS Code Server<br/>Python / Jupyter 擴充功能"]
        C["uv 管理 Python 虛擬環境<br/>既有 .venv"]
        T["TensorFlow（GPU 加速）"]
        B --> C --> T
    end

    A <-->|WSL 遠端連線| B
    G -.->|CUDA GPU 加速| T
```

## 主要功能

- 上傳照片或選擇範例圖片，辨識照片中的麵包。
- 顯示麵包的偵測框、類別與辨識結果。
- 統計商品數量，依預設價格試算金額。

## 使用技術與成果

| 項目 | 說明 |
| --- | --- |
| 開發語言 | Python |
| 辨識模型 | YOLOv9t |
| 展示介面 | Streamlit（POS 展示版） |
| 資料集 | Roboflow Bread Detector v1，4,588 張影像、15 種麵包 |
| 驗證集 mAP@50 | 84.51% |
| 測試集 mAP@50 | 79.21% |

> **成果說明：** 以上數字來自既有成果紀錄，未重新測試；部分標註與測試集獨立性仍待確認，因此不代表正式商用驗收結果。

## 專題簡報

- 📊 [完整專題報告](<智慧麵包辨識與POS自動計價系統_專題報告.pptx>)
- 📄 [一頁式專題報告](<智慧麵包辨識與POS自動計價系統_專題報告_一頁式.pptx>)

詳細的專案動機、系統架構、開發流程、分析結果及結論，請參閱以上簡報。

## YouTube 影片位置

- [觀看 YouTube 專題影片](https://youtu.be/X99n_CRnJJI)


## 專案狀態與資料來源

目前為**教學與成果展示原型**，POS 金額僅供試算，尚未完成正式門市部署驗收。

資料來源：[Roboflow Universe — Bread Detector v1](https://universe.roboflow.com/breaddetector/bread-detector/dataset/1)（資料集標示為 CC BY 4.0）。
