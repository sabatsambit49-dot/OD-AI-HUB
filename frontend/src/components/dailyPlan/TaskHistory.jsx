import React from 'react';
import { dp } from '../../api/dailyPlanApi';
import { inZone, useLive } from './common';

const TaskHistory = ({ taskId, zone, version }) => {
  const [events] = useLive(() => dp.get(`/tasks/${taskId}/events`), [taskId, version], undefined, 0);
  if (!events) return <p className="text-xs text-on-surface-variant">Loading…</p>;
  if (!events.length) return <p className="text-xs text-on-surface-variant">No updates yet.</p>;
  return (
    <ul className="text-xs space-y-1 border-l-2 border-outline-variant/50 pl-3">
      {events.map((e) => (
        <li key={e.id}>
          <b>{e.label}</b> · {e.actor} · {inZone(e.at, zone)}
          {e.comment && <span className="block text-on-surface-variant">{e.comment}</span>}
        </li>
      ))}
    </ul>
  );
};

export default TaskHistory;
