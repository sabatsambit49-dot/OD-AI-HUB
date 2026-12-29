import { useEffect } from 'react';

// On phones every table is shown as cards (see mobile.css). Each cell needs to know its column's name.
const label = () => {
  document.querySelectorAll('#root table').forEach((table) => {
    const names = [...table.querySelectorAll('thead th')].map((th) => (th.querySelector('input') ? '' : th.textContent.trim()));
    table.querySelectorAll('tbody tr').forEach((row) => {
      [...row.children].forEach((cell, n) => {
        const name = cell.colSpan > 1 ? '' : names[n] || '';
        if (cell.getAttribute('data-label') !== name) cell.setAttribute('data-label', name);
      });
    });
  });
};

export default function useCardTables() {
  useEffect(() => {
    let frame = 0;
    const watcher = new MutationObserver(() => { cancelAnimationFrame(frame); frame = requestAnimationFrame(label); });
    watcher.observe(document.getElementById('root'), { childList: true, subtree: true });
    label();
    return () => { watcher.disconnect(); cancelAnimationFrame(frame); };
  }, []);
}
