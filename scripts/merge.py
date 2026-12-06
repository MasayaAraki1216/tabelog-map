"""update.js の結果を取り込む。新しい店は raw/tabelog_full.json に足し、
暗号化したコレクション（collEnc）があれば coll.enc.json をそれで置き換える。合言葉は使わない。
使い方: python3 scripts/merge.py 結果.json
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from detail import derive

RAW, COLL = "raw/tabelog_full.json", "coll.enc.json"
diff = json.load(open(sys.argv[1], encoding="utf-8"))
D = json.load(open(RAW, encoding="utf-8"))
known = {r["id"] for r in D["rows"]}
new = [r for r in diff.get("new", []) if r["id"] not in known]
for r in new:
    f, net = r.pop("f", None), r.pop("net", False)
    if f is not None:
        r["d"] = derive(f, net)  # 元の表は公開しない
D["rows"] = new + D["rows"]
D.pop("coll", None)
json.dump(D, open(RAW, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
enc = diff.get("collEnc")
if enc:
    json.dump(enc, open(COLL, "w"), separators=(",", ":"))
print(json.dumps({"added": len(new), "coll_changed": diff.get("collChanged", 0),
                  "coll_updated": bool(enc), "total": len(D["rows"])}, ensure_ascii=False))
