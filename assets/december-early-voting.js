/* The complete parish list is in the HTML. Search and order are optional. */
(() => {
  const list = document.getElementById('dec-parish-list');
  if (!list) return;
  const rows = Array.from(list.children);
  const query = document.getElementById('dec-query');
  const sort = document.getElementById('dec-sort');
  const message = document.getElementById('dec-matches');
  const normalize = value => value.toLowerCase().replace(/\bsaint\b|\bst\./g, 'st')
    .replace(/[^a-z0-9]/g, '');

  function filter() {
    const term = normalize(query.value);
    let count = 0;
    rows.forEach(row => {
      const name = normalize(row.dataset.parish);
      const matches = name.includes(term) || /^\d{1,2}$/.test(term) && Number(row.dataset.code) === Number(term);
      row.hidden = !matches;
      if (matches) count++;
    });
    message.textContent = count ? `${count} of ${rows.length} parishes shown.` : 'No matching parish. Try another name or number.';
  }

  function order() {
    const byName = (a, b) => a.dataset.parish.localeCompare(b.dataset.parish);
    const ballots = row => row.dataset.total === '' ? -1 : Number(row.dataset.total);
    const ordered = [...rows].sort(sort.value === 'total' ?
      (a, b) => ballots(b) - ballots(a) || byName(a, b) : byName);
    list.append(...ordered);
    filter();
  }

  query.addEventListener('input', filter);
  sort.addEventListener('change', order);
  document.getElementById('dec-controls').hidden = false;
  filter();
})();
