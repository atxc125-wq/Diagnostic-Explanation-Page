// 絞り込み。data-filter に指定したものだけを残し、空になった見出しは隠す。
for (const input of document.querySelectorAll('[data-filter]')) {
  const items = [...document.querySelectorAll(input.dataset.filter)];
  const count = input.closest('p').nextElementSibling;
  const norm = s => s.normalize('NFKC').toLowerCase();
  input.addEventListener('input', () => {
    const words = norm(input.value).split(/\s+/).filter(Boolean);
    let n = 0;
    for (const el of items) {
      const hit = words.every(w => norm(el.textContent).includes(w));
      el.hidden = !hit;
      if (hit) n++;
    }
    for (const g of document.querySelectorAll('[data-group]')) g.hidden = !items.some(el => g.contains(el) && !el.hidden);
    count.textContent = words.length ? (n ? `${n}件` : '見つかりません。別の言葉で試してください。') : '';
  });
}

// ヘッダーの検索。search-data.js の一覧から探す。
{
  const q = document.querySelector('#q'), hits = document.querySelector('#hits'), base = document.body.dataset.base;
  const norm = s => s.normalize('NFKC').toLowerCase();
  const rows = (window.SEARCH || []).map(r => [norm(r[0]), norm(r[0] + ' ' + r[1]), r]);
  const close = () => { hits.hidden = true; };
  const show = () => {
    const words = norm(q.value).split(/\s+/).filter(Boolean);
    hits.replaceChildren();
    if (!words.length) return close();
    const found = rows.filter(r => words.every(w => r[1].includes(w)));
    // 題に含まれるものを先に出す
    found.sort((a, b) => words.every(w => b[0].includes(w)) - words.every(w => a[0].includes(w)));
    for (const [, , [title, note, url]] of found.slice(0, 30)) {
      const a = document.createElement('a'), b = document.createElement('b'), s = document.createElement('span');
      a.href = base + url; b.textContent = title; s.textContent = note;
      a.append(b, s); hits.append(a);
    }
    if (!found.length) {
      const p = document.createElement('p');
      p.textContent = '見つかりません。別の言葉で試してください。';
      hits.append(p);
    }
    hits.hidden = false;
  };
  q.addEventListener('input', show);
  q.addEventListener('focus', show);
  hits.addEventListener('click', close);
  document.addEventListener('click', e => { if (!e.target.closest('#sform')) close(); });
  document.querySelector('#sform').addEventListener('focusout', e => { if (e.relatedTarget && !e.relatedTarget.closest('#sform')) close(); });
  document.querySelector('#sform').addEventListener('submit', e => { e.preventDefault(); hits.querySelector('a')?.click(); });
  document.querySelector('#sform').addEventListener('keydown', e => {
    if (e.key === 'Escape') { close(); q.blur(); return; }
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    const list = [q, ...hits.querySelectorAll('a')];
    const i = list.indexOf(document.activeElement) + (e.key === 'ArrowDown' ? 1 : -1);
    if (list[i]) { e.preventDefault(); list[i].focus(); }
  });
}
