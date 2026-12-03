# 每月競品價格追蹤

每月抓台中競品與九初自己的 Uber Eats 外送價，跟成本管理系統對照，產出調價建議（只是建議，定價由老爹決定）。

1. `pip install "scrapling[fetchers]"`
2. `python3 scrape.py 競品外送價_YYYYMMDD.csv`（店家清單在 stores.json；店家休息時抓不到，請在 11:30–13:30 或 17:30–20:00 執行）
3. 從成本管理系統「餐品成本表」匯出 餐品成本.csv（欄：分類,品名,內用售價,食材,內用成本率,判定,外送售價,包材,Uber成本率,熊貓成本率）
4. `python3 analyze.py 競品外送價_YYYYMMDD.csv 餐品成本.csv 調價建議_YYYYMMDD.csv`
5. 上傳 Drive「AI團隊中樞 › 競品價格追蹤」

判斷規則見 analyze.py 檔頭（外送紅線 46%，Uber 實收 ×0.65）。
