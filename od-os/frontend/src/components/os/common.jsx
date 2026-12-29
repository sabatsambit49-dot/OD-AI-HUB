import React, { useCallback, useEffect, useState } from 'react';
import { reason } from '../work/shared';

const pad = (n) => String(n).padStart(2, '0');
export const today = () => { const d = new Date(); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`; };
export const thisMonth = () => today().slice(0, 7);
export const clock = (v) => (v ? new Date(v).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '—');
export const label = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1).replace(/_/g, ' ') : '');

export const saveBlob = (blob, name) => {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  link.click();
  URL.revokeObjectURL(url);
};

// Load something from the server, with a way to reload and an error to show.
export const useLoad = (fetcher, deps) => {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [version, setVersion] = useState(0);
  useEffect(() => {
    let cancelled = false;
    setError('');
    fetcher()
      .then((d) => { if (!cancelled) setData(d); })
      .catch((e) => { if (!cancelled) { setData(null); setError(reason(e)); } });
    return () => { cancelled = true; };
  }, [...deps, version]);
  const reload = useCallback(() => setVersion((v) => v + 1), []);
  return { data, error, setError, reload };
};

export const Page = ({ title, actions, error, children }) => (
  <main className="max-w-6xl mx-auto w-full px-4 py-6 space-y-4">
    <header className="flex flex-wrap items-center justify-between gap-3">
      <h1 className="font-headline text-2xl font-bold text-on-surface">{title}</h1>
      <div className="flex flex-wrap gap-2">{actions}</div>
    </header>
    {error && <div role="alert" className="p-3 rounded-xl bg-error/10 text-error text-sm">{error}</div>}
    {children}
  </main>
);

export const Empty = ({ children }) => <p className="text-sm text-on-surface-variant py-2">{children}</p>;

export const Chip = ({ children, tone = 'bg-surface-container-high text-on-surface-variant' }) => (
  <span className={`text-xs font-bold px-2 py-0.5 rounded-full whitespace-nowrap ${tone}`}>{children}</span>
);
