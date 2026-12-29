import React from 'react';
import { dp } from '../../api/dailyPlanApi';
import { linkBtn } from '../management/catalog/shared';
import { card, inZone, useLive } from './common';

const Notifications = ({ zone }) => {
  const [items, reload] = useLive(() => dp.get('/notifications'), []);
  const unread = (items || []).filter((n) => !n.read);
  if (!items?.length) return null;
  return (
    <details className={`${card} text-sm`}>
      <summary className="cursor-pointer font-label font-bold">Notices {unread.length > 0 && <span className="ml-1 px-2 rounded-full bg-primary text-on-primary text-xs">{unread.length} new</span>}</summary>
      {unread.length > 0 && <button type="button" className={linkBtn} onClick={() => dp.post('/notifications/read').then(reload)}>Mark all read</button>}
      <ul className="mt-2 space-y-2 max-h-72 overflow-y-auto">
        {items.map((n) => (
          <li key={n.id} className={n.read ? 'opacity-60' : ''}>
            <b>{n.title}</b> <span className="text-xs text-on-surface-variant">{inZone(n.at, zone)}</span>
            {n.body && <span className="block text-xs">{n.body}</span>}
          </li>
        ))}
      </ul>
    </details>
  );
};

export default Notifications;
