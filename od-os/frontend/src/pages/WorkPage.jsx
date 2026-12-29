import React, { useCallback, useEffect, useState } from 'react';
import { useLocation, useSearchParams } from 'react-router-dom';
import PasswordModal from '../components/work/PasswordModal';
import { useAuth } from '../context/AuthContext';
import { workApi } from '../api/workApi';
import MyDashboard from '../components/work/MyDashboard';
import Dashboard from '../components/work/Dashboard';
import TasksPanel from '../components/work/TasksPanel';
import BugsPanel from '../components/work/BugsPanel';
import SetupPanel from '../components/work/SetupPanel';
import Toast from '../components/common/Toast';
import { reason } from '../components/work/shared';

const WorkPage = () => {
  const { user, loading } = useAuth();
  const [me, setMe] = useState(null);
  const [error, setError] = useState('');
  const [params, setParams] = useSearchParams();
  const { key: focusKey } = useLocation();
  const [changingPassword, setChangingPassword] = useState(false);
  const clearError = useCallback(() => setError(''), []);

  const loadMe = useCallback(async () => {
    try { setMe(await workApi.me()); } catch (err) { setError(reason(err)); }
  }, []);

  useEffect(() => {
    setMe(null);
    if (user) loadMe();
  }, [user?.id, loadMe]);

  if (!user) {
    return <div className="p-10 text-center text-on-surface-variant">{loading ? 'Loading…' : 'Sign in to see your work.'}</div>;
  }

  const tabs = me ? [
    !me.is_admin && ['home', 'My Dashboard'],
    ['mine', 'My Tasks'],
    me.can_view_team && ['dashboard', 'Team Dashboard'],
    me.can_view_team && ['team', 'Team Work'],
    me.bug_view.length > 0 && ['bugs', 'Bugs'],
    me.is_admin && ['setup', 'People & Roles'],
  ].filter(Boolean) : [];
  const tab = tabs.some(([key]) => key === params.get('tab')) ? params.get('tab') : (me && !me.is_admin ? 'home' : 'mine');

  return (
    <main className="max-w-5xl mx-auto w-full px-4 py-8 space-y-5">
      <header>
        <button type="button" onClick={() => setChangingPassword(true)} className="float-right text-sm font-semibold text-primary hover:underline">Change password</button>
        <h1 className="font-headline text-3xl font-bold text-on-surface">My Work</h1>
        {me && (
          <p className="text-sm text-on-surface-variant">
            {[me.is_admin && 'Administrator', ...me.memberships.map((m) => `${m.role} in ${m.team.name} (${m.team.organisation})`)].filter(Boolean).join(' · ') || 'You are not in a team yet. An admin can add you.'}
          </p>
        )}
      </header>
      <div className="flex flex-wrap gap-2" role="tablist">
        {tabs.map(([key, label]) => (
          <button key={key} type="button" role="tab" aria-selected={tab === key} onClick={() => setParams({ tab: key })}
            className={`px-4 py-2 rounded-xl text-sm font-label font-semibold ${tab === key ? 'bg-primary text-on-primary' : 'bg-surface-container-high text-on-surface-variant'}`}>
            {label}
          </button>
        ))}
      </div>
      {me && tab === 'home' && <MyDashboard key={focusKey} me={me} userId={user.id} onError={setError} />}
      {me && (tab === 'mine' || tab === 'team') && (
        <TasksPanel key={tab} me={me} scope={tab} userId={user.id} focus={Number(params.get('task'))} focusKey={focusKey} onError={setError} />
      )}
      {me && tab === 'dashboard' && <Dashboard onGiveTask={() => setParams({ tab: 'team' })} onError={setError} />}
      {me && tab === 'bugs' && <BugsPanel me={me} focus={Number(params.get('bug'))} focusKey={focusKey} onError={setError} />}
      {changingPassword && <PasswordModal onClose={() => setChangingPassword(false)} />}
      {me && tab === 'setup' && <SetupPanel onError={setError} onChanged={loadMe} />}
      {error && <Toast message={error} type="error" onClose={clearError} />}
    </main>
  );
};

export default WorkPage;
