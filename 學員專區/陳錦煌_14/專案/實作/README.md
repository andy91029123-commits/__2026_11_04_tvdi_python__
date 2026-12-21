# 智慧麵包辨識與POS自動計價系統

本專題使用 **YOLOv9** 辨識麵包，搭配 **Streamlit** 顯示辨識框、商品數量及結帳金額。

## 檔案與關係

| 檔案 | 用途 |
| --- | --- |
| `bread_detector_yolov9.ipynb` | YOLOv9／MLOps 研究流程、模型成果查核與推論。 |
| `bread_detector_yolov9_v76_1_POS_Boxes_Only.ipynb` | 製作 V76.1 POS 版本：辨識圖保留彩色框。 |
| `pos.zip` | 可直接展示的 POS 成果，內含模型、程式、價格表及範例照片。 |

**關係：研究與成果驗證 → POS 版本製作 → 實際展示。**

> `pos.zip` 內的介面標示 **V76.8**，是後續調整的展示成果，並非第二份 V76.1 Notebook 原封不動產生的版本。

## 快速啟動 POS（Ubuntu／WSL 2）

在這三個檔案所在的資料夾開啟終端機，執行：

```bash
unzip pos.zip
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python torch ultralytics streamlit pillow
.venv/bin/python -m streamlit run pos/app.py
```

需先安裝 **Python 3.12** 和 **uv**；啟動後開啟 <http://localhost:8501>。

資料來源：[Roboflow Bread Detector v1](https://universe.roboflow.com/breaddetector/bread-detector/dataset/1)（CC BY 4.0）。辨識與價格僅供專題展示，實際結帳前仍需人工確認。
