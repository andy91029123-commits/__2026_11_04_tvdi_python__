# -*- coding: utf-8 -*-
"""將專題既有 CSV 匯入 SQLite。請將本檔放在專題根目錄。"""
from pathlib import Path
import sqlite3
import pandas as pd

ROOT=Path(__file__).resolve().parent
DB=ROOT/"gold_oil_project.db"
FILES={
 "monthly_data": ROOT/"data"/"gold_oil_fx_monthly_2000_2025.csv",
 "model_comparison": ROOT/"outputs"/"model_comparison.csv",
 "model_predictions": ROOT/"outputs"/"model_predictions.csv",
 "yearly_error_summary": ROOT/"outputs"/"yearly_error_summary.csv",
 "price_level_correlation": ROOT/"outputs"/"price_level_correlation.csv",
 "monthly_change_correlation": ROOT/"outputs"/"monthly_change_correlation.csv",
}
def main():
    loaded=[]
    with sqlite3.connect(DB) as conn:
        for table,path in FILES.items():
            if path.exists():
                df=pd.read_csv(path)
                df.to_sql(table,conn,if_exists="replace",index=False)
                loaded.append((table,len(df)))
                print(f"[完成] {table}: {len(df)} 筆")
            else:
                print(f"[略過] 找不到 {path.relative_to(ROOT)}")
    if not loaded:
        raise SystemExit("沒有匯入任何資料。請確認 data/outputs 資料夾及 CSV 檔案。")
    print(f"\nSQLite 資料庫已建立：{DB}")
    print("已匯入資料表："+", ".join(f"{n}({c})" for n,c in loaded))
if __name__=="__main__": main()
