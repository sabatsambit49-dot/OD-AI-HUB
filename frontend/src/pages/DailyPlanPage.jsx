import React, { useCallback, useState } from 'react';
import { Link, Navigate, useSearchParams } from 'react-router-dom';
import { dp } from '../api/dailyPlanApi';
import Toast from '../components/common/Toast';
import { inputCls } from '../components/management/catalog/shared';
import { Empty, softBtn, useLive } from '../components/dailyPlan/common';
import OverviewTab from '../components/dailyPlan/OverviewTab';
import PlanTab from '../components/dailyPlan/PlanTab';
import { ProgressTab, TrendsTab } from '../components/dailyPlan/ProgressTab';
import TeamTab from '../components/dailyPlan/TeamTab';
import SetupTab from '../components/dailyPlan/SetupTab';
import Notifications from '../components/dailyPlan/Notifications';

const DailyPlanPage = () => {
  const [params, setParams] = useSearchParams();
  const [toast, setToast] = useState(null);
  const notify = useCallback((message, type = 'success') => setToast({ message, type }), []);
  const [me, reload] = useLive(() => dp.get('/me'), [], (m) => notify(m, 'error'), 0);

  if (!me) return <div className="max-w-6xl mx-auto p-4"><Empty>Loading…</Empty></div>;
  if (me.level === 'member') return <Navigate to="/my-tasks" replace />;
  if (!me.level) return <div className="max-w-3xl mx-auto p-4"><Empty>Your account has not been added to a team.</Empty></div>;

  const teams = me.teams.filter((t) => t.can_view && t.active);
  const tabs = [['overview', 'Overview'], ['plan', 'Plan'], ['progress', 'Progress'], ['trends', 'Trends'], ['team', 'Team & Roles'], ...(me.level === 'owner' ? [['setup', 'Setup']] : [])];
  const tab = params.get('tab') || (teams.length ? 'overview' : 'team');
  const team = teams.find((t) => String(t.id) === params.get('team')) || teams[0];
  const date = params.get('date') || me.today;
  const update = (patch) => setParams({ tab, ...(team ? { team: String(team.id) } : {}), date, ...patch }, { replace: true });
  const needsTeam = ['plan', 'progress', 'trends'].includes(tab);

  return (
    <div className="max-w-6xl mx-auto px-4 py-6 space-y-4 [overflow-wrap:anywhere] [&_button]:[overflow-wrap:normal] [&_table]:[overflow-wrap:normal]">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-headline text-2xl sm:text-3xl font-bold">Team Daily Plan</h1>
          <p className="text-sm text-on-surface-variant">Signed in as {me.level}. Times are {me.timezone}.</p>
        </div>
        {me.person && <Link to="/my-tasks" className={softBtn}>My tasks</Link>}
      </div>
      <div className="flex gap-1 overflow-x-auto border-b border-outline-variant/30" role="tablist">
        {tabs.map(([key, label]) => (
          <button type="button" role="tab" aria-selected={tab === key} key={key} onClick={() => update({ tab: key })}
            className={`px-4 py-2 text-sm font-label font-bold whitespace-nowrap border-b-2 ${tab === key ? 'border-primary text-primary' : 'border-transparent text-on-surface-variant'}`}>{label}</button>
        ))}
      </div>
      {tab === 'overview' && (
        <input aria-label="Overview date" type="date" className={`${inputCls} !w-auto`} value={date} onChange={(e) => e.target.value && update({ date: e.target.value })} />
      )}
      {needsTeam && team && (
        <div className="flex flex-wrap gap-2">
          <select aria-label="Team" className={`${inputCls} !w-auto`} value={team.id} onChange={(e) => update({ team: e.target.value })}>
            {teams.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}
          </select>
          {tab !== 'trends' && <input aria-label="Plan date" type="date" className={`${inputCls} !w-auto`} value={date} onChange={(e) => e.target.value && update({ date: e.target.value })} />}
        </div>
      )}
      <Notifications zone={me.timezone} />
      {needsTeam && !team && <Empty>No teams yet. Create roles, add people, then create a team under Team &amp; Roles.</Empty>}
      {tab === 'overview' && <OverviewTab date={date} notify={notify} onOpen={(next, id) => update({ tab: next, team: String(id) })} />}
      {tab === 'plan' && team && <PlanTab team={team} date={date} zone={me.timezone} aiReady={me.ai_configured} notify={notify} />}
      {tab === 'progress' && team && <ProgressTab teamId={team.id} date={date} zone={me.timezone} notify={notify} />}
      {tab === 'trends' && team && <TrendsTab teamId={team.id} notify={notify} />}
      {tab === 'team' && <TeamTab me={me} onChanged={reload} notify={notify} />}
      {tab === 'setup' && me.level === 'owner' && <SetupTab notify={notify} />}
      {toast && <Toast {...toast} onClose={() => setToast(null)} />}
    </div>
  );
};

export default DailyPlanPage;
