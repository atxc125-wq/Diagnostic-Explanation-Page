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
