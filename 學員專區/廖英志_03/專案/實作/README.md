# 操作方式

## 線上使用

1. 開啟 https://johnathaninchliao-droid.github.io/practice_test_IPAS500/
2. 選擇年度／梯次題庫
3. 開始作答
4. 交卷後到解答區，查看該題庫對應的解答版本
5. 需要更深入的理解時，參考 OpenCode 獨立詳細圖解
6. 網站使用影片（PNG 詳解閱讀操作說明）：見下方

## 本機執行

不需要安裝套件，直接用 Python 內建的靜態伺服器：

```powershell
python -m http.server 8000 --bind 127.0.0.1
```

開啟：

```
http://127.0.0.1:8000/docs/src/index.html
```

## 功能說明

- **題庫練習**：依年度／梯次分類，可重複練習
- **原始試題 PDF**：提供歷屆試題檔案
- **解答區**：每個題庫都有各自的解答版本
- **OpenCode 圖解**：針對題目提供獨立、詳細的解析

## 注意事項

- 網站為純靜態，不需資料庫或後端
- 舊網址 `https://johnathaninchliao-droid.github.io/johnathaninchliao/` 已失效，請使用新網址

## 網站使用影片說明

- 影片檔：[PNG詳解閱讀操作說明.webm](PNG詳解閱讀操作說明.webm)
- 線上播放（GitHub Pages）：[點此觀看](https://johnathaninchliao-droid.github.io/practice_test_IPAS500/data/extracted/tutorial-videos/PNG%E8%A9%B3%E8%A7%A3%E9%96%B1%E8%AE%80%E6%93%8D%E4%BD%9C%E8%AA%AA%E6%98%8E.webm)
