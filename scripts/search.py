"""保存リスト（data.json）から、条件に合う店の候補を出す。チャットでの検索用。
結果は短い JSON（候補ごとに1行）で標準出力に出す。

例:
  python3 scripts/search.py --area 新宿 --date 2026-12-19 --time 19:00 --people 4 \
      --genre 焼肉 --opt pv,nosmoke --count 5
"""
import argparse, datetime, json, math, os, re, statistics

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_cats():
    html = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    return {n: g.split(" ") for n, g in re.findall(r"\['([^']+)','([^']+)'\]", html.split("const CATS=[", 1)[1].split("].map", 1)[0])}


def ivs(s, d, hol):
    if d.isoformat() in hol and s.get("hl") is not None:
        return s["hl"]
    return s["w"][d.weekday()] if s.get("w") else None


def status(s, dt, hol):
    """('open', ラストオーダー（なければ閉店）まで分) / ('closed', None) / ('unknown', None)"""
    if not s.get("w"):
        return "unknown", None
    m = dt.hour * 60 + dt.minute
    prev = dt.date() - datetime.timedelta(days=1)
    for iv in ivs(s, prev, hol) or []:
        a, b, lo, u = (iv + [None, None])[:4]
        if b > 1440 and m < b - 1440:
            return "open", 9999 if u else (lo if lo is not None else b) - 1440 - m
    t = ivs(s, dt.date(), hol)
    if t is None:
        return "unknown", None
    for iv in t:
        a, b, lo, u = (iv + [None, None])[:4]
        if a <= m < b:
            return "open", 9999 if u else (lo if lo is not None else b) - m
    return "closed", None


def dist(a, b):
    r = math.pi / 180
    x = math.sin((b[0] - a[0]) * r / 2) ** 2 + math.cos(a[0] * r) * math.cos(b[0] * r) * math.sin((b[1] - a[1]) * r / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(x))


OPT = {"net": lambda x: x["net"], "pv": lambda x: x["pv"], "ks": lambda x: x["ks"], "card": lambda x: x["card"],
       "em": lambda x: x["em"], "qr": lambda x: x["qr"], "pk": lambda x: x["pk"],
       "nosmoke": lambda x: x["sm"] == "禁煙", "smoke": lambda x: x["sm"] in ("喫煙可", "分煙")}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--area", default="", help="駅名・地名・都道府県（空白区切りでどれか）")
    p.add_argument("--radius", type=float, default=1.5, help="駅名などから位置を推定できたときの半径km")
    p.add_argument("--date", default="", help="YYYY-MM-DD")
    p.add_argument("--time", default="", help="HH:MM（日時を指定すると、その時刻に営業し、ラストオーダー（なければ閉店）まで1時間以上ある店に絞る）")
    p.add_argument("--people", type=int, default=0)
    p.add_argument("--genre", default="", help="ジャンルや分類（空白区切りでどれか）")
    p.add_argument("--words", default="", help="利用シーン・設備・店名などで探す語（空白区切りですべて）")
    p.add_argument("--opt", default="", help="net,pv,ks,nosmoke,smoke,card,em,qr,pk をカンマ区切り")
    p.add_argument("--minscore", type=float, default=0)
    p.add_argument("--count", type=int, default=5)
    p.add_argument("--keep-unknown", action="store_true", help="営業時間不明の店も残す")
    a = p.parse_args()

    data = json.load(open(os.path.join(ROOT, "data.json"), encoding="utf-8"))
    hol = set(data["holidays"])
    S = data["stores"]
    cats = load_cats()

    # 場所
    area = [w for w in a.area.split() if w]
    center = None
    if area:
        hit = [s for s in S if any(w in s["st"] or s["a"].startswith(w) or w in s["a"] for w in area)]
        near = [s for s in S if s.get("la") and any(s["st"].split("、")[0].startswith(w) for w in area)]
        if near:
            center = (statistics.median(s["la"] for s in near), statistics.median(s["lo"] for s in near))
            hid = {s["i"] for s in hit if any(w in s["st"].split("、")[0] for w in area)}  # 住所の一致（区名など）は広すぎるので使わない
            hit = [s for s in S if s.get("la") and (dist(center, (s["la"], s["lo"])) <= a.radius or s["i"] in hid)]
        S = hit

    # ジャンル
    gw = [w for w in a.genre.split() if w]
    if gw:
        want = set()
        for w in gw:
            want |= set(cats.get(w, []))
        S = [s for s in S if any(g in want or any(w in g for w in gw) for g in s["g"].split("、"))]

    words = [w for w in a.words.split() if w]
    if words:
        def text(s):
            d = s.get("d") or {}
            return " ".join([s["n"], s["g"], d.get("sc", ""), d.get("eq", ""), d.get("pvt", "")])
        S = [s for s in S if all(w in text(s) for w in words)]

    if a.minscore:
        S = [s for s in S if (s.get("s") or 0) >= a.minscore]

    opts = [o for o in a.opt.split(",") if o]
    if opts or a.people:
        T = []
        for s in S:
            d = s.get("d")
            if not d:
                continue
            if a.people and max(d.get("seat") or 0, d.get("max") or 0) < a.people:
                continue
            if all(OPT[o](d) for o in opts):
                T.append(s)
        S = T

    # 日時
    out = []
    dt = None
    if a.date and a.time:
        dt = datetime.datetime.strptime(a.date + " " + a.time, "%Y-%m-%d %H:%M")
    for s in S:
        st, left = status(s, dt, hol) if dt else ("", None)
        if dt:
            if st == "closed" or (st == "unknown" and not a.keep_unknown):
                continue
            if st == "open" and left < 60:
                continue
        d = s.get("d") or {}
        out.append({
            "id": s["i"], "n": s["n"], "s": s.get("s"), "g": s["g"], "st": s["st"].split("、")[0],
            "km": round(dist(center, (s["la"], s["lo"])), 2) if center and s.get("la") else None,
            "u": s["u"], "area": "/".join(s["u"].split("/")[:4]) + "/",
            "open": st or None, "left": left,
            "net": d.get("net"), "tel": d.get("tel"), "seat": d.get("seat"), "max": d.get("max"),
            "pv": d.get("pv"), "pvt": d.get("pvt"), "sm": d.get("sm"), "pay": d.get("pay"), "sc": d.get("sc"),
        })
    out.sort(key=lambda x: (-(x["s"] or 0), x["km"] or 0))
    print(json.dumps({"hits": len(out), "center": center, "cands": out[: max(a.count * 3, a.count)]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
