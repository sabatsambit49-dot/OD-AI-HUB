import React, { useState } from 'react';
import { dp } from '../../api/dailyPlanApi';
import { Field, FormModal, inputCls } from '../management/catalog/shared';
import { toLocalInput } from './common';

/** Manual task creation and editing (no AI needed). */
const TaskForm = ({ task, teamId, date, roster, zone, noteId, onClose, onSaved }) => {
  const [f, setF] = useState(() => (task ? {
    person_id: task.person_id, title: task.title, description: task.description || '', done_when: task.done_when,
    task_type: task.task_type || '', estimate_h: task.estimate_h, priority: task.priority,
    due_at: toLocalInput(task.due_at, zone),
  } : { person_id: '', title: '', description: '', done_when: '', task_type: '', estimate_h: 1, priority: 'medium', due_at: `${date}T18:00` }));
  const set = (k) => (e) => setF((old) => ({ ...old, [k]: e.target.value }));

  const submit = async () => {
    const body = {
      ...f, person_id: Number(f.person_id), estimate_h: Number(f.estimate_h),
      task_type: f.task_type || null, description: f.description || null, due_at: f.due_at || null,
    };
    const saved = task
      ? await dp.patch(`/tasks/${task.id}`, body)
      : await dp.post('/tasks', { ...body, team_id: teamId, date, source_note_id: noteId || null });
    onSaved(saved.warning || (task ? 'Task updated' : 'Draft task added'));
  };

  return (
    <FormModal title={task ? 'Edit task' : 'Add task'} onClose={onClose} onSubmit={submit}>
      <Field label="Assigned to">
        <select required className={inputCls} value={f.person_id} onChange={set('person_id')}>
          <option value="">Choose a person</option>
          {roster.filter((p) => p.eligible).map((p) => (
            <option key={p.id} value={p.id}>{p.name} · {p.role_name || 'no role'} · {p.hours_planned}/{p.capacity} h</option>
          ))}
        </select>
      </Field>
      <Field label="Task"><input required maxLength={300} className={inputCls} value={f.title} onChange={set('title')} /></Field>
      <Field label="Description"><textarea rows={2} className={inputCls} value={f.description} onChange={set('description')} /></Field>
      <Field label="Done when"><textarea required rows={2} className={inputCls} value={f.done_when} onChange={set('done_when')} /></Field>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Estimated hours"><input required type="number" min="0.25" max="24" step="0.25" className={inputCls} value={f.estimate_h} onChange={set('estimate_h')} /></Field>
        <Field label="Priority">
          <select className={inputCls} value={f.priority} onChange={set('priority')}>
            <option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option>
          </select>
        </Field>
        <Field label={`Deadline (${zone})`}><input type="datetime-local" className={inputCls} value={f.due_at} onChange={set('due_at')} /></Field>
        <Field label="Task type (optional)"><input className={inputCls} value={f.task_type} onChange={set('task_type')} /></Field>
      </div>
    </FormModal>
  );
};

export default TaskForm;
