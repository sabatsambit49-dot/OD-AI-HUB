import React, { useState } from 'react';
import { dp } from '../../api/dailyPlanApi';
import { apiErrorMessage } from '../../api/bulkApi';
import { Field, FormModal, inputCls, primaryBtn, linkBtn, dangerBtn, Icon } from '../management/catalog/shared';
import { addDays, Badge, card, Empty, inZone, priorityTone, softBtn, useLive } from './common';
import TaskForm from './TaskForm';
import TaskHistory from './TaskHistory';

const NoteBox = ({ teamId, date, roster, aiReady, disabled, onDone, notify }) => {
  const [text, setText] = useState('');
  const [people, setPeople] = useState([]);
  const [busy, setBusy] = useState(false);
  const toggle = (id) => setPeople((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]));
  const save = async () => {
    try {
      await dp.post('/notes', { team_id: teamId, date, text, person_ids: people });
      notify('Note saved');
      setText('');
      onDone();
    } catch (err) { notify(apiErrorMessage(err, 'Could not save the note'), 'error'); }
  };
  const draft = async () => {
    setBusy(true);
    try {
      const r = await dp.post('/draft', { team_id: teamId, date, text, person_ids: people }, { timeout: 120000 });
      notify(`${r.drafted} draft task(s) ready for your review`);
      setText('');
      onDone();
    } catch (err) {
      notify(apiErrorMessage(err, 'Drafting failed'), 'error');
    } finally { setBusy(false); }
  };
  return (
    <div className={`${card} space-y-3`}>
      <Field label="Your note to the team">
        <textarea rows={3} maxLength={4000} className={inputCls} value={text} onChange={(e) => setText(e.target.value)}
          placeholder="What needs doing today, by when, and anything the team should know." />
      </Field>
      <div className="flex flex-wrap gap-2 items-center text-xs">
        <span className="font-label font-semibold">For:</span>
        {roster.filter((p) => p.eligible && p.access_level !== 'manager').map((p) => (
          <button type="button" key={p.id} onClick={() => toggle(p.id)} aria-pressed={people.includes(p.id)}
            className={`px-2.5 py-1 rounded-full border ${people.includes(p.id) ? 'bg-primary text-on-primary border-primary' : 'border-outline-variant/60'}`}>{p.name}</button>
        ))}
        <span className="text-on-surface-variant">{people.length ? '' : '(whole team)'}</span>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <button type="button" className={softBtn} disabled={busy || text.trim().length < 3} onClick={save}>Save note</button>
        <button type="button" className={primaryBtn} disabled={!aiReady || disabled || busy || text.trim().length < 3} onClick={draft}>
          <Icon name="auto_awesome" />{busy ? 'Drafting…' : 'Draft tasks with AI'}
        </button>
        <span className="text-xs text-on-surface-variant">
          {aiReady ? 'Drafts only. Nothing reaches the team until you publish.'
            : 'AI drafting needs GROQ_API_KEY in backend/.env. Manual tasks work without it.'}
        </span>
      </div>
    </div>
  );
};

const NoteCard = ({ note, zone, canPlan, aiReady, onTask, onDone, notify }) => {
  const [answers, setAnswers] = useState('');
  const [busy, setBusy] = useState(false);
  const run = note.run;
  const redraft = async () => {
    setBusy(true);
    try {
      const r = await dp.post(`/notes/${note.id}/redraft`, { answers }, { timeout: 120000 });
      notify(`${r.drafted} draft task(s) ready for your review`);
      setAnswers('');
      onDone();
    } catch (err) { notify(apiErrorMessage(err, 'Drafting failed'), 'error'); } finally { setBusy(false); }
  };
  return (
    <div className={`${card} text-sm space-y-2`}>
      <p className="whitespace-pre-wrap">{note.text}</p>
      <p className="text-xs text-on-surface-variant">{note.author} · {inZone(note.created_at, zone)}
        {run?.objective && <> · Objective: {run.objective}</>}{run?.deadline && <> · Deadline: {run.deadline}</>}</p>
      {run?.status === 'failed' && <p className="text-error text-xs">{run.error}</p>}
      {canPlan && (
        <div className="flex flex-wrap gap-1">
          <button type="button" className={linkBtn} onClick={() => onTask(note.id)}>Add task from this note</button>
          {aiReady && (!run || run.status === 'failed') && (
            <button type="button" className={linkBtn} disabled={busy} onClick={redraft}>{busy ? 'Drafting…' : 'Draft with AI'}</button>
          )}
        </div>
      )}
      {(run?.excluded || []).map((x) => <p key={x} className="text-xs text-amber-700">{x}</p>)}
      {(run?.rejected || []).length > 0 && (
        <details className="text-xs"><summary>{run.rejected.length} suggestion(s) refused by the rules</summary>
          <ul className="list-disc pl-5">{run.rejected.map((r, i) => <li key={i}>{r.title || 'Untitled'}: {r.reason}</li>)}</ul>
        </details>
      )}
      {aiReady && canPlan && run?.status === 'completed' && !(run.questions || []).length && (
        <div className="flex flex-wrap items-center gap-2">
          <input className={`${inputCls} flex-1 min-w-[12rem]`} placeholder="Changes for the AI (optional)"
            aria-label="Changes for the AI" maxLength={4000} value={answers} onChange={(e) => setAnswers(e.target.value)} />
          <button type="button" className={softBtn} disabled={busy} onClick={redraft}>{busy ? 'Drafting…' : 'Redraft'}</button>
        </div>
      )}
      {(run?.questions || []).length > 0 && (
        <div className="bg-amber-50 border border-amber-200 rounded-xl p-3 space-y-2">
          <p className="font-label font-bold text-amber-800 text-xs">Questions before you publish</p>
          <ul className="list-disc pl-5 text-amber-900">{run.questions.map((q) => <li key={q}>{q}</li>)}</ul>
          {canPlan && (
            <>
              <textarea rows={2} className={inputCls} placeholder="Your answers" value={answers} onChange={(e) => setAnswers(e.target.value)} />
              <button type="button" className={softBtn} disabled={busy || !answers.trim()} onClick={redraft}>{busy ? 'Drafting…' : 'Redraft with answers'}</button>
            </>
          )}
        </div>
      )}
    </div>
  );
};

const TaskRow = ({ task, roster, zone, canPlan, locked, onEdit, act }) => {
  const [open, setOpen] = useState(false);
  return (
    <li className="py-3 space-y-1.5">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-semibold text-sm">{task.title}</span>
        <Badge label={task.status_label} />
        <Badge label={task.priority} tone={priorityTone[task.priority]} />
        {task.agent_run_id && <Badge label={task.edited ? 'AI draft, edited' : 'AI draft'} tone="bg-violet-100 text-violet-800" />}
        {task.carry_count > 0 && <Badge label={`carried ${task.carry_count}×`} tone={task.carry_count >= 3 ? 'bg-error text-white' : 'bg-orange-100 text-orange-800'} />}
        {task.overdue && <Badge label="overdue" tone="bg-error/10 text-error" />}
      </div>
      {task.description && <p className="text-xs text-on-surface-variant">{task.description}</p>}
      <p className="text-xs"><b>Done when:</b> {task.done_when}</p>
      <p className="text-xs text-on-surface-variant">{task.estimate_h} h · due {inZone(task.due_at, zone)}
        {task.source_quote && <> · from note: “{task.source_quote}”</>}</p>
      {task.blocker && <p className="text-xs text-error">Blocked: {task.blocker}</p>}
      <div className="flex flex-wrap items-center gap-1">
        {canPlan && !locked && (
          <>
            {task.state === 'draft' && <button type="button" className={linkBtn} onClick={() => act.publish([task.id])}>Approve</button>}
            <button type="button" className={linkBtn} onClick={() => onEdit(task)}>Edit</button>
            <select aria-label={`Move ${task.title}`} className="text-xs border border-outline-variant/50 rounded-lg px-1 py-0.5 bg-surface-container-lowest"
              value="" onChange={(e) => e.target.value && act.move(task, Number(e.target.value))}>
              <option value="">Move to…</option>
              {roster.filter((p) => p.eligible && p.id !== task.person_id).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
            </select>
            <button type="button" className={dangerBtn} onClick={() => act.remove(task)}>Delete</button>
          </>
        )}
        {task.state === 'published' && <button type="button" className={linkBtn} onClick={() => setOpen((v) => !v)}>{open ? 'Hide history' : 'History'}</button>}
      </div>
      {open && <TaskHistory taskId={task.id} zone={zone} version={task.last_update} />}
    </li>
  );
};

const CarryOver = ({ plan, date, notify, onDone }) => {
  const open = plan.summary.unfinished_tasks.filter((t) => !t.carried);
  const [picked, setPicked] = useState(null);
  const [to, setTo] = useState(addDays(date, 1));
  const chosen = picked ?? open.map((t) => t.task_id);
  const carry = async () => {
    try {
      const r = await dp.post(`/plans/${plan.id}/carry-over`, { task_ids: chosen, to_date: to });
      notify(`${r.created} task(s) added as drafts on ${r.to_date}`);
      onDone();
    } catch (err) { notify(apiErrorMessage(err, 'Could not carry over'), 'error'); }
  };
  if (!open.length) return <p className="text-xs text-on-surface-variant">Nothing left to carry forward.</p>;
  return (
    <div className="space-y-2">
      <p className="text-xs font-label font-bold">Carry unfinished work forward (arrives as drafts to approve)</p>
      {open.map((t) => (
        <label key={t.task_id} className="flex gap-2 text-sm">
          <input type="checkbox" checked={chosen.includes(t.task_id)}
            onChange={() => setPicked(chosen.includes(t.task_id) ? chosen.filter((x) => x !== t.task_id) : [...chosen, t.task_id])} />
          <span>{t.person}: {t.title} <span className="text-xs text-on-surface-variant">({t.status})</span></span>
        </label>
      ))}
      <div className="flex flex-wrap gap-2 items-center">
        <input type="date" aria-label="Carry to date" className={`${inputCls} !w-auto`} min={addDays(date, 1)} value={to} onChange={(e) => setTo(e.target.value)} />
        <button type="button" className={primaryBtn} disabled={!chosen.length} onClick={carry}>Carry over</button>
      </div>
    </div>
  );
};

const PlanTab = ({ team, date, zone, aiReady, notify }) => {
  const [data, reload] = useLive(() => dp.get('/plan', { team_id: team.id, date }), [team.id, date], (m) => notify(m, 'error'));
  const [form, setForm] = useState(null);      // null | 'new' | task
  const [noteId, setNoteId] = useState(null);
  const [confirm, setConfirm] = useState(null); // over-capacity publish
  const [announce, setAnnounce] = useState(false);
  const [message, setMessage] = useState('');
  if (!data) return <Empty>Loading the plan…</Empty>;

  const { plan, tasks, roster } = data;
  const canPlan = team.can_plan;
  const locked = plan?.status === 'closed';
  const drafts = tasks.filter((t) => t.state === 'draft');

  const guard = async (fn, done) => {
    try { await fn(); if (done) notify(done); reload(); } catch (err) { notify(apiErrorMessage(err, 'That did not work'), 'error'); }
  };
  const publish = async (ids, acknowledge = false) => {
    try {
      const r = await dp.post(`/plans/${plan.id}/publish`, { task_ids: ids || null, acknowledge_overload: acknowledge });
      notify(`${r.published} task(s) published to the team`);
      reload();
    } catch (err) {
      const text = apiErrorMessage(err, 'Could not publish');
      if (err.response?.status === 409 && text.startsWith('Over capacity')) setConfirm({ ids, text });
      else notify(text, 'error');
    }
  };
  const act = {
    publish,
    move: (task, person) => guard(() => dp.patch(`/tasks/${task.id}`, { person_id: person }), 'Task moved'),
    remove: (task) => window.confirm(`Delete "${task.title}"?`) && guard(() => dp.del(`/tasks/${task.id}`), 'Task deleted'),
  };
  const groups = roster.map((p) => ({ person: p, tasks: tasks.filter((t) => t.person_id === p.id) }));

  return (
    <div className="space-y-4">
      {canPlan && !locked && <NoteBox teamId={team.id} date={date} roster={roster} aiReady={aiReady} onDone={reload} notify={notify} />}
      {data.notes.map((n) => <NoteCard key={n.id} note={n} zone={zone} canPlan={canPlan && !locked} aiReady={aiReady} onTask={(id) => { setNoteId(id); setForm('new'); }} onDone={reload} notify={notify} />)}

      <div className="flex flex-wrap items-center gap-2">
        <Badge label={plan ? `Plan: ${plan.status}` : 'No plan yet'} tone="bg-surface-container-high text-on-surface" />
        {plan?.approved_by && <span className="text-xs text-on-surface-variant">approved by {plan.approved_by}, {inZone(plan.approved_at, zone)}</span>}
        <span className="flex-1" />
        {canPlan && !locked && <button type="button" className={softBtn} onClick={() => { setNoteId(null); setForm('new'); }}>Add task</button>}
        {canPlan && <button type="button" className={softBtn} onClick={() => setAnnounce(true)}>Send update</button>}
        {canPlan && plan?.status === 'approved' && (
          <button type="button" className={softBtn} onClick={() => window.confirm('Close this day? Statuses can no longer be changed.') && guard(() => dp.post(`/plans/${plan.id}/close`), 'Day closed')}>Close day</button>
        )}
        {canPlan && !locked && drafts.length > 0 && (
          <button type="button" className={primaryBtn} onClick={() => publish(null)}><Icon name="send" />Approve and publish {drafts.length}</button>
        )}
      </div>
      {data.warnings.map((w) => <div key={w} className="p-3 rounded-xl bg-amber-50 text-amber-800 text-sm">{w}</div>)}

      {roster.length === 0 ? <Empty>This team has no members yet. Add them under Team &amp; Roles.</Empty> : (
        <div className="grid lg:grid-cols-2 gap-4">
          {groups.map(({ person, tasks: mine }) => (
            <section key={person.id} className={card}>
              <header className="flex justify-between gap-2 items-baseline">
                <h3 className="font-headline font-bold">{person.name} <span className="text-xs font-body font-normal text-on-surface-variant">{person.role_name || 'no role'}{!person.eligible && ' · inactive'}</span></h3>
                <span className={`text-xs font-label font-bold ${person.overloaded ? 'text-error' : 'text-on-surface-variant'}`}>{person.hours_planned} / {person.capacity} h</span>
              </header>
              {mine.length === 0 ? <p className="text-xs text-on-surface-variant mt-2">No tasks for this day.</p> : (
                <ul className="divide-y divide-outline-variant/30">
                  {mine.map((t) => <TaskRow key={t.id} task={t} roster={roster} zone={zone} canPlan={canPlan} locked={locked} onEdit={setForm} act={act} />)}
                </ul>
              )}
            </section>
          ))}
        </div>
      )}

      {plan?.summary && (
        <section className={`${card} space-y-3`}>
          <h3 className="font-headline font-bold">{locked ? 'Daily roll-up' : 'So far today'}</h3>
          <p className="text-sm">{plan.summary.completed} of {plan.summary.assigned} completed · {plan.summary.unfinished_tasks.length} unfinished · {plan.summary.blocked_tasks.length} blocked
            {plan.summary.unpublished_drafts > 0 && <> · {plan.summary.unpublished_drafts} draft(s) never published</>}</p>
          {plan.summary.blocked_tasks.map((t) => <p key={t.task_id} className="text-xs text-error">{t.person}: {t.title} — {t.blocker}</p>)}
          {locked && canPlan && <CarryOver plan={plan} date={date} notify={notify} onDone={reload} />}
        </section>
      )}
      {data.history.length > 0 && (
        <p className="text-xs text-on-surface-variant">Approval history: {data.history.map((h) => `${h.action.toLowerCase()} by ${h.by} at ${inZone(h.at, zone)}`).join(' · ')}</p>
      )}

      {form && <TaskForm task={form === 'new' ? null : form} teamId={team.id} date={date} roster={roster} zone={zone} noteId={noteId}
        onClose={() => setForm(null)} onSaved={(m) => { notify(m); reload(); }} />}
      {confirm && (
        <FormModal title="Over capacity" submitLabel="Publish anyway" onClose={() => setConfirm(null)} onSubmit={() => publish(confirm.ids, true)}>
          <p className="text-sm">{confirm.text}</p>
        </FormModal>
      )}
      {announce && (
        <FormModal title={`Update to ${team.name}`} submitLabel="Send" onClose={() => setAnnounce(false)}
          onSubmit={async () => { const r = await dp.post(`/teams/${team.id}/announce`, { message }); notify(`Sent to ${r.sent_to} member(s)`); setMessage(''); }}>
          <Field label="Message"><textarea required rows={3} className={inputCls} value={message} onChange={(e) => setMessage(e.target.value)} /></Field>
        </FormModal>
      )}
    </div>
  );
};

export default PlanTab;
