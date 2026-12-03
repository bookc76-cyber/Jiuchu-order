#!/usr/bin/env python3
"""每月競品價格追蹤：抓 stores.json 裡每家店的 Uber Eats 菜單，輸出一張 CSV。

用法：python3 scrape.py [輸出檔.csv]
做法說明見 .claude/skills/scrapling/references/site-patterns.md「外送平台店家菜單」。
店家休息時 Uber 不顯示菜單（狀態欄記「休息中」），建議在 11:30–13:30 或 17:30–20:00 執行。
"""
import csv, json, re, sys, time, datetime, pathlib
from scrapling.fetchers import Fetcher

HERE = pathlib.Path(__file__).resolve().parent

CATS = [  # 依序比對，先中先贏
    ("零售/其他", r"生鮮|這一鍋|這一小鍋|購物袋|提袋|餐具"),
    ("套餐", r"套餐|組合|雙人|多人|超值餐|買一送一|拼盤|雙拼|綜合滷|拼"),
    ("港點", r"奶皇|芝麻包|叉燒包|三小福|港點"),
    ("湯餃", r"湯餃"),
    ("湯包", r"湯包|小籠"),
    ("煎餃/鍋貼", r"煎餃|鍋貼|燒餃|冰花"),
    ("水餃/蒸餃", r"水餃|蒸餃|燙餃|拌餃|抄手|餛飩(?!.*麵)"),
    ("滷味", r"滷|鴨血|米血|豆干|豆乾|貢丸(?!湯)|溏心蛋|油豆腐|牛舌|肥腸|海帶(?!絲)"),
    ("燉湯", r"十全|麻油雞|麻油燉|黑蒜|藥膳|燉雞|燉排骨"),
    ("牛肉麵", r"牛.*麵|麵.*牛"),
    ("牛肉湯/牛肉類", r"牛肉|牛腩|牛肋|牛筋|牛三寶|牛雜"),
    ("小菜", r"小菜|開胃|泡菜|皮蛋豆腐|胡麻|燙青菜|燙.*菜|時蔬|粉肝|耳|黃瓜|海帶絲|木耳|涼拌|芙蓉|白肉|秋葵|青花菜|大陸妹|空心菜|高麗菜$|小白菜$"),
    ("麵食", r"麵|冬粉|粄條|米粉"),
    ("湯品", r"湯"),
    ("飲品", r"茶|豆漿|可樂|雪碧|汽水|飲|奶|冬瓜"),
]

def classify(name, section=""):
    t = name or ""
    for cat, pat in CATS:
        if re.search(pat, t):
            return cat
    for cat, pat in CATS:  # 品名判斷不出時再看平台分類
        if re.search(pat, section or ""):
            return cat
    return "其他"

def pieces(name, desc=""):
    m = re.search(r"(\d+)\s*[顆粒個入]", (name or "") + " " + (desc or ""))
    return int(m.group(1)) if m else None

def fetch_menu(url):
    p = Fetcher.get(url, impersonate="chrome", timeout=40)
    body = p.body.decode("utf-8", "ignore")
    items, addr = [], ""
    for b in p.css('script[type="application/ld+json"]::text').getall():
        try:
            j = json.loads(b)
        except Exception:
            continue
        if isinstance(j, dict) and "hasMenu" in j:
            a = j.get("address", {})
            addr = a.get("streetAddress", "") if isinstance(a, dict) else ""
            seen = set()
            for s in j["hasMenu"].get("hasMenuSection", []):
                sec = s.get("name", "")
                if sec.startswith("精選") or "Featured" in sec:
                    continue
                for i in s.get("hasMenuItem", []):
                    nm, pr = i.get("name"), i.get("offers", {}).get("price")
                    if (nm, pr) in seen or pr in (None, ""):
                        continue
                    seen.add((nm, pr))
                    items.append((sec, nm, float(pr), (i.get("description") or "")[:100]))
    status = "成功" if items else ("休息中" if "unavailable on Uber Eats" in body else f"無菜單(HTTP {p.status})")
    return items, addr, status

def main():
    out = sys.argv[1] if len(sys.argv) > 1 else f"競品外送價_{datetime.date.today():%Y%m%d}.csv"
    stores = json.load(open(HERE / "stores.json", encoding="utf-8"))["stores"]
    today = datetime.date.today().isoformat()
    rows, log = [], []
    for st in stores:
        try:
            items, addr, status = fetch_menu(st["url"])
        except Exception as e:
            items, addr, status = [], "", f"錯誤：{str(e)[:60]}"
        for sec, nm, pr, desc in items:
            n = pieces(nm, desc)
            cat = classify(nm, sec)
            rows.append([today, st["brand"], st["name"], "九初" if st.get("self") else "競品", cat, sec, nm, pr,
                         n or "", round(pr / n, 2) if n and cat in ("煎餃/鍋貼", "水餃/蒸餃", "湯餃", "港點", "湯包") else "", desc, st["url"]])
        log.append((st["name"], status, len(items)))
        print(f"{st['name']}\t{status}\t{len(items)}", file=sys.stderr)
        time.sleep(3)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["抓取日", "品牌", "店家", "九初或競品", "品類", "平台分類", "品項", "外送價", "顆數", "每顆價", "說明", "網址"])
        w.writerows(rows)
    with open(out.replace(".csv", "_狀態.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["店家", "狀態", "品項數"])
        w.writerows(log)
    print(out)

if __name__ == "__main__":
    main()
