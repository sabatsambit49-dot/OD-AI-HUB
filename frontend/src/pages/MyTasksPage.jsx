import React, { useCallback, useState } from 'react';
import { dp } from '../api/dailyPlanApi';
import { apiErrorMessage } from '../api/bulkApi';
import Toast from '../components/common/Toast';
import { inputCls, linkBtn } from '../components/management/catalog/shared';
import { Badge, card, Empty, inZone, priorityTone, useLive } from '../components/dailyPlan/common';
import TaskHistory from '../components/dailyPlan/TaskHistory';
import Notifications from '../components/dailyPlan/Notifications';

const ACTIONS = [['assigned', 'Assigned'], ['started', 'Started'], ['progress', 'In Progress'], ['blocked', 'Blocked'], ['completed', 'Completed']];

const VIEWS = [
  ['schedule', "Today's schedule", () => true],
  ['progress', 'In progress', (t) => t.status === 'started' || t.status === 'progress'],
  ['blocked', 'Blocked', (t) => t.status === 'blocked'],
  ['completed', 'Completed', (t) => t.status === 'completed'],
];
const byDeadline = (a, b) => a.due_at.localeCompare(b.due_at);

const TaskCard = ({ task, zone, onUpdate }) => {
  const [comment, setComment] = useState('');
  const [history, setHistory] = useState(false);
  const send = async (kind) => { if (await onUpdate(task, kind, comment)) setComment(''); };
  return (
    <li className={`${card} space-y-2 ${task.status === 'blocked' ? 'border-error' : ''}`}>
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="font-headline font-bold flex-1 min-w-[12rem]">{task.title}</h3>
        <Badge label={task.status_label} /><Badge label={task.priority} tone={priorityTone[task.priority]} />
      </div>
      {task.description && <p className="text-sm text-on-surface-variant">{task.description}</p>}
      <p className="text-sm"><b>Done when:</b> {task.done_when}</p>
      <p className="text-xs text-on-surface-variant">{task.estimate_h} h · due {inZone(task.due_at, zone)}{task.overdue && <b className="text-error"> · overdue</b>}</p>
      {task.blocker && <p className="text-sm text-error">Blocked: {task.blocker}</p>}
      <div className="grid grid-cols-3 sm:grid-cols-5 gap-1.5" role="group" aria-label="Status">
        {ACTIONS.map(([kind, label]) => (
          <button type="button" key={kind} onClick={() => send(kind)} disabled={task.status === kind && kind !== 'progress'}
            aria-pressed={task.status === kind}
            className={`min-h-[2.75rem] rounded-xl text-xs font-label font-bold border ${task.status === kind ? 'bg-primary text-on-primary border-primary' : 'border-outline-variant/60'}`}>{label}</button>
        ))}
      </div>
      <div className="flex gap-2">
        <input className={inputCls} value={comment} maxLength={2000} onChange={(e) => setComment(e.target.value)} placeholder="Comment, or what is blocking you" />
        <button type="button" className={linkBtn} disabled={!comment.trim()} onClick={() => send('comment')}>Post</button>
      </div>
      <button type="button" className={linkBtn} onClick={() => setHistory((v) => !v)}>{history ? 'Hide history' : 'History'}</button>
      {history && <TaskHistory taskId={task.id} zone={zone} version={task.last_update} />}
    </li>
  );
};

const MyTasksPage = () => {
  const [toast, setToast] = useState(null);
  const [view, setView] = useState('schedule');
  const notify = useCallback((message, type = 'success') => setToast({ message, type }), []);
  const [me] = useLive(() => dp.get('/me'), [], (m) => notify(m, 'error'), 0);
  const [data, reload] = useLive(() => (me?.person ? dp.get('/my/tasks') : Promise.resolve(null)), [me?.person?.id ?? null], (m) => notify(m, 'error'));

  const update = async (task, kind, comment) => {
    try {
      await dp.post(`/tasks/${task.id}/events`, { kind, comment: comment || null });
      notify(kind === 'comment' ? 'Comment posted' : 'Status updated');
      reload();
      return true;
    } catch (err) { notify(apiErrorMessage(err, 'Could not update'), 'error'); return false; }
  };

  if (!me) return <div className="max-w-3xl mx-auto p-4"><Empty>Loading…</Empty></div>;
  const zone = me.timezone;
  const match = VIEWS.find(([key]) => key === view)[2];
  const shown = (data?.today || []).filter(match).sort(byDeadline);
  const earlier = (data?.earlier || []).filter(match);
  return (
    <div className="max-w-3xl mx-auto px-4 py-6 space-y-4 [overflow-wrap:anywhere] [&_button]:[overflow-wrap:normal]">
      <h1 className="font-headline text-2xl font-bold">My tasks</h1>
      {!me.person ? <Empty>Your account has not been added to a team yet. Ask your manager to add you.</Empty> : (
        <>
          <Notifications zone={zone} />
          {!data ? <Empty>Loading your tasks…</Empty> : (
            <>
              <p className="text-sm text-on-surface-variant">{data.date} · {data.today.filter((t) => t.status === 'completed').length} of {data.today.length} done</p>
              <div className="flex flex-wrap gap-1.5" role="tablist">
                {VIEWS.map(([key, label, test]) => (
                  <button type="button" role="tab" aria-selected={view === key} key={key} onClick={() => setView(key)}
                    className={`min-h-[2.5rem] px-3 rounded-full text-xs font-label font-bold border ${view === key ? 'bg-primary text-on-primary border-primary' : 'border-outline-variant/60'}`}>
                    {label} ({[...data.today, ...data.earlier].filter(test).length})
                  </button>
                ))}
              </div>
              {shown.length === 0 ? <Empty>{data.today.length === 0 ? 'No tasks have been published for you today.' : 'Nothing in this view today.'}</Empty>
                : <ul className="space-y-3">{shown.map((t) => <TaskCard key={t.id} task={t} zone={zone} onUpdate={update} />)}</ul>}
              {earlier.length > 0 && (
                <>
                  <h2 className="font-headline text-lg font-bold">Unfinished from earlier days</h2>
                  <ul className="space-y-3">{earlier.map((t) => <TaskCard key={t.id} task={t} zone={zone} onUpdate={update} />)}</ul>
                </>
              )}
            </>
          )}
        </>
      )}
      {toast && <Toast {...toast} onClose={() => setToast(null)} />}
    </div>
  );
};

export default MyTasksPage;
