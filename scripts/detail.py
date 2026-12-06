"""食べログの「店舗情報（詳細）」の表（項目名→文）から、アプリと検索で使う項目を作る。
元の表そのものは公開しない（PCとChromeの中にだけ置く）。
"""
import re


def _num(s):
    m = re.search(r"(\d+)", (s or "").replace(",", ""))
    return int(m[1]) if m else None


LO_RE = re.compile(r"(\d{1,2})[:：](\d{2})\s*[-－～〜~]\s*(翌)?\s*(\d{1,2})[:：](\d{2})((?:(?!\d{1,2}[:：]\d{2}\s*[-－～〜~]).){0,40})")


def parse_lo(text):
    """営業時間の文から [開始分, 終了分, ラストオーダー分] の組を返す（L.O.がなければ None）。
    料理のL.O.があればそれを、なければ最初に書かれたL.O.を使う。終了・L.O.が開始より前なら翌日扱い（+1440）。"""
    out = []
    for m in LO_RE.finditer(text or ""):
        a = int(m[1]) * 60 + int(m[2]); b = int(m[4]) * 60 + int(m[5])
        if m[3] or b <= a:
            b += 1440
        tail = m[6] or ""
        lo = None
        if re.search(r"L\.?\s*O", tail):
            t = re.search(r"料理\s*(\d{1,2})[:：](\d{2})", tail) or re.search(r"(\d{1,2})[:：](\d{2})", tail.split("O", 1)[-1])
            if t:
                lo = int(t[1]) * 60 + int(t[2])
                if lo < a:
                    lo += 1440
                if not (a < lo <= b):
                    lo = None
        out.append([a, b, lo])
    return out


def derive(f, net=False):
    f = f or {}
    pay = f.get("支払い方法", "")
    smoke = f.get("禁煙・喫煙", "")
    if "全席禁煙" in smoke:
        sm = "禁煙"
    elif "分煙" in smoke:
        sm = "分煙"
    elif "喫煙可" in smoke:
        sm = "喫煙可"
    else:
        sm = ""
    priv = f.get("個室", "")
    kashi = f.get("貸切", "")
    scene = re.sub(r"\s*こんな時によく使われます。?", "", f.get("利用シーン", "")).strip()
    tel = f.get("予約・お問い合わせ", "")
    tel = (re.search(r"[\d-]{10,}", tel) or [""])[0]
    return {
        "net": bool(net),
        "yk": f.get("予約可否", "")[:20],
        "tel": tel,
        "seat": _num(f.get("席数")),
        "max": _num(f.get("最大予約可能人数")),
        "pv": priv.startswith("有"),
        "pvt": priv[:60] if priv.startswith("有") else "",
        "ks": kashi.startswith("可"),
        "sm": sm,
        "card": "カード可" in pay,
        "em": "電子マネー可" in pay,
        "qr": "QRコード決済可" in pay,
        "pay": pay[:80],
        "sc": scene[:80],
        "eq": f.get("空間・設備", "")[:80],
        "pk": f.get("駐車場", "").startswith("有"),
        "kid": f.get("お子様連れ", "")[:40],
        "cg": f.get("サービス料・チャージ", "")[:60],
        "lo": [x for x in parse_lo(f.get("営業時間", "")) if x[2] is not None],
    }
