import React, { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { workApi } from '../../api/workApi';
import { STATUS_LABELS, TONES, card, formatDate, input, primaryButton, reason } from './shared';

const TaskRow = ({ task }) => (
  <li className="py-2 flex flex-wrap justify-between gap-2 border-t border-outline-variant/20">
    <Link to={task.link} className="text-primary hover:underline font-semibold">{task.title}</Link>
    <span className="text-xs text-on-surface-variant">
      {[task.who || 'Unassigned', task.team, task.due_date && `due ${formatDate(task.due_date)}`].filter(Boolean).join(' · ')}
      {task.days_late && <b className="text-error"> · {task.days_late} day{task.days_late > 1 ? 's' : ''} late</b>}
    </span>
  </li>
);

const BugRow = ({ bug }) => (
  <li className="py-2 flex flex-wrap justify-between gap-2 border-t border-outline-variant/20">
    <Link to={bug.link} className="text-primary hover:underline font-semibold">#{bug.id} {bug.title}</Link>
    <span className="text-xs text-on-surface-variant flex items-center gap-2">
      <span className={`rounded px-2 py-0.5 font-semibold capitalize ${TONES[bug.severity]}`}>{bug.severity}</span>
      {STATUS_LABELS[bug.status]} · {bug.who ? `fixer: ${bug.who}` : 'no fixer yet'}
    </span>
  </li>
);

const Dashboard = ({ onGiveTask, onError }) => {
  const [data, setData] = useState(null);
  const [teamId, setTeamId] = useState('');
  const [days, setDays] = useState(7);
  const [view, setView] = useState('attention');

  const load = useCallback(async () => {
    try {
      setData(await workApi.dashboard({ team_id: teamId || undefined, days }));
    } catch (err) {
      onError(reason(err));
    }
  }, [teamId, days, onError]);

  useEffect(() => { load(); }, [load]);

  if (!data) return <p className="text-on-surface-variant">Loading…</p>;

  const period = days === 7 ? 'this week' : 'in 30 days';
  const tiles = [
    ['open', 'Open tasks', data.open.length],
    ['overdue', 'Overdue', data.overdue.length, data.overdue.length > 0],
    ['done', `Done ${period}`, data.done.length],
    data.shows_bugs && ['bugs', 'Open bugs', data.bugs.length],
  ].filter(Boolean);

  // Late work, then the bugs that are serious or that nobody has taken.
  const urgentBugs = data.bugs.filter((b) => ['critical', 'high'].includes(b.severity) || !b.who);
  const lists = {
    attention: ['Needs attention', data.overdue, urgentBugs],
    open: ['Open tasks', data.open, []],
    overdue: ['Overdue tasks', data.overdue, []],
    done: [`Done ${period}`, data.done, []],
    bugs: ['Open bugs', [], data.bugs],
  };
  const [heading, tasks, bugs] = lists[view];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap gap-2 items-center">
        <select aria-label="Team" value={teamId} onChange={(e) => setTeamId(e.target.value)} className={`${input} !w-auto`}>
          <option value="">All my teams</option>
          {data.teams.map((t) => <option key={t.id} value={t.id}>{t.organisation} — {t.name}</option>)}
        </select>
        <select aria-label="Period" value={days} onChange={(e) => setDays(Number(e.target.value))} className={`${input} !w-auto`}>
          <option value={7}>Last 7 days</option>
          <option value={30}>Last 30 days</option>
        </select>
        <button type="button" onClick={onGiveTask} className={`${primaryButton} ml-auto`}>+ Give a task</button>
      </div>

      <div className="grid gap-3 grid-cols-2 md:grid-cols-4">
        {tiles.map(([key, label, number, alarm]) => (
          <button key={key} type="button" aria-pressed={view === key} onClick={() => setView(view === key ? 'attention' : key)}
            className={`${card} text-left ${view === key ? 'ring-2 ring-primary' : ''}`}>
            <span className={`block font-headline text-3xl font-bold ${alarm ? 'text-error' : 'text-on-surface'}`}>{number}</span>
            <span className="text-xs uppercase font-bold text-on-surface-variant">{label}</span>
          </button>
        ))}
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        {data.cards.map((team) => {
          const total = team.open + team.done;
          const percent = total ? Math.round((team.done / total) * 100) : 0;
          return (
            <section key={team.id} className={card} aria-label={team.name}>
              <h2 className="font-headline text-lg font-bold">{team.name} <span className="text-xs font-label text-on-surface-variant">{team.organisation}</span></h2>
              <div role="progressbar" aria-label={`${team.name} progress`} aria-valuenow={percent} aria-valuemin={0} aria-valuemax={100} className="h-2 my-2 rounded-full bg-surface-container-high overflow-hidden">
                <div className="h-full bg-primary" style={{ width: `${percent}%` }} />
              </div>
              <p className="text-sm text-on-surface-variant">
                {total ? `${team.done} of ${total} tasks done (${percent}%)` : 'No tasks yet'}
              </p>
              <p className="text-sm">
                <span className={team.overdue ? 'text-error font-semibold' : ''}>{team.overdue} overdue</span>
                {team.bugs > 0 && ` · ${team.bugs} open bug${team.bugs > 1 ? 's' : ''}`}
                {team.critical > 0 && <span className="text-error font-semibold"> · {team.critical} critical</span>}
              </p>
            </section>
          );
        })}
      </div>

      <section className={card}>
        <h2 className="font-headline text-lg font-bold mb-2">{heading}</h2>
        {!tasks.length && !bugs.length && <p className="text-sm text-on-surface-variant">{view === 'attention' ? 'Nothing is late or urgent.' : 'Nothing here.'}</p>}
        <ul className="text-sm">
          {tasks.map((t) => <TaskRow key={`t${t.id}`} task={t} />)}
          {bugs.map((b) => <BugRow key={`b${b.id}`} bug={b} />)}
        </ul>
      </section>

      <section className={`${card} overflow-x-auto`}>
        <h2 className="font-headline text-lg font-bold mb-2">People</h2>
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-xs uppercase text-on-surface-variant">
              <th className="py-2">Person</th><th>Open tasks</th><th>Overdue</th>{data.shows_bugs && <th>Open bugs</th>}<th>Done {period}</th>
            </tr>
          </thead>
          <tbody>
            {data.people.map((row) => (
              <tr key={row.person.id} className="border-t border-outline-variant/20">
                <td className="py-2 font-semibold">{row.person.username}</td>
                <td>{row.open}</td>
                <td className={row.overdue ? 'text-error font-bold' : ''}>{row.overdue}</td>
                {data.shows_bugs && <td>{row.bugs}</td>}
                <td>{row.done}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
};

export default Dashboard;
