import React, { useState } from 'react';
import { dp } from '../../api/dailyPlanApi';
import { apiErrorMessage } from '../../api/bulkApi';
import { inputCls } from '../management/catalog/shared';
import { Badge, card, Empty, inZone, softBtn, useLive } from './common';

const pct = (v) => (v === null || v === undefined ? '—' : `${v}%`);
const Stat = ({ value, label, alert }) => (
  <div className={card}>
    <div className={`text-2xl font-headline font-bold ${alert ? 'text-error' : ''}`}>{value}</div>
    <div className="text-xs font-label text-on-surface-variant">{label}</div>
  </div>
);
const Bar = ({ row }) => {
  const seg = (n, color, name) => n > 0 && <div className={color} style={{ width: `${(100 * n) / row.assigned}%` }} title={`${n} ${name}`} />;
  return (
    <div className="flex h-3 rounded-full overflow-hidden bg-surface-container-high" role="img"
      aria-label={`${row.completed} done, ${row.in_progress} in progress, ${row.blocked} blocked, ${row.not_started} not started`}>
      {row.assigned > 0 && <>{seg(row.completed, 'bg-emerald-600', 'done')}{seg(row.in_progress, 'bg-amber-400', 'in progress')}{seg(row.blocked, 'bg-red-600', 'blocked')}</>}
    </div>
  );
};

export const ProgressTab = ({ teamId, date, zone, notify }) => {
  const [data, reload] = useLive(() => dp.get('/progress', { team_id: teamId, date }), [teamId, date], (m) => notify(m, 'error'));
  const [open, setOpen] = useState(null);
  const [comment, setComment] = useState('');
  if (!data) return <Empty>Loading progress…</Empty>;
  const t = data.totals;

  const update = async (task, kind) => {
    try {
      await dp.post(`/tasks/${task.id}/events`, { kind, comment: comment || null });
      setComment('');
      reload();
    } catch (err) { notify(apiErrorMessage(err, 'Could not update'), 'error'); }
  };

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <Stat value={pct(t.done_pct)} label={`done (${t.completed} of ${t.assigned})`} />
        <Stat value={t.blocked} label="blocked now" alert={t.blocked > 0} />
        <Stat value={pct(t.on_time_pct_7d)} label={`on time, 7 days (${t.completed_7d} completed)`} />
        <Stat value={t.pending} label="pending" />
        <Stat value={t.carried_in} label="carried over" />
        <Stat value={t.quiet} label="without recent update" alert={t.quiet > 0} />
        <Stat value={pct(t.load_pct)} label={`team load (${t.hours} of ${t.capacity} h)`} alert={t.load_pct > 110} />
      </div>

      {data.blocked.length > 0 && (
        <div className="p-3 rounded-xl bg-error-container text-on-error-container text-sm space-y-1">
          <p className="font-label font-bold">Needs you now</p>
          {data.blocked.map((v) => <p key={v.id}>{v.person_name}: {v.title} — {v.blocker}</p>)}
        </div>
      )}

      <div className={`${card} space-y-3`}>
        <p className="text-xs text-on-surface-variant flex flex-wrap gap-3">
          <span><i className="inline-block w-2.5 h-2.5 bg-emerald-600 mr-1" />Done</span>
          <span><i className="inline-block w-2.5 h-2.5 bg-amber-400 mr-1" />In progress</span>
          <span><i className="inline-block w-2.5 h-2.5 bg-red-600 mr-1" />Blocked</span>
          <span>Sorted: blocked first, then quiet, then lowest done rate.</span>
        </p>
        {data.people.length === 0 && <p className="text-sm text-on-surface-variant">No team members.</p>}
        {data.people.map((row) => (
          <div key={row.person_id} className="border-t border-outline-variant/30 pt-3">
            <button type="button" className="w-full text-left space-y-1.5" onClick={() => setOpen(open === row.person_id ? null : row.person_id)} aria-expanded={open === row.person_id}>
              <span className="flex flex-wrap items-center gap-2 text-sm">
                <b>{row.name}</b>
                <span className="text-xs text-on-surface-variant">{pct(row.done_pct)} done · load {pct(row.load_pct)} · on time {pct(row.week_on_time_pct)}</span>
                {row.overloaded && <Badge label="overloaded" tone="bg-error text-white" />}
                {row.needs_help && <Badge label="may need help" tone="bg-amber-100 text-amber-800" />}
              </span>
              <Bar row={row} />
            </button>
            {open === row.person_id && (
              <ul className="mt-2 space-y-2">
                {row.tasks.length === 0 && <li className="text-xs text-on-surface-variant">No published tasks.</li>}
                {row.tasks.map((v) => (
                  <li key={v.id} className="text-sm flex flex-wrap items-center gap-2">
                    <Badge label={v.status_label} />
                    <span>{v.title}</span>
                    <span className="text-xs text-on-surface-variant">updated {inZone(v.last_update, zone)}{v.quiet && ' · quiet'}</span>
                    <select aria-label={`Set status of ${v.title}`} className="text-xs border border-outline-variant/50 rounded-lg px-1 py-0.5 bg-surface-container-lowest" value=""
                      onChange={(e) => e.target.value && update(v, e.target.value)}>
                      <option value="">Set status…</option>
                      <option value="started">Started</option><option value="progress">In Progress</option>
                      <option value="blocked">Blocked (needs comment)</option><option value="completed">Completed</option>
                    </select>
                  </li>
                ))}
                <li className="flex gap-2"><input className={inputCls} placeholder="Comment or blocker for the status you set" value={comment} onChange={(e) => setComment(e.target.value)} /></li>
              </ul>
            )}
          </div>
        ))}
      </div>
      <p className="text-xs text-on-surface-variant">These figures show where help is needed. Estimates can be off, so talk to the person before drawing conclusions.</p>
    </div>
  );
};

export const TrendsTab = ({ teamId, notify }) => {
  const [data] = useLive(() => dp.get('/trends', { team_id: teamId }), [teamId], (m) => notify(m, 'error'), 60000);
  const [person, setPerson] = useState('');
  if (!data) return <Empty>Loading trends…</Empty>;
  const weeks = person ? data.people.find((p) => String(p.person_id) === person)?.weeks || [] : data.team;
  return (
    <div className={`${card} space-y-3 overflow-x-auto`}>
      <select aria-label="Whose trend" className={`${softBtn} !bg-surface-container-lowest border border-outline-variant/40`} value={person} onChange={(e) => setPerson(e.target.value)}>
        <option value="">Whole team</option>
        {data.people.map((p) => <option key={p.person_id} value={p.person_id}>{p.name}</option>)}
      </select>
      <table className="w-full text-sm text-left">
        <thead className="text-xs uppercase font-label text-on-surface-variant"><tr><th className="py-2 pr-3">Week of</th><th className="pr-3">Done rate</th><th>On time</th></tr></thead>
        <tbody className="divide-y divide-outline-variant/20">
          {weeks.map((w) => (
            <tr key={w.week}>
              <td className="py-2 pr-3 whitespace-nowrap">{w.week}</td>
              <td className="pr-3 w-1/2">
                <div className="flex items-center gap-2">
                  <div className="flex-1 h-2 rounded-full bg-surface-container-high overflow-hidden"><div className="h-2 bg-emerald-600" style={{ width: `${w.done_pct || 0}%` }} /></div>
                  <span className="text-xs whitespace-nowrap">{pct(w.done_pct)} ({w.done}/{w.planned})</span>
                </div>
              </td>
              <td className="text-xs whitespace-nowrap">{pct(w.on_time_pct)} ({w.on_time}/{w.completed})</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};
