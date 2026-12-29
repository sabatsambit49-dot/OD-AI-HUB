import React, { useEffect, useRef, useState } from 'react';
import { workApi } from '../../api/workApi';
import Comments from './Comments';
import { STATUS_LABELS, TONES, card, formatDate, input, primaryButton, quietButton } from './shared';

const EditTask = ({ task, members, act, close }) => {
  const [form, setForm] = useState({
    title: task.title, description: task.description || '', priority: task.priority,
    due_date: task.due_date || '', assignee_id: task.assignee?.id || '',
  });
  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));
  const submit = async (e) => {
    e.preventDefault();
    const body = { title: form.title, description: form.description || null, priority: form.priority, due_date: form.due_date || null };
    if (members.length && form.assignee_id) body.assignee_id = Number(form.assignee_id);
    if (await act(() => workApi.updateTask(task.id, body))) close();
  };
  return (
    <form onSubmit={submit} className="grid gap-2 md:grid-cols-3">
      <input required maxLength={200} aria-label="Edit title" value={form.title} onChange={set('title')} className={`${input} md:col-span-3`} />
      <textarea rows={2} aria-label="Edit details" placeholder="Details" value={form.description} onChange={set('description')} className={`${input} md:col-span-3`} />
      <select aria-label="Edit priority" value={form.priority} onChange={set('priority')} className={input}>
        {['low', 'medium', 'high'].map((p) => <option key={p} value={p}>{p[0].toUpperCase() + p.slice(1)} priority</option>)}
      </select>
      <input type="date" aria-label="Edit due date" value={form.due_date} onChange={set('due_date')} className={input} />
      {members.length > 0 && (
        <select aria-label="Edit assignee" value={form.assignee_id} onChange={set('assignee_id')} className={input}>
          {members.map((p) => <option key={p.id} value={p.id}>{p.username}</option>)}
        </select>
      )}
      <div className="flex gap-2 md:col-span-3 justify-end">
        <button type="button" onClick={close} className={quietButton}>Cancel</button>
        <button type="submit" className={primaryButton}>Save changes</button>
      </div>
    </form>
  );
};

// focusKey changes each time an alert for this task is opened.
const TaskItem = ({ task: t, me, showPerson, focusKey, act, onDelete }) => {
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState(false);
  const row = useRef(null);
  const today = new Date().toLocaleDateString('en-CA');
  const overdue = t.status !== 'done' && t.due_date && t.due_date < today;
  const members = me.assign_teams.find((x) => x.id === t.team?.id)?.members || [];
  const change = (body) => act(() => workApi.updateTask(t.id, body));

  useEffect(() => {
    if (focusKey) {
      setOpen(true);
      row.current?.scrollIntoView({ block: 'center' });
    }
  }, [focusKey]);

  return (
    <li ref={row} className={`${card} !p-4 space-y-3 ${focusKey ? 'ring-2 ring-primary' : ''}`}>
      <div className={`flex flex-wrap items-center gap-3 ${t.status === 'done' ? 'opacity-60' : ''}`}>
        <input type="checkbox" aria-label={`Mark "${t.title}" done`} checked={t.status === 'done'} disabled={!t.can_progress}
          onChange={(e) => change({ status: e.target.checked ? 'done' : 'todo' })} className="w-5 h-5" />
        <div className="flex-grow min-w-[12rem]">
          <p className={`font-semibold text-on-surface ${t.status === 'done' ? 'line-through' : ''}`}>{t.title}</p>
          {t.description && <p className="text-sm text-on-surface-variant whitespace-pre-line">{t.description}</p>}
          <p className="text-xs text-on-surface-variant mt-1">
            {[
              showPerson && (t.assignee ? `For ${t.assignee.username}` : 'Unassigned'),
              t.team ? t.team.name : 'Personal',
              t.created_by && `from ${t.created_by.username}`,
              t.completed_at && `done ${formatDate(t.completed_at)}`,
            ].filter(Boolean).join(' · ')}
          </p>
        </div>
        {t.due_date && (
          <span className={`text-xs font-semibold ${overdue ? 'text-error' : 'text-on-surface-variant'}`}>
            {overdue ? 'Overdue ' : 'Due '}{formatDate(t.due_date)}
          </span>
        )}
        <span className={`text-xs rounded px-2 py-0.5 font-semibold capitalize ${TONES[t.priority]}`}>{t.priority}</span>
        <select aria-label={`Progress of "${t.title}"`} value={t.status} disabled={!t.can_progress} onChange={(e) => change({ status: e.target.value })} className={`${input} !w-auto`}>
          {['todo', 'in_progress', 'done'].map((s) => <option key={s} value={s}>{STATUS_LABELS[s]}</option>)}
        </select>
        <button type="button" aria-expanded={open} onClick={() => setOpen(!open)} className={quietButton}>
          Replies{t.comments.length ? ` (${t.comments.length})` : ''}
        </button>
        {t.can_edit && <button type="button" onClick={() => setEditing(!editing)} className={quietButton}>Edit</button>}
        {t.can_delete && <button type="button" onClick={() => onDelete(t)} className={quietButton}>Delete</button>}
      </div>
      {editing && <EditTask task={t} members={members} act={act} close={() => setEditing(false)} />}
      {open && <Comments comments={t.comments} onSend={(body) => act(() => workApi.taskComment(t.id, body))} />}
    </li>
  );
};

export default TaskItem;
