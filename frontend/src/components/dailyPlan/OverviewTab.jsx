import React from 'react';
import { dp } from '../../api/dailyPlanApi';
import { Badge, card, Empty, useLive } from './common';

const pct = (v) => (v === null || v === undefined ? '—' : `${v}%`);

/** Every team the viewer is allowed to see, with blockers first. */
const OverviewTab = ({ date, onOpen, notify }) => {
  const [data] = useLive(() => dp.get('/overview', { date }), [date], (m) => notify(m, 'error'));
  if (!data) return <Empty>Loading your teams…</Empty>;
  if (!data.teams.length) return <Empty>No teams yet. Create roles, add people, then create a team under Team &amp; Roles.</Empty>;
  return (
    <div className="space-y-4">
      {data.blocked.length > 0 && (
        <div className="p-3 rounded-xl bg-error-container text-on-error-container text-sm space-y-1">
          <p className="font-label font-bold">Blocked now ({data.blocked.length})</p>
          {data.blocked.map((v) => <p key={v.id}>{v.team_name} · {v.person_name}: {v.title} — {v.blocker}</p>)}
        </div>
      )}
      <div className="grid md:grid-cols-2 gap-3">
        {data.teams.map((t) => (
          <section key={t.id} className={`${card} space-y-2`}>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="font-headline font-bold flex-1">{t.name}</h3>
              <Badge label={t.plan_status ? `Plan: ${t.plan_status}` : 'No plan yet'} tone="bg-surface-container-high text-on-surface" />
              {t.drafts > 0 && <Badge label={`${t.drafts} to approve`} tone="bg-violet-100 text-violet-800" />}
            </div>
            <p className="text-sm">{pct(t.done_pct)} done ({t.completed} of {t.assigned}) · {t.blocked} blocked · {t.quiet} quiet · load {pct(t.load_pct)} · {t.members} member(s)</p>
            {t.needs_help.length > 0 && <p className="text-xs text-amber-700">May need help: {t.needs_help.join(', ')}</p>}
            <div className="flex gap-3 text-xs font-label font-bold text-primary">
              <button type="button" onClick={() => onOpen('plan', t.id)}>Open plan</button>
              <button type="button" onClick={() => onOpen('progress', t.id)}>Progress</button>
            </div>
          </section>
        ))}
      </div>
    </div>
  );
};

export default OverviewTab;
