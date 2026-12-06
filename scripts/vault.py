"""店のデータを暗号化してリポジトリに置く・手元に戻す。合言葉は環境変数 TL_DATA_PASS で渡す。
  python3 scripts/vault.py open   … raw.enc.json → raw/tabelog_full.json（手元だけ。Git には入れない）
  python3 scripts/vault.py seal   … raw/tabelog_full.json → raw.enc.json、data.json → data.enc.json
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from tlcrypt import seal, unseal, data_password

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)


def main(cmd):
    pw = data_password()
    if cmd == "open":
        os.makedirs(P("raw"), exist_ok=True)
        for src, dst in (("raw.enc.json", "raw/tabelog_full.json"), ("data.enc.json", "data.json")):
            json.dump(unseal(json.load(open(P(src))), pw), open(P(dst), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    elif cmd == "seal":
        for src, dst in (("raw/tabelog_full.json", "raw.enc.json"), ("data.json", "data.enc.json")):
            json.dump(seal(json.load(open(P(src), encoding="utf-8")), pw), open(P(dst), "w"))
    else:
        raise SystemExit(__doc__)
    print("ok", cmd)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
