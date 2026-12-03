#!/usr/bin/env python3
"""每月競品價格追蹤：把 scrape.py 的結果和九初成本表對照，產出調價建議。

用法：python3 analyze.py 競品外送價_YYYYMMDD.csv 餐品成本.csv 輸出建議.csv
餐品成本.csv 來自成本管理系統「餃品成本表」B:K（分類,品名,內用售價,食材,內用成本率,判定,外送售價,包材,Uber成本率,熊貓成本率），可無表頭。

判斷規則（外送通路，紅線 46%，Uber 實收 ×0.65；依 02 決策紀錄）：
- 九初外送價 < 競品同品類中位數，且 Uber 成本率 > 46% → 「建議漲價」：建議價取「達 46% 所需價」與「競品中位數」較低者，進位到 5 元。
- Uber 成本率 > 46%，但九初已在中位數以上 → 「漲價空間小，先查成本／份量」。
- Uber 成本率 ≤ 46%，九初低於競品第 25 百分位 → 「有漲價空間（非急）」。
- 其他 → 「維持」。
- 同品類競品少於 8 筆時不給建議價，只提示成本率。
煎餃、水餃、湯餃、港點用「每顆價」比，其他用整份價。
"""
import csv, math, re, sys, statistics as st, sys as _s
sys.path.insert(0, __import__("pathlib").Path(__file__).resolve().parent.as_posix())
from scrape import classify

PIECE_CATS = {"煎餃/鍋貼", "水餃/蒸餃", "湯餃", "港點", "湯包"}

def norm(s):
    s = re.sub(r"[（(][^）)]*[）)]", "", s or "")
    return re.sub(r"\s|　", "", s)

def pct(vals, p):
    v = sorted(vals)
    if not v: return None
    k = (len(v) - 1) * p
    f = math.floor(k); c = math.ceil(k)
    return v[f] if f == c else v[f] + (v[c] - v[f]) * (k - f)

def main(scrape_csv, cost_csv, out_csv):
    rows = list(csv.DictReader(open(scrape_csv, encoding="utf-8")))
    comp = [r for r in rows if r["九初或競品"] == "競品" and r["品類"] not in ("套餐", "其他", "零售/其他")]
    self_rows = [r for r in rows if r["九初或競品"] == "九初"]
    cost = {}
    for r in csv.reader(open(cost_csv, encoding="utf-8")):
        if len(r) < 10 or not r[1] or r[1] == "品名": continue
        try:
            food = float(r[3]); pkg = float(r[7]); dine = float(r[2]); dlv = float(r[6])
        except ValueError:
            continue
        cost[norm(r[1])] = dict(name=r[1], unit_cost=food + pkg, dine=dine, dlv=dlv)
    # 九初品項：取各店外送價眾數，避免單店差異
    mine = {}
    for r in self_rows:
        if r["品類"] in ("套餐", "其他", "零售/其他"): continue
        k = norm(r["品項"])
        mine.setdefault(k, {"品項": r["品項"], "品類": r["品類"], "價": [], "顆": r["顆數"]})["價"].append(float(r["外送價"]))
    out = []
    for k, m in mine.items():
        price = st.mode(m["價"])
        cat = m["品類"]
        pcs = int(m["顆"]) if m["顆"] else None
        peers = [r for r in comp if r["品類"] == cat]
        use_piece = cat in PIECE_CATS and pcs
        if use_piece:
            vals = [float(r["每顆價"]) for r in peers if r["每顆價"]]
            mine_v = price / pcs
        else:
            vals = [float(r["外送價"]) for r in peers]
            mine_v = price
        c = cost.get(k)
        uber = c["unit_cost"] / (price * 0.65) if c else None
        need = math.ceil(c["unit_cost"] / (0.65 * 0.46) / 5) * 5 if c else None
        n = len(vals)
        med = pct(vals, .5); p25 = pct(vals, .25); p75 = pct(vals, .75)
        below = sum(1 for v in vals if v < mine_v) / n if n else None
        med_price = med * pcs if (use_piece and med) else med
        if not c:
            rec, sug = "成本表對不到品名，待確認", ""
        elif n < 8:
            rec, sug = ("同品類競品少於 8 筆，僅參考成本率" + ("；Uber 成本率超標" if uber > .46 else "")), ""
        elif uber > .46 and mine_v < med:
            target = min(need, math.ceil(med_price / 5) * 5)
            rec = "建議漲價" + ("" if need <= med_price else "（漲到競品中位仍未達 46%，另需降成本）")
            sug = target
        elif uber > .46:
            rec, sug = "漲價空間小（已在競品中位以上），先查成本／份量", ""
        elif mine_v < (p25 or 0):
            rec, sug = "有漲價空間（非急，低於競品 25%）", math.ceil(p25 * (pcs if use_piece else 1) / 5) * 5
        else:
            rec, sug = "維持", ""
        out.append([cat, m["品項"], price, pcs or "", round(mine_v, 2), n,
                    round(p25, 2) if p25 else "", round(med, 2) if med else "", round(p75, 2) if p75 else "",
                    f"{below:.0%}" if below is not None else "", f"{uber:.1%}" if uber else "", need or "", rec, sug])
    order = {"建議漲價": 0}
    out.sort(key=lambda x: (0 if x[12].startswith("建議漲價") else 1 if x[12].startswith("漲價空間小") else 2 if x[12].startswith("有漲價") else 3, x[0]))
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["品類", "九初品項", "九初外送價", "顆數", "九初比較值(每顆或整份)", "競品筆數", "競品25%", "競品中位", "競品75%",
                    "九初贏過幾%競品(越高越貴)", "Uber成本率(含包材)", "達46%所需外送價", "建議", "建議外送價"])
        w.writerows(out)
    print(out_csv, len(out))

if __name__ == "__main__":
    main(*sys.argv[1:4])
