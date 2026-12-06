"""コレクションのデータを合言葉で暗号化・復号する（AES-GCM、鍵は PBKDF2-SHA256 で作る）。
index.html の解除処理（WebCrypto）と同じ形式。合言葉は環境変数 TL_PASS で渡す。
"""
import base64, json, os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes

ITER = 600_000


def _key(pw, salt, it=ITER):
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=it).derive(pw.encode())


def password():
    pw = os.environ.get("TL_PASS")
    if not pw:
        raise SystemExit("環境変数 TL_PASS（合言葉）が必要です")
    return pw


def encrypt(obj, pw):
    salt, iv = os.urandom(16), os.urandom(12)
    ct = AESGCM(_key(pw, salt)).encrypt(iv, json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode(), None)
    b = lambda x: base64.b64encode(x).decode()
    return {"v": 1, "iter": ITER, "salt": b(salt), "iv": b(iv), "ct": b(ct)}


def decrypt(blob, pw):
    d = lambda k: base64.b64decode(blob[k])
    return json.loads(AESGCM(_key(pw, d("salt"), blob.get("iter", ITER))).decrypt(d("iv"), d("ct"), None))


def data_password():
    pw = os.environ.get("TL_DATA_PASS")
    if not pw:
        raise SystemExit("環境変数 TL_DATA_PASS（データの合言葉）が必要です")
    return pw


def seal(obj, pw):
    """gzip で縮めてから暗号化する（index.html は DecompressionStream で戻す）。"""
    import gzip
    salt, iv = os.urandom(16), os.urandom(12)
    raw = gzip.compress(json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode(), 9)
    ct = AESGCM(_key(pw, salt)).encrypt(iv, raw, None)
    b = lambda x: base64.b64encode(x).decode()
    return {"v": 1, "z": "gzip", "iter": ITER, "salt": b(salt), "iv": b(iv), "ct": b(ct)}


def unseal(blob, pw):
    import gzip
    d = lambda k: base64.b64decode(blob[k])
    return json.loads(gzip.decompress(AESGCM(_key(pw, d("salt"), blob.get("iter", ITER))).decrypt(d("iv"), d("ct"), None)))
