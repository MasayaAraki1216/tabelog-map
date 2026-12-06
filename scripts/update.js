// 食べログの保存リストの更新を取り込む（Claude in Chrome の javascript_tool で、
// 自分の保存リストのページ（https://tabelog.com/rvwr/<ユーザーID>/hozon_restaurants/list/）を開いたタブで実行する）。
// 前回までの全データは tabelog.com の localStorage「tl_full」にある。
// 新しく保存した店の営業時間と位置を店ページから読み、コレクションを全部読み直し、
// 終わると window.__tu.result に、新しい店と、（コレクションが変わったときは）暗号化したコレクションを JSON 文字列で入れる。
// コレクションの暗号化には、この Chrome の tabelog.com の localStorage「tl_pass」に入れた合言葉を使う。
// 進み具合は window.__tu で見る（done:true で終わり。result は件数を確かめてから読む）。
window.__tu = {phase: 'start', done: false, err: []};
(async () => {
  const S = window.__tu, m = location.pathname.match(/^\/rvwr\/[^/]+\//); if (!m) { S.fatal = '保存リストのページを開いたタブで実行する'; S.done = true; return; } const base = m[0];
  // 背景タブでも止まらないように、待ち時間は Web Worker のタイマーで作る
  let wk = null; try { wk = new Worker(URL.createObjectURL(new Blob(['onmessage=e=>setTimeout(()=>postMessage(e.data[0]),e.data[1])'], {type: 'text/javascript'}))); } catch (e) {}
  const pend = {}; let seq = 0; if (wk) wk.onmessage = e => { pend[e.data](); delete pend[e.data]; };
  const sleep = ms => wk ? new Promise(r => { const id = ++seq; pend[id] = r; wk.postMessage([id, ms]); }) : new Promise(r => setTimeout(r, ms));
  async function get(u) { for (let k = 0; k < 3; k++) { try { const r = await fetch(u, {credentials: 'include'}); if (r.ok) return new DOMParser().parseFromString(await r.text(), 'text/html'); if (r.status === 404) return null; } catch (e) {} await sleep(5000); } S.err.push(u); return null; }
  function items(d) { return [...d.querySelectorAll('.js-bookmark')].map(b => { const t = ((b.querySelector('.js-rst-info-copy__item-txt') || {}).textContent || '').trim(); const L = t.split('\n').map(s => s.trim()).filter(Boolean); const ui = L.findIndex(s => /^https:\/\/tabelog\.com\//.test(s)); const sl = [...b.querySelectorAll('span')].find(e => e.childElementCount === 0 && e.textContent.trim() === '/'); const ag = sl ? sl.parentElement.textContent.replace(/\s+/g, '') : ''; const i = ag.indexOf('/'); const sc = (b.textContent.match(/\n\s*([1-5]\.\d\d)\s*\n/) || [])[1] || '';
    return {id: b.dataset.rstId, n: L[0] || '', a: ui >= 2 ? L[ui - 1] : '', u: ui >= 0 ? L[ui] : '', st: i >= 0 ? ag.slice(0, i) : '', g: i >= 0 ? ag.slice(i + 1) : '', s: sc}; }); }
  async function detail(r) { const d = await get(r.u); r.h = []; if (!d) return;
    const ld = [...d.querySelectorAll('script[type="application/ld+json"]')].map(s => { try { return JSON.parse(s.textContent); } catch (e) { return null; } }).find(x => x && x.geo);
    if (ld) { r.la = +(+ld.geo.latitude).toFixed(6); r.lo = +(+ld.geo.longitude).toFixed(6); }
    d.querySelectorAll('.rstinfo-table__business-list').forEach(ul => { if (ul.closest('.rstinfo-table__business-other')) return; ul.querySelectorAll(':scope > .rstinfo-table__business-item').forEach(li => { const t = (li.querySelector('.rstinfo-table__business-title') || {}).textContent; if (!t) return; const tm = [...li.querySelectorAll('.rstinfo-table__business-dtl-text')].map(x => [...x.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join(' ').replace(/\s+/g, ' ').trim()); r.h.push([t.replace(/\s+/g, ''), tm]); }); });
    if (!r.h.length) { const th = [...d.querySelectorAll('th')].find(x => x.textContent.trim() === '営業時間'); if (th && th.nextElementSibling) { const td = th.nextElementSibling.cloneNode(true); td.querySelectorAll('.rstinfo-table__business-updated,.rstinfo-table__notice,script,style').forEach(e => e.remove()); r.ht = td.textContent.replace(/\s+/g, ' ').trim().slice(0, 300); }
      const tc = [...d.querySelectorAll('th')].find(x => x.textContent.trim() === '定休日'); r.cl = tc && tc.nextElementSibling ? tc.nextElementSibling.textContent.replace(/\s+/g, ' ').trim().slice(0, 100) : ''; }
    // 店舗情報（詳細）の表を全部取り、ネット予約の有無も見る（merge.py が公開用の項目だけに絞る）
    r.f = {}; for (const th of d.querySelectorAll('.rstinfo-table th')) { const k = th.textContent.replace(/\s+/g, '').trim(); if (!k || /^[月火水木金土日]$/.test(k) || !th.nextElementSibling) continue;
      const td = th.nextElementSibling.cloneNode(true); td.querySelectorAll('script,style,.rstinfo-table__notice,.rstinfo-table__business-updated').forEach(e => e.remove());
      r.f[k] = td.textContent.replace(/\s+/g, ' ').replace(/大きな地図を見る|周辺のお店を探す|利用金額分布を見る/g, '').trim().slice(0, 400); }
    r.net = !!d.querySelector('.rstdtl-side-yoyaku__booking'); }
  try {
    const D = JSON.parse(localStorage.getItem('tl_full') || 'null'); if (!D) throw new Error('tl_full がない（全件の取り直しが必要）');
    const known = new Set(D.rows.map(r => r.id)); const nw = [];
    S.phase = 'list';
    for (let p = 1, stop = false; p <= 50 && !stop; p++) { const d = await get(base + 'hozon_restaurants/list/?PG=' + p); if (!d) break; const it = items(d); if (!it.length) break; for (const x of it) { if (known.has(x.id)) { stop = true; break; } nw.push(x); } await sleep(700); }
    S.phase = 'detail'; S.nNew = nw.length;
    for (const r of nw) { await detail(r); await sleep(1000); }
    // コレクションの一覧はページのスクリプトが描くので、取ってきたHTMLではなく開いているタブから読む
    S.phase = 'coll'; const coll = {};
    const links = [...new Map([...document.querySelectorAll('a')].map(a => [(a.getAttribute('href') || '').replace(/^https:\/\/tabelog\.com/, ''), a]).filter(([h]) => /collection_restaurants\/\d+\/list/.test(h))).entries()];
    for (const [h, a] of links) { const kids = [...a.querySelectorAll('*')].filter(e => e.childElementCount === 0).map(e => e.textContent.trim()).filter(Boolean); const name = kids.length >= 2 ? kids[0] : a.textContent.trim();
      for (let p = 1; p <= 100; p++) { const d = await get(h.split('?')[0] + '?PG=' + p); if (!d) break; const ids = [...d.querySelectorAll('.js-bookmark')].map(b => b.dataset.rstId); if (!ids.length) break; ids.forEach(id => { (coll[id] = coll[id] || []).includes(name) || coll[id].push(name); }); await sleep(700); } }
    S.nColl = links.length; if (!links.length) throw new Error('コレクションの一覧が見つからない（保存リストのページを開いたタブで実行する）');
    if (S.err.length) throw new Error('読めなかったページがある: ' + S.err.length + '件');
    // 変わった分だけを返す（全データは会話に出さない）
    const cdiff = {}; for (const id of new Set([...Object.keys(coll), ...Object.keys(D.coll || {})])) { const a = (coll[id] || []).join('|'), b = ((D.coll || {})[id] || []).join('|'); if (a !== b) cdiff[id] = coll[id] || []; }
    try { const db = await new Promise((res, rej) => { const q = indexedDB.open('tl_detail', 1); q.onupgradeneeded = () => q.result.createObjectStore('d', {keyPath: 'id'}); q.onsuccess = () => res(q.result); q.onerror = () => rej(q.error); });
      for (const r of nw) if (r.f) await new Promise(res => { const t = db.transaction('d', 'readwrite'); t.objectStore('d').put({id: r.id, f: r.f, net: r.net, t: Date.now()}); t.oncomplete = res; t.onerror = res; }); } catch (e) {}
    D.rows = nw.map(r => { const c = Object.assign({}, r); delete c.f; delete c.net; return c; }).concat(D.rows); D.coll = coll; localStorage.setItem('tl_full', JSON.stringify(D));
    // コレクションが変わり、この Chrome に合言葉（localStorage の tl_pass）があれば、暗号化したコレクションも返す
    let collEnc = null; const pw = localStorage.getItem('tl_pass');
    if (Object.keys(cdiff).length && pw) {
      const salt = crypto.getRandomValues(new Uint8Array(16)), iv = crypto.getRandomValues(new Uint8Array(12)), b64 = u => btoa(String.fromCharCode(...u));
      const km = await crypto.subtle.importKey('raw', new TextEncoder().encode(pw), 'PBKDF2', false, ['deriveKey']);
      const key = await crypto.subtle.deriveKey({name: 'PBKDF2', salt, iterations: 600000, hash: 'SHA-256'}, km, {name: 'AES-GCM', length: 256}, false, ['encrypt']);
      const ct = new Uint8Array(await crypto.subtle.encrypt({name: 'AES-GCM', iv}, key, new TextEncoder().encode(JSON.stringify(coll))));
      let bin = ''; for (let i = 0; i < ct.length; i += 8192) bin += String.fromCharCode(...ct.subarray(i, i + 8192));
      collEnc = {v: 1, iter: 600000, salt: b64(salt), iv: b64(iv), ct: btoa(bin)};
    }
    S.collChanged = Object.keys(cdiff).length; S.collEnc = !!collEnc;
    S.total = D.rows.length; S.result = JSON.stringify({new: nw, collChanged: S.collChanged, collEnc});
  } catch (e) { S.fatal = String(e.message || e); }
  S.done = true;
})();
'started';
