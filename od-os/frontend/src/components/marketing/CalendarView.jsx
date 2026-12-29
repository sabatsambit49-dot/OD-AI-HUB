import React, { useEffect, useState } from 'react';
import { marketingApi } from '../../api/marketingApi';
import { card, quietButton, reason } from '../work/shared';
import { STATUS } from './ui';

const pad = (n) => String(n).padStart(2, '0');
const monthKey = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}`;

const CalendarView = ({ brandId, version, canCreate, onOpen, onNew, onError }) => {
  const [month, setMonth] = useState(() => new Date(new Date().getFullYear(), new Date().getMonth(), 1));
  const [items, setItems] = useState([]);

  useEffect(() => {
    let cancelled = false;
    marketingApi.content({ month: monthKey(month), brand_id: brandId || undefined })
      .then((data) => { if (!cancelled) setItems(data); })
      .catch((err) => onError(reason(err)));
    return () => { cancelled = true; };
  }, [month, brandId, version]);

  const shift = (n) => setMonth((m) => new Date(m.getFullYear(), m.getMonth() + n, 1));
  const days = new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate();
  const blanks = (month.getDay() + 6) % 7; // the week starts on Monday

  return (
    <div className={card}>
      <div className="flex items-center justify-between mb-3">
        <button type="button" className={quietButton} onClick={() => shift(-1)}>Previous</button>
        <h2 className="font-headline font-bold text-on-surface">{month.toLocaleDateString([], { month: 'long', year: 'numeric' })}</h2>
        <button type="button" className={quietButton} onClick={() => shift(1)}>Next</button>
      </div>
      <div className="overflow-x-auto">
        <div className="grid grid-cols-7 gap-1 min-w-[640px]">
          {['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map((d) => <div key={d} className="text-xs font-bold text-on-surface-variant px-1">{d}</div>)}
          {Array.from({ length: blanks }, (_, n) => <div key={`b${n}`} />)}
          {Array.from({ length: days }, (_, n) => {
            const date = `${monthKey(month)}-${pad(n + 1)}`;
            return (
              <div key={date} className="min-h-[5.5rem] border border-outline-variant/30 rounded-lg p-1 space-y-1">
                <div className="flex justify-between text-xs text-on-surface-variant">
                  <span>{n + 1}</span>
                  {canCreate && <button type="button" aria-label={`Add content on ${date}`} className="font-bold hover:text-primary" onClick={() => onNew({ publish_at: `${date}T10:00` })}>+</button>}
                </div>
                {items.filter((i) => i.publish_at?.startsWith(date)).map((i) => (
                  <button key={i.id} type="button" onClick={() => onOpen(i.id)} title={`${i.brand_name} · ${i.platform} · ${STATUS[i.status][0]}`}
                    className={`block w-full text-left text-[11px] leading-tight rounded px-1 py-0.5 truncate ${STATUS[i.status][1]}`}>
                    {i.publish_at.slice(11, 16)} {i.title}
                  </button>
                ))}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};

export default CalendarView;
