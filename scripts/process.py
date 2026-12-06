"""食べログから取った tabelog_full.json を、地図アプリ用の data.json に変換する。
使い方: python3 process.py 入力.json 出力.json
"""
import json, re, sys, datetime
import jpholiday
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from detail import parse_lo

DAYS = "月火水木金土日"
TIME = re.compile(r"(\d{1,2})[:：](\d{2})\s*[-－～〜~]\s*(翌)?\s*(\d{1,2})[:：](\d{2})")


def days_of(title):
    t = title.replace("〜", "～").replace("~", "～").replace("-", "～")
    out, hol = set(), False
    for part in re.split(r"[・、,]", t):
        part = part.strip()
        if not part:
            continue
        if part == "祝日":
            hol = True
            continue
        if part in ("祝前日", "祝後日"):
            continue
        m = re.fullmatch(r"([月火水木金土日])～([月火水木金土日])", part)
        if m:
            a, b = DAYS.index(m[1]), DAYS.index(m[2])
            i = a
            while True:
                out.add(i)
                if i == b:
                    break
                i = (i + 1) % 7
            continue
        for ch in part:
            if ch in DAYS:
                out.add(DAYS.index(ch))
    return out, hol


def intervals(texts):
    iv, closed = [], False
    for s in texts:
        found = False
        for m in TIME.finditer(s):
            a = int(m[1]) * 60 + int(m[2])
            b = int(m[4]) * 60 + int(m[5])
            if m[3] or b <= a:
                b += 1440
            iv.append([a, b])
            found = True
        if not found:
            if "定休" in s:
                closed = True
            elif "24時間" in s:
                iv.append([0, 1440])
    return iv, closed


def schedule(h):
    """週の各曜日（月=0）と祝日の営業区間。None は不明、[] は休み。"""
    week = [None] * 7
    hol = None
    any_info = False
    for title, texts in h:
        ds, is_hol = days_of(title)
        iv, closed = intervals(texts)
        if not iv and not closed:
            continue
        val = [] if (closed and not iv) else iv
        for d in ds:
            week[d] = (week[d] or []) + val if week[d] else list(val)
            any_info = True
        if is_hol:
            hol = list(val)
            any_info = True
    return (week, hol) if any_info else (None, None)


LEAD = re.compile(r"^\s*(?:\d{1,2}[:：]\d{2}\s*[-－～〜~]\s*(?:翌\s*)?\d{1,2}[:：]\d{2}(?:\s*L\.?O\.?[^0-9■【]{0,12}\d{1,2}[:：]\d{2}(?:\s*[^0-9■【\s]{1,6}\d{1,2}[:：]\d{2})*)?\s*)+")


def closed_days(text):
    """定休日の文から、毎週休む曜日を返す（「第2火曜」などの一部の週だけの休みは含めない）。"""
    if not text or "不定休" in text and not re.search(r"[月火水木金土日]曜", text):
        return set(), False
    t = re.sub(r"第[\d０-９.,、・]+[月火水木金土日]曜日?", "", text)
    t = re.sub(r"[(（][^)）]*祝[^)）]*[)）]", "", t)  # 「（祝日の場合は翌日）」などは除く
    def expand(m):
        i, j = DAYS.index(m[1]), DAYS.index(m[2]); out = []
        while True:
            out.append(DAYS[i] + "曜")
            if i == j:
                break
            i = (i + 1) % 7
        return "・".join(out)
    t = re.sub(r"([月火水木金土日])(?:曜日?)?\s*[~～〜\-ー]\s*([月火水木金土日])曜", expand, t)
    days = {DAYS.index(ch) for ch in re.findall(r"([月火水木金土日])曜", t)}
    return days, bool(re.search(r"(?<!の場合)祝日(?!の場合)", t))


def schedule_text(ht, cl):
    """曜日の内訳がない書き方（例: '11:00 - 22:00 L.O. 21:30 ■ 定休日 月曜日'）。
    先頭に並んだ時刻だけを毎日の営業時間とみなし、定休日の曜日を休みにする。
    先頭に時刻がなく、曜日ごとの書き分けがある文は推測せず不明にする。"""
    if not ht:
        return None, None
    if re.match(r"\s*24時間営業", ht):
        week = [[[0, 1440]] for _ in range(7)]
        days, _ = closed_days(cl or "")
        for i in days:
            week[i] = []
        return week, None
    m = LEAD.match(ht)
    if m:
        iv, _ = intervals([m.group(0)])
    else:
        rest = re.sub(r"毎日|祝日|祝前日|祝後日|定休日|休業日|営業日|不定休|年末年始|年中無休|L\.O\.", "", ht)
        if re.search(r"[月火水木金土日]", rest):
            return None, None
        iv, _ = intervals([ht])
    if not iv:
        return None, None
    week = [list(iv) for _ in range(7)]
    src = cl or ""
    if not src:
        mm = re.search(r"定休日[：:\s]*([^■【]{0,40})", ht)
        src = mm.group(1) if mm else ""
    days, hol_closed = closed_days(src)
    for i in days:
        week[i] = []
    return week, ([] if hol_closed else None)


# ---- 曜日ごとに文章で書き分けた営業時間（「平日 11:00～21:00 日・祝 11:00～20:00」「(月)~(土) 18:00~」など） ----
Z2H = str.maketrans("０１２３４５６７８９：～〜－‐―", "0123456789:~~---")
DS = "月火水木金土日"
OPEN_ONLY = re.compile(r"(\d{1,2}):(\d{2})\s*~\s*(?![\s]*\d{1,2}:\d{2})")
NOEND = 360  # 終わりの時刻がない店は、開店から6時間を「営業中（閉店時刻不明）」とする


def _codes(expr):
    """「月・水~日」のような曜日の書き方を、曜日番号の集合（祝日は 'H'）にする。"""
    out = set()
    for part in re.split(r"[・、,，/]", expr):
        part = re.sub(r"曜日?", "", part.strip())
        m = re.fullmatch(r"([月火水木金土日])\s*[~\-]\s*([月火水木金土日])", part)
        if m:
            i, j = DS.index(m[1]), DS.index(m[2])
            while True:
                out.add(i)
                if i == j:
                    break
                i = (i + 1) % 7
            continue
        for ch in part:
            if ch in DS:
                out.add(DS.index(ch))
            elif ch == "祝":
                out.add("H")
    return out


def _mark(t):
    """曜日を表す語を ⟨…⟩ の印に置き換える。"""
    words = [("土日祝日", "56H"), ("土日祝", "56H"), ("土・日・祝日", "56H"), ("土・日・祝", "56H"), ("日曜・祝日", "6H"), ("日・祝日", "6H"),
             ("日祝", "6H"), ("日・祝", "6H"), ("平日", "01234"), ("土日", "56"), ("土・日", "56"), ("週末", "56"), ("毎日", "0123456"), ("祝日", "H")]
    for w, c in words:
        t = t.replace("[" + w + "]", "⟨" + c + "⟩").replace("【" + w + "】", "⟨" + c + "⟩").replace("(" + w + ")", "⟨" + c + "⟩")
        t = re.sub(re.escape(w) + r"(?=\s*[:：]?\s*\d)", "⟨" + c + "⟩", t)
    # かっこで囲んだ曜日（範囲・列挙を含む）
    def br(m):
        c = _codes(m.group(1))
        return "⟨" + "".join(str(x) for x in sorted(c, key=str)) + "⟩" if c else m.group(0)
    t = re.sub(r"[\(（\[［【]([月火水木金土日祝曜・、,~\-\s]+)[\)）\]］】]", br, t)
    # (月)~(土) のように、印どうしを ~ でつないだ範囲
    def rng(m):
        a, b = int(m.group(1)[-1]), int(m.group(2)[0])
        c = set(); i = a
        while True:
            c.add(i)
            if i == b:
                break
            i = (i + 1) % 7
        return "⟨" + "".join(map(str, sorted(c))) + "⟩"
    t = re.sub(r"⟨(\d)⟩\s*~\s*⟨(\d)⟩", rng, t)
    # 「月曜～土曜」「月～金」「月・水・金」などの、かっこのない書き方（時刻の直前にあるものだけ）
    def bare(m):
        c = _codes(m.group(1))
        return "⟨" + "".join(str(x) for x in sorted(c, key=str)) + "⟩" if c else m.group(0)
    t = re.sub(r"((?:(?<![0-9定休営業年元毎本])[月火水木金土日]|[月火水木金土日](?=曜))(?:曜日?)?(?:\s*[・、,~\-]\s*[月火水木金土日祝](?:曜日?)?)*)\s*[:：]?\s*(?=\d{1,2}:\d{2})", lambda m: bare(m) + " ", t)
    return t


def norm(ht):
    """全角数字・波線・ダッシュ・「18時半」などの書き方をそろえる。"""
    t = ht.translate(Z2H).replace("〜", "~").replace("～", "~").replace("–", "-").replace("—", "-").replace("−", "-")
    t = re.sub(r"営業時間・定休日は変更となる場合.*", "", t)
    t = re.sub(r"(?<![\d:])(\d{1,2})時半", r"\1:30", t)
    t = re.sub(r"(?<![\d:])(\d{1,2})時(\d{2})分?", r"\1:\2", t)
    t = re.sub(r"(?<![\d:])(\d{1,2})時(?!間)", r"\1:00", t)
    t = re.sub(r"(\d{1,2}:\d{2})\s*(?:開店|オープン|OPEN|open|一斉スタート|一斉開始|スタート|start|入店|〜|より)", r"\1~", t)
    t = re.sub(r"([月火水木金土日])(?:曜日?)?\s*(?:ー|から)\s*([月火水木金土日])", r"\1-\2", t)
    t = t.replace("「", "[").replace("」", "]")
    return t


def schedule_weekdays(ht, cl):
    if not ht:
        return None, None
    t = norm(ht)
    hol_text = ""
    m = re.search(r"定休日[：:\s]*(.{0,60}?)(?=営業時間|■|【|$)", t) or re.search(r"定休日[：:\s]*([^■【]{0,30})", t)
    if m:
        hol_text = m.group(1)
        t = t[:m.start()] + t[m.end():]
    t = _mark(t)
    parts = re.split(r"(⟨[0-9H]+⟩)", t)
    week, hol, got = [None] * 7, None, False
    cur = None
    for p in parts:
        if re.fullmatch(r"⟨[0-9H]+⟩", p):
            cur = p[1:-1]
            continue
        if cur is None:
            continue
        # 「18:00~ 19:00~ 21:15~」のような入店時刻の並びは、範囲ではなく開店時刻だけとみなす
        starts = re.search(r"\d{1,2}:\d{2}\s*~\s*\d{1,2}:\d{2}\s*~", p)
        iv = [] if starts else intervals([p])[0]
        if not iv:
            iv = [[int(a) * 60 + int(b), int(a) * 60 + int(b) + NOEND, None, 1] for a, b in re.findall(r"(\d{1,2}):(\d{2})\s*~", p)][:1]
        if not iv:
            continue
        for c in cur:
            if c == "H":
                hol = (hol or []) + iv
            else:
                week[int(c)] = (week[int(c)] or []) + iv
        got = True
        cur = None
    if not got:
        # 曜日の書き分けがなければ、営業時間の部分に書かれた時間帯を毎日のものとみなす
        if "⟨" in t:
            return None, None
        starts = re.search(r"\d{1,2}:\d{2}\s*~\s*\d{1,2}:\d{2}\s*~", t)
        iv = [] if starts else intervals([t])[0]
        if not iv:
            return None, None
        week = [list(iv) for _ in range(7)]
    days, hol_closed = closed_days(cl or hol_text)
    for i in days:
        week[i] = []
    if hol_closed:
        hol = []
    return week, hol


def schedule_open_only(ht, cl):
    """「18:00～」のように開店時刻だけが書いてある店。"""
    if not ht:
        return None, None
    t = norm(ht)
    if re.search(r"[月火水木金土日]曜|平日|土日", re.sub(r"定休日[^■]*", "", t)):
        return None, None
    starts = sorted({int(h) * 60 + int(mi) for h, mi in re.findall(r"(\d{1,2}):(\d{2})\s*~", t)})
    if not starts:
        return None, None
    # 開店時刻がいくつかある（昼と夜の一斉スタートなど）ときは、最後以外を3時間、最後を6時間とみなす
    ivs = [[a, a + 180, None, 1] for a in starts[:-1]] + [[starts[-1], starts[-1] + NOEND, None, 1]]
    week = [[list(x) for x in ivs] for _ in range(7)]
    mm = re.search(r"定休日[：:\s]*([^■【]{0,60})", t)
    days, hol_closed = closed_days(cl or (mm.group(1) if mm else ""))
    for i in days:
        week[i] = []
    return week, ([] if hol_closed else None)


def main(src, dst):
    D = json.load(open(src, encoding="utf-8"))
    out, stats = [], {"open_info": 0, "unknown": 0, "no_geo": 0}
    for r in D["rows"]:
        week, hol = schedule(r.get("h") or [])
        if week is None and not r.get("h"):
            week, hol = schedule_text(r.get("ht"), r.get("cl"))
        if week is None and not r.get("h"):
            week, hol = schedule_weekdays(r.get("ht"), r.get("cl"))
        if week is None and not r.get("h"):
            week, hol = schedule_open_only(r.get("ht"), r.get("cl"))
        # ラストオーダーを時間帯に付ける（[開始, 終了, L.O.]）。店舗詳細の営業時間欄か、文章の営業時間から読む
        los = (r.get("d") or {}).get("lo") or [x for x in parse_lo(r.get("ht", "")) if x[2] is not None]
        if los and week is not None:
            lomap = {}
            for x in los:
                lomap.setdefault((x[0], x[1]), x[2])
            add = lambda ivs: None if ivs is None else [iv + [lomap[(iv[0], iv[1])]] if (iv[0], iv[1]) in lomap else iv for iv in ivs]
            week = [add(x) for x in week]
            hol = add(hol)
        if r.get("d"):
            r["d"].pop("lo", None)
        if week is None:
            stats["unknown"] += 1
        else:
            stats["open_info"] += 1
        if r.get("la") is None:
            stats["no_geo"] += 1
        hours_text = " / ".join(f"{t} {'、'.join(x)}" for t, x in (r.get("h") or [])) or r.get("ht", "")
        if not r.get("h") and r.get("cl"):
            hours_text += f"（定休日: {r['cl']}）"
        out.append({
            "i": r["id"], "n": r["n"], "a": r["a"], "g": r["g"], "st": r["st"],
            "s": float(r["s"]) if r.get("s") else None,
            "la": r.get("la"), "lo": r.get("lo"),
            "u": r["u"].replace("https://tabelog.com", ""),
            "w": week, "hl": hol, "ht": hours_text,
            "d": r.get("d"),
        })
    today = datetime.date.today()
    hols = [d.isoformat() for d, _ in jpholiday.between(today - datetime.timedelta(days=7),
                                                        today + datetime.timedelta(days=730))]
    # コレクションは data.json に入れない（暗号化した coll.enc.json にある）
    data = {"updated": today.isoformat(), "holidays": hols, "stores": out}
    json.dump(data, open(dst, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(json.dumps({"stores": len(out), **stats}, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
