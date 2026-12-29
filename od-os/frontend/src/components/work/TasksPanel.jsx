import React, { useCallback, useEffect, useState } from 'react';
import { workApi } from '../../api/workApi';
import TaskItem from './TaskItem';
import Today from './Today';
import { card, input, primaryButton, reason } from './shared';

const EMPTY = { title: '', description: '', priority: 'medium', due_date: '', team_id: '', assignee_id: '' };

const TaskForm = ({ me, forTeam, onAdded, onError }) => {
  const [form, setForm] = useState({ ...EMPTY, team_id: forTeam ? String(me.assign_teams[0]?.id || '') : '' });
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);      // phones: the form is folded away until asked for
  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value, ...(key === 'team_id' ? { assignee_id: '' } : {}) }));
  const team = me.assign_teams.find((t) => t.id === Number(form.team_id));

  const submit = async (e) => {
    e.preventDefault();
    if (team && !form.assignee_id) return onError('Choose who the task is for.');
    setBusy(true);
    try {
      await workApi.addTask({
        title: form.title,
        description: form.description || null,
        priority: form.priority,
        due_date: form.due_date || null,
        team_id: team?.id || null,
        assignee_id: team && form.assignee_id !== 'all' ? Number(form.assignee_id) : null,
        everyone_in_team: form.assignee_id === 'all',
      });
      setForm({ ...EMPTY, team_id: form.team_id });
      onAdded();
    } catch (err) {
      onError(reason(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
    {!open && <button type="button" className={`${primaryButton} w-full sm:hidden`} onClick={() => setOpen(true)}>+ New task</button>}
    <form onSubmit={submit} className={`${card} grid gap-3 md:grid-cols-6 ${open ? '' : 'max-sm:hidden'}`}>
      <input required maxLength={200} aria-label="Task title" placeholder="What needs doing?" value={form.title} onChange={set('title')} className={`${input} md:col-span-6`} />
      <textarea rows={2} aria-label="Details" placeholder="Details (optional)" value={form.description} onChange={set('description')} className={`${input} md:col-span-6`} />
      {me.assign_teams.length > 0 && (
        <>
          <select aria-label="Team" value={form.team_id} onChange={set('team_id')} className={`${input} md:col-span-2`}>
            <option value="">My own to-do list</option>
            {me.assign_teams.map((t) => <option key={t.id} value={t.id}>{t.organisation} — {t.name}</option>)}
          </select>
          <select aria-label="Assign to" value={form.assignee_id} onChange={set('assignee_id')} disabled={!team} className={`${input} md:col-span-2`}>
            <option value="">{team ? 'Assign to…' : 'Me'}</option>
            {team?.members.length > 0 && <option value="all">Everyone in this team</option>}
            {team?.members.map((p) => <option key={p.id} value={p.id}>{p.username}</option>)}
          </select>
        </>
      )}
      <select aria-label="Priority" value={form.priority} onChange={set('priority')} className={input}>
        <option value="low">Low priority</option>
        <option value="medium">Medium priority</option>
        <option value="high">High priority</option>
      </select>
      <input type="date" aria-label="Due date" value={form.due_date} onChange={set('due_date')} className={input} />
      <button type="submit" disabled={busy} className={`${primaryButton} md:col-span-6 md:justify-self-end`}>Add task</button>
      {open && <button type="button" className="sm:hidden text-sm font-semibold text-on-surface-variant" onClick={() => setOpen(false)}>Close</button>}
    </form>
    </>
  );
};

const TaskList = ({ tasks, me, showPerson, focus, focusKey, act, onDelete }) => {
  if (!tasks.length) return <p className={`${card} text-sm text-on-surface-variant`}>No tasks here.</p>;
  const ordered = [...tasks].sort((a, b) => (a.status === 'done') - (b.status === 'done') || (a.due_date || '9999').localeCompare(b.due_date || '9999'));
  return (
    <ul className="space-y-2">
      {ordered.map((t) => (
        <TaskItem key={t.id} task={t} me={me} showPerson={showPerson} focusKey={t.id === focus ? focusKey : null} act={act} onDelete={onDelete} />
      ))}
    </ul>
  );
};

// scope "mine": my to-do list. scope "team": what the people I lead are doing.
const TasksPanel = ({ me, scope, userId, focus, focusKey, onError }) => {
  const [tasks, setTasks] = useState(null);
  const [overview, setOverview] = useState([]);
  const [person, setPerson] = useState(null);

  const load = useCallback(async () => {
    try {
      setTasks(await workApi.tasks(scope));
      if (scope === 'team') setOverview(await workApi.overview());
    } catch (err) {
      onError(reason(err));
    }
  }, [scope, onError]);

  useEffect(() => { load(); }, [load, focusKey]);

  // Resolves to true when the change was saved.
  const act = async (work) => {
    let saved = true;
    try { await work(); } catch (err) { onError(reason(err)); saved = false; }
    await load();
    return saved;
  };
  const onDelete = (t) => window.confirm(`Delete the task "${t.title}"?`) && act(() => workApi.deleteTask(t.id));

  if (!tasks) return <p className="text-on-surface-variant">Loading…</p>;
  const shown = person ? tasks.filter((t) => t.assignee?.id === person) : tasks;

  return (
    <div className="space-y-5">
      {scope === 'mine' && me.is_admin && <Today key={focusKey} me={me} userId={userId} tasks={tasks} />}
      {(scope === 'mine' || me.assign_teams.length > 0) && <TaskForm me={me} forTeam={scope === 'team'} onAdded={load} onError={onError} />}
      {scope === 'team' && (
        <div className={`${card} overflow-x-auto`}>
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs uppercase text-on-surface-variant">
                <th className="py-2">Person</th><th>Teams</th><th>To do</th><th>In progress</th><th>Done</th><th>Overdue</th>
              </tr>
            </thead>
            <tbody>
              {overview.map((row) => (
                <tr key={row.person.id} className={`border-t border-outline-variant/20 ${person === row.person.id ? 'bg-primary-container/10' : ''}`}>
                  <td className="py-2">
                    <button type="button" onClick={() => setPerson(person === row.person.id ? null : row.person.id)} className="font-semibold text-primary underline">
                      {row.person.username}
                    </button>
                  </td>
                  <td>{row.teams.join(', ') || '—'}</td>
                  <td>{row.todo}</td><td>{row.in_progress}</td><td>{row.done}</td>
                  <td className={row.overdue ? 'text-error font-bold' : ''}>{row.overdue}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <TaskList tasks={shown} me={me} showPerson={scope === 'team'} focus={focus} focusKey={focusKey} act={act} onDelete={onDelete} />
    </div>
  );
};

export default TasksPanel;
