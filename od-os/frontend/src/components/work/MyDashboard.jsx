import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { workApi } from '../../api/workApi';
import Today from './Today';
import { card, formatDate, primaryButton, reason } from './shared';

// Each person's own page. What it shows follows the permissions of their role.
const MyDashboard = ({ me, userId, onError }) => {
  const { canEnterData } = useAuth();
  const [tasks, setTasks] = useState(null);
  const [bugs, setBugs] = useState([]);
  const hasBugs = me.bug_view.length > 0;

  useEffect(() => {
    workApi.tasks('mine').then(setTasks).catch((err) => onError(reason(err)));
    if (hasBugs) workApi.bugs().then(setBugs).catch((err) => onError(reason(err)));
  }, [hasBugs, onError]);

  if (!tasks) return <p className="text-on-surface-variant">Loading…</p>;

  const today = new Date().toLocaleDateString('en-CA');
  const weekAgo = Date.now() - 7 * 24 * 60 * 60 * 1000;
  const open = tasks.filter((t) => t.status !== 'done');
  const toFix = bugs.filter((b) => b.assignee?.id === userId && ['open', 'in_progress'].includes(b.status));
  const reported = bugs.filter((b) => b.reporter?.id === userId);
  const coming = open.filter((t) => t.due_date > today).sort((a, b) => a.due_date.localeCompare(b.due_date)).slice(0, 5);

  const tiles = [
    ['Open tasks', open.length, '/work?tab=mine'],
    ['Overdue', open.filter((t) => t.due_date && t.due_date < today).length, '/work?tab=mine', true],
    // The server stores UTC times without saying so; "Z" reads them correctly.
    ['Done this week', tasks.filter((t) => t.completed_at && Date.parse(`${t.completed_at}Z`) >= weekAgo).length, '/work?tab=mine'],
    me.bug_manage.length > 0 && ['Bugs to fix', toFix.length, '/work?tab=bugs'],
    me.report_teams.length > 0 && ['My open bug reports', reported.filter((b) => ['open', 'in_progress'].includes(b.status)).length, '/work?tab=bugs'],
    me.report_teams.length > 0 && ['Waiting for my retest', reported.filter((b) => b.status === 'fixed').length, '/work?tab=bugs'],
  ].filter(Boolean);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap gap-2">
        <Link to="/work?tab=mine" className={primaryButton}>Add to my to-do list</Link>
        {me.report_teams.length > 0 && <Link to="/work?tab=bugs" className={primaryButton}>Report a bug</Link>}
        {canEnterData && <Link to="/management" className={primaryButton}>Enter college data</Link>}
      </div>

      <div className="grid gap-3 grid-cols-2 md:grid-cols-3">
        {tiles.map(([label, number, to, alarm]) => (
          <Link key={label} to={to} className={card}>
            <span className={`block font-headline text-3xl font-bold ${alarm && number ? 'text-error' : 'text-on-surface'}`}>{number}</span>
            <span className="text-xs uppercase font-bold text-on-surface-variant">{label}</span>
          </Link>
        ))}
      </div>

      <Today me={me} userId={userId} tasks={tasks} />

      <section className={card}>
        <h2 className="font-headline text-lg font-bold mb-2">Coming up</h2>
        {!coming.length && <p className="text-sm text-on-surface-variant">No upcoming due dates.</p>}
        <ul className="space-y-1 text-sm">
          {coming.map((t) => (
            <li key={t.id} className="flex justify-between gap-3">
              <Link to={`/work?tab=mine&task=${t.id}`} className="text-primary hover:underline">{t.title}</Link>
              <span className="text-xs text-on-surface-variant">{formatDate(t.due_date)}</span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
};

export default MyDashboard;
