import React, { useCallback, useEffect, useState } from 'react';
import { apiErrorMessage } from '../../api/bulkApi';

/** Loads and then refreshes every 20 s, so blockers show up without reloading the page. */
export const useLive = (loader, deps, onError, everyMs = 20000) => {
  const [data, setData] = useState(null);
  const [version, setVersion] = useState(0);
  const key = JSON.stringify(deps);
  useEffect(() => { setData(null); }, [key]);
  useEffect(() => {
    let cancelled = false;
    const run = () => loader()
      .then((d) => !cancelled && setData(d))
      .catch((err) => !cancelled && onError?.(apiErrorMessage(err, 'Could not load data')));
    run();
    const timer = everyMs ? setInterval(() => !document.hidden && run(), everyMs) : null;
    return () => { cancelled = true; if (timer) clearInterval(timer); };
  }, [key, version]);
  return [data, useCallback(() => setVersion((v) => v + 1), [])];
};

export const card = 'bg-surface-container-lowest border border-outline-variant/30 rounded-2xl shadow-sm p-4';
export const softBtn = 'px-3 py-2 rounded-xl bg-surface-container-high text-sm font-label font-semibold disabled:opacity-50';

export const inZone = (iso, zone, options = { hour: '2-digit', minute: '2-digit', day: 'numeric', month: 'short' }) =>
  (iso ? new Intl.DateTimeFormat('en-IN', { timeZone: zone, ...options }).format(new Date(iso)) : '—');

/** UTC timestamp -> value for <input type="datetime-local"> in the team's time zone. */
export const toLocalInput = (iso, zone) =>
  (iso ? new Intl.DateTimeFormat('sv-SE', { timeZone: zone, dateStyle: 'short', timeStyle: 'short' })
    .format(new Date(iso)).replace(' ', 'T') : '');

export const addDays = (day, n) => new Date(Date.parse(`${day}T00:00:00Z`) + n * 86400000).toISOString().slice(0, 10);

const STATUS_STYLE = {
  Draft: 'bg-surface-container-high text-on-surface-variant',
  Assigned: 'bg-sky-100 text-sky-800',
  Started: 'bg-amber-100 text-amber-800',
  'In Progress': 'bg-amber-100 text-amber-800',
  Blocked: 'bg-error-container text-on-error-container',
  Completed: 'bg-emerald-100 text-emerald-800',
};
export const Badge = ({ label, tone }) => (
  <span className={`px-2 py-0.5 rounded-full text-[11px] font-label font-bold whitespace-nowrap ${tone || STATUS_STYLE[label] || STATUS_STYLE.Draft}`}>{label}</span>
);
export const priorityTone = { high: 'bg-error/10 text-error', medium: 'bg-surface-container-high text-on-surface-variant', low: 'bg-surface-container-low text-on-surface-variant' };

export const Empty = ({ children }) => (
  <div className={`${card} text-sm text-center text-on-surface-variant py-8`}>{children}</div>
);
