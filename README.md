# 食べログ保存マップ

食べログの保存リストのお店を地図に出し、営業中の店だけに絞り込めるWebアプリです。GitHub Pages で公開しています。

## 使い方

- 「メニュー」から、営業状況（すべて・いま営業中・曜日と時刻を指定）、ジャンル、食べログ点数で絞り込めます。
- コレクションの情報は暗号化して置いてあり、「メニュー」の画面で合言葉を入れた端末でだけ表示されます（絞り込み、金色の縁のピン、ピンの説明）。
- 「現在地」で地図が現在地に移り、「一覧」で条件に合う店が現在地（または地図の中心）から近い順に並びます。
- 拡大すると店名が出ます。ピンを押すと営業時間、コレクション、「Googleマップで開く」「食べログ」のボタンが出ます。
- 営業時間は食べログの掲載情報から読み取ったものです。変わっている場合があるので、行く前にお店の情報を確かめてください。祝日は日本の祝日で判定します。

## ファイル

- `index.html`：アプリ本体（Leaflet と OpenStreetMap を使用）
- `data.enc.json`：アプリが読むお店のデータ。合言葉で暗号化してある（平文の `data.json` は Git に入れない）
- `raw.enc.json`：食べログから読み取った元データを暗号化したもの。`python3 scripts/vault.py open` で `raw/tabelog_full.json` に戻す（Git には入れない）
- `scripts/vault.py`：店のデータの暗号化（seal）と復号（open）。合言葉は環境変数 `TL_DATA_PASS` で渡す
- `coll.enc.json`：コレクションのデータ（合言葉で暗号化。`scripts/tlcrypt.py`）
- `scripts/update.js`：保存リストの更新を読み取るスクリプト。PCのChromeで食べログの保存リストを開いたタブで実行する。新しく保存した店と、コレクションが変わった店だけを `window.__tu.result` に返す。
- `scripts/merge.py`：`update.js` の結果を `raw/tabelog_full.json` と `coll.enc.json` に取り込む。コレクションの暗号化は、Chrome の tabelog.com の localStorage `tl_pass` に入れた合言葉で `update.js` が行う。
- `scripts/tlcrypt.py`：`coll.enc.json` を手元で暗号化・復号するときの補助（環境変数 `TL_PASS`。`pip install cryptography`）。
- `scripts/process.py`：`raw/tabelog_full.json` から `data.json` を作る（`pip install jpholiday` が必要）。

## 更新の手順

1. PCのChromeで食べログにログインし、自分の保存リストのページを開いて、`scripts/update.js` を実行する。
2. `window.__tu.done` が true になったら、`window.__tu.result` を `diff.json` に保存する。
3. `python3 scripts/vault.py open`、`python3 scripts/merge.py diff.json`、`python3 scripts/process.py raw/tabelog_full.json data.json`、`python3 scripts/vault.py seal` の順に実行する（いずれも `TL_DATA_PASS` が必要）。
4. 変更をコミットして main に push すると、数分で公開ページに反映される。
