import React, { useState } from 'react';
import { useParams } from 'react-router-dom';
import { osApi } from '../../api/osApi';
import Modal from '../../components/common/Modal';
import { card, input, primaryButton, quietButton, reason, TONES } from '../../components/work/shared';
import { Chip, Empty, Page, label, today, useLoad } from '../../components/os/common';
import ProjectForm from '../../components/os/ProjectForm';

const COLUMNS = ['backlog', 'todo', 'in_progress', 'review', 'testing', 'completed'];

const Field = ({ text, children }) => <label className="block"><span className="block text-xs font-bold text-on-surface-variant mb-1">{text}</span>{children}</label>;

const CardForm = ({ project, task, onClose, onSaved }) => {
  const [f, setF] = useState(() => ({
    title: task?.title || '', description: task?.description || '', priority: task?.priority || 'medium', due_date: task?.due_date || '',
    assignee_id: task?.assignee_id || '', reviewer_id: task?.reviewer_id || '', estimate_hours: task?.estimate_hours ?? '',
    sprint_id: task?.sprint_id || '', milestone_id: task?.milestone_id || '',
  }));
  const [error, setError] = useState('');
  const set = (key) => (e) => setF((prev) => ({ ...prev, [key]: e.target.value }));
  const number = (v) => (v === '' ? null : Number(v));
  const submit = async (e) => {
    e.preventDefault();
    try {
      await osApi.saveCard(project.id, task?.id, {
        ...f, due_date: f.due_date || null, assignee_id: number(f.assignee_id), reviewer_id: number(f.reviewer_id),
        estimate_hours: number(f.estimate_hours), sprint_id: number(f.sprint_id), milestone_id: number(f.milestone_id),
      });
      onSaved();
    } catch (err) { setError(reason(err)); }
  };
  const select = (key, options, empty) => (
    <select className={input} value={f[key]} onChange={set(key)}>
      {empty && <option value="">{empty}</option>}
      {options.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
    </select>
  );
  const members = project.members.map((m) => [m.id, m.username]);
  return (
    <Modal isOpen onClose={onClose} title={task ? task.code : 'New task'}>
      <form onSubmit={submit} className="space-y-3">
        {error && <div role="alert" className="p-3 rounded-xl bg-error/10 text-error text-sm">{error}</div>}
        <Field text="Title"><input required className={input} value={f.title} onChange={set('title')} /></Field>
        <Field text="Description"><textarea rows={3} className={input} value={f.description} onChange={set('description')} /></Field>
        <div className="grid grid-cols-2 gap-3">
          <Field text="Assignee">{select('assignee_id', members, 'Nobody')}</Field>
          <Field text="Reviewer">{select('reviewer_id', members, 'Nobody')}</Field>
          <Field text="Priority">{select('priority', ['low', 'medium', 'high'].map((s) => [s, label(s)]))}</Field>
          <Field text="Due date"><input type="date" className={input} value={f.due_date} onChange={set('due_date')} /></Field>
          <Field text="Estimated hours"><input type="number" min="0" className={input} value={f.estimate_hours} onChange={set('estimate_hours')} /></Field>
          <Field text="Sprint">{select('sprint_id', project.sprints.map((s) => [s.id, s.name]), 'None')}</Field>
          <Field text="Milestone">{select('milestone_id', project.milestones.map((s) => [s.id, s.title]), 'None')}</Field>
        </div>
        <div className="flex justify-between">
          {task ? <button type="button" className={`${quietButton} text-error`} onClick={async () => {
            if (!window.confirm(`Delete ${task.code}?`)) return;
            try { await osApi.deleteCard(project.id, task.id); onSaved(); } catch (err) { setError(reason(err)); }
          }}>Delete</button> : <span />}
          <button type="submit" className={primaryButton}>Save</button>
        </div>
      </form>
    </Modal>
  );
};

const ProjectBoardPage = () => {
  const { id } = useParams();
  const { data: project, error, setError, reload } = useLoad(() => osApi.project(id), [id]);
  const [view, setView] = useState('board');
  const [sprint, setSprint] = useState('');
  const [editing, setEditing] = useState(null);   // a card or 'new'
  const [editProject, setEditProject] = useState(false);
  const [milestone, setMilestone] = useState({ title: '', due_date: '' });
  const [newSprint, setNewSprint] = useState({ name: '', start_date: '', end_date: '' });

  if (!project || String(project.id) !== id) return <Page title="Project" error={error} />;

  const act = async (fn, after) => { try { await fn(); after?.(); reload(); } catch (err) { setError(reason(err)); } };
  const move = (cardId, column) => act(() => osApi.moveCard(project.id, cardId, column));
  const cards = project.cards.filter((c) => !sprint || c.sprint_id === Number(sprint));

  const tile = (c) => (
    <div key={c.id} draggable={c.can_move} onDragStart={(e) => e.dataTransfer.setData('text/plain', c.id)}
      className="bg-surface-container-lowest border border-outline-variant/30 rounded-xl p-3 space-y-1 shadow-sm">
      <div className="flex justify-between text-xs">
        <span className="font-bold text-on-surface-variant">{c.code}</span>
        <Chip tone={TONES[c.priority]}>{label(c.priority)}</Chip>
      </div>
      <button type="button" className="text-left text-sm font-semibold w-full" disabled={!project.can_lead} onClick={() => setEditing(c)}>{c.title}</button>
      <p className={`text-xs ${c.due_date && c.due_date < today() && c.column !== 'completed' ? 'text-error font-bold' : 'text-on-surface-variant'}`}>
        {c.assignee || 'Unassigned'}{c.due_date ? ` · ${c.due_date}` : ''}{c.estimate_hours != null ? ` · ${c.estimate_hours}h` : ''}
      </p>
      {c.can_move && (
        <select aria-label={`Move ${c.code}`} className="w-full text-xs rounded-lg border border-outline-variant/40 bg-surface-container-low px-1 py-1" value={c.column} onChange={(e) => move(c.id, e.target.value)}>
          {COLUMNS.map((col) => <option key={col} value={col}>{label(col)}</option>)}
        </select>
      )}
    </div>
  );

  return (
    <Page title={`${project.name} (${project.key})`} error={error} actions={(
      <>
        {[['board', 'Board'], ['list', 'List'], ['plan', 'Overview']].map(([k, t]) => (
          <button key={k} type="button" className={view === k ? primaryButton : quietButton} onClick={() => setView(k)}>{t}</button>
        ))}
        {project.sprints.length > 0 && (
          <select aria-label="Sprint" className={`${input} !w-auto`} value={sprint} onChange={(e) => setSprint(e.target.value)}>
            <option value="">All sprints</option>
            {project.sprints.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        )}
        {project.can_lead && <button type="button" className={primaryButton} onClick={() => setEditing('new')}>+ Task</button>}
      </>
    )}>
      {view === 'board' && (
        <div className="flex gap-3 overflow-x-auto pb-3">
          {COLUMNS.map((col) => (
            <section key={col} className="w-60 shrink-0 bg-surface-container-low rounded-2xl p-2 space-y-2 min-h-[12rem]"
              onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); const c = Number(e.dataTransfer.getData('text/plain')); if (c) move(c, col); }}>
              <h2 className="text-xs font-bold uppercase text-on-surface-variant px-1">{label(col)} · {cards.filter((c) => c.column === col).length}</h2>
              {cards.filter((c) => c.column === col).map(tile)}
            </section>
          ))}
        </div>
      )}
      {view === 'list' && (
        <div className={`${card} overflow-x-auto`}>
          <table className="w-full text-sm text-left">
            <thead><tr className="text-on-surface-variant">{['ID', 'Task', 'Assignee', 'Priority', 'Due', 'Status'].map((h) => <th key={h} className="py-1 pr-3">{h}</th>)}</tr></thead>
            <tbody>
              {cards.map((c) => (
                <tr key={c.id} className="border-t border-outline-variant/20">
                  <td className="py-1.5 pr-3 whitespace-nowrap">{c.code}</td>
                  <td className="pr-3"><button type="button" disabled={!project.can_lead} onClick={() => setEditing(c)} className="text-left font-semibold">{c.title}</button></td>
                  <td className="pr-3">{c.assignee || '—'}</td><td className="pr-3">{label(c.priority)}</td>
                  <td className="pr-3 whitespace-nowrap">{c.due_date || '—'}</td><td>{label(c.column)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {cards.length === 0 && <Empty>No tasks yet.</Empty>}
        </div>
      )}
      {view === 'plan' && (
        <div className="grid gap-3 lg:grid-cols-3">
          <section className={card}>
            <h2 className="font-headline font-bold mb-2">Overview</h2>
            <p className="text-sm whitespace-pre-line">{project.description || 'No description.'}</p>
            <p className="text-sm mt-2 text-on-surface-variant">{label(project.status)} · Lead: {project.lead || 'none'}</p>
            <p className="text-sm text-on-surface-variant">Team: {project.members.map((m) => m.username).join(', ') || 'none'}</p>
            {project.budget != null && <p className="text-sm text-on-surface-variant">Budget: ₹{project.budget.toLocaleString('en-IN')}</p>}
            {project.repo_url && <a href={project.repo_url} target="_blank" rel="noreferrer noopener" className="text-sm text-primary underline">Repository</a>}
            {project.can_lead && <button type="button" className={`${quietButton} block mt-3`} onClick={() => setEditProject(true)}>Edit project</button>}
          </section>
          <section className={card}>
            <h2 className="font-headline font-bold mb-2">Milestones</h2>
            {project.milestones.map((m) => (
              <label key={m.id} className="flex items-center gap-2 text-sm py-1">
                <input type="checkbox" checked={m.done} disabled={!project.can_lead}
                  onChange={() => act(() => osApi.saveMilestone(project.id, m.id, { title: m.title, due_date: m.due_date, done: !m.done }))} />
                <span className={m.done ? 'line-through' : ''}>{m.title}</span><span className="ml-auto text-on-surface-variant">{m.due_date}</span>
              </label>
            ))}
            {project.can_lead && (
              <form className="space-y-2 mt-2" onSubmit={(e) => { e.preventDefault(); act(() => osApi.saveMilestone(project.id, null, { ...milestone, due_date: milestone.due_date || null }), () => setMilestone({ title: '', due_date: '' })); }}>
                <input required aria-label="Milestone" placeholder="New milestone" className={input} value={milestone.title} onChange={(e) => setMilestone({ ...milestone, title: e.target.value })} />
                <input type="date" aria-label="Milestone date" className={input} value={milestone.due_date} onChange={(e) => setMilestone({ ...milestone, due_date: e.target.value })} />
                <button type="submit" className={quietButton}>Add milestone</button>
              </form>
            )}
          </section>
          <section className={card}>
            <h2 className="font-headline font-bold mb-2">Sprints</h2>
            {project.sprints.map((s) => <p key={s.id} className="text-sm py-1">{s.name} <span className="text-on-surface-variant">{s.start_date} – {s.end_date}</span></p>)}
            {project.can_lead && (
              <form className="space-y-2 mt-2" onSubmit={(e) => { e.preventDefault(); act(() => osApi.addSprint(project.id, { name: newSprint.name, start_date: newSprint.start_date || null, end_date: newSprint.end_date || null }), () => setNewSprint({ name: '', start_date: '', end_date: '' })); }}>
                <input required aria-label="Sprint name" placeholder="New sprint" className={input} value={newSprint.name} onChange={(e) => setNewSprint({ ...newSprint, name: e.target.value })} />
                <div className="flex gap-2">
                  <input type="date" aria-label="Sprint start" className={input} value={newSprint.start_date} onChange={(e) => setNewSprint({ ...newSprint, start_date: e.target.value })} />
                  <input type="date" aria-label="Sprint end" className={input} value={newSprint.end_date} onChange={(e) => setNewSprint({ ...newSprint, end_date: e.target.value })} />
                </div>
                <button type="submit" className={quietButton}>Add sprint</button>
              </form>
            )}
          </section>
        </div>
      )}
      {editing && <CardForm project={project} task={editing === 'new' ? null : editing} onClose={() => setEditing(null)} onSaved={() => { setEditing(null); reload(); }} />}
      {editProject && <ProjectForm project={project} onClose={() => setEditProject(false)} onSaved={() => { setEditProject(false); reload(); }} />}
    </Page>
  );
};

export default ProjectBoardPage;
