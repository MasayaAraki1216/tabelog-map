// 日時と人数でネット予約の空きがある店を確かめる（Claude in Chrome の javascript_tool で、tabelog.com のタブで実行）。
// 先に window.__vq = {date:'20261219', time:'1900', people:4, cands:[{id:'13057827', area:'/tokyo/A1311/A131102/'}, ...]} を入れておく。
// 食べログの公開の「空席あり（ネット予約）」検索ページを地域ごとに読み、候補の店が載っていれば、予約できる時刻を集める。
// 結果は window.__vr（{done, res:{店ID:[予約できる時刻HHMM…]}, pages}）。会話には時刻だけを返し、URLは search 側で組み立てる。
window.__vr = {done: false, res: {}, pages: 0, err: []};
(async () => {
  const Q = window.__vq, R = window.__vr;
  const byArea = {};
  for (const c of Q.cands) (byArea[c.area] = byArea[c.area] || new Set()).add(String(c.id));
  for (const [area, ids] of Object.entries(byArea)) {
    const left = new Set(ids);
    for (let p = 1; p <= 20 && left.size; p++) {
      const u = area + 'rstLst/' + (p > 1 ? p + '/' : '') + '?vac_net=1&svd=' + Q.date + '&svt=' + Q.time + '&svps=' + Q.people;
      let d;
      try { d = new DOMParser().parseFromString(await (await fetch(u, {credentials: 'include'})).text(), 'text/html'); } catch (e) { R.err.push(area); break; }
      R.pages++;
      const items = [...d.querySelectorAll('[data-rst-id]')];
      if (!items.length) break;
      for (const el of items) {
        const id = el.dataset.rstId; if (!left.has(id)) continue;
        const box = el.closest('li, .list-rst, [class*="list-rst"]') || el;
        const times = [...new Set([...box.querySelectorAll('a[href*="booking/form/new"]')].map(a => { const m = (a.getAttribute('href') || '').match(/visit_time=(\d{4})/); return m && m[1]; }).filter(Boolean))];
        R.res[id] = times; left.delete(id);
      }
      await new Promise(r => setTimeout(r, 600));
    }
  }
  R.done = true;
})();
'started';
