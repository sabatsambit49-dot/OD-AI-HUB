import React, { useState } from 'react';
import { aiApi, osApi } from '../../api/osApi';
import { moreApi } from '../../api/osExtraApi';
import { useAuth } from '../../context/AuthContext';
import { useOs } from '../../context/OsContext';
import { card, input, primaryButton, quietButton, reason } from '../work/shared';
import { Chip, label } from './common';

const parseTasks = (text) => text.split('\n')
  .filter((line) => !/^\s*(?:[-*•]|\d+[.)])\s*\**(task title|task details|description|target audience|duration|media type|platforms)\s*\**\s*(:|$)/i.test(line))
  .map((line) => line.match(/^\s*(?:[-*•]|\d+[.)])\s*(.+?)(?:\s*\|\s*(low|medium|high))?\s*$/i))
  .filter(Boolean)
  .map((m) => ({ title: m[1].replace(/\*\*/g, '').slice(0, 200), priority: (m[2] || 'medium').toLowerCase() }))
  .slice(0, 12);

const AiResult = ({ job, status, onChanged }) => {
  const [text, setText] = useState(job.revision || job.output || '');
  const [note, setNote] = useState('');
  const [message, setMessage] = useState('');
  const [tasks, setTasks] = useState(null);
  const [post, setPost] = useState(null);
  const [action, setAction] = useState(null);      // { kind, fields } waiting for confirmation
  const [batches, setBatches] = useState([]);
  const info = useOs();
  const { user } = useAuth();
  const people = info?.people || [];
  const has = (p) => info?.admin || info?.permissions.includes(p);
  const taskList = ['tasks', 'assign', 'onboarding'].includes(job.skill);
  const readTasks = () => parseTasks(text).map((t) => {
    const name = t.title.split('|')[1]?.trim().toLowerCase();
    const person = job.skill === 'assign' ? people.find((p) => p.username.toLowerCase() === name) : null;
    return { ...t, title: person && job.skill === 'assign' ? t.title.split('|')[0].trim() : t.title, assignee_id: person?.id || '' };
  });
  const firstLine = () => text.split('\n').find((l) => l.trim())?.replace(/^[#*\s]+|^Subject:\s*/gi, '').slice(0, 150) || skill;
  const actions = [
    job.agent === 'content' && job.skill === 'article' && user.role !== 'viewer' && ['blog', 'Add as blog draft…', () => ({ title: firstLine() })],
    job.skill === 'email' && ['email', 'Send as email…', () => ({ to: '', subject: firstLine() })],
    job.agent === 'academy' && ['assignment', 'Post to a class…', () => ({ title: job.input.slice(0, 80) || skill, batch: '', due: '' })],
    job.agent === 'founder' && ['decision', 'Record a decision…', () => ({ title: job.input.slice(0, 80) || skill, owner: '', follow_up: '' })],
  ].filter(Boolean);
  const start = async (kind, fields) => {
    setAction({ kind, fields });
    if (kind === 'assignment') setBatches(await osApi.records('batch').catch(() => []));
  };
  const field = (key, value) => setAction((a) => ({ ...a, fields: { ...a.fields, [key]: value } }));
  const confirm = (e) => {
    e.preventDefault();
    const body = Object.fromEntries(Object.entries({ ...action.fields, text }).filter(([, v]) => v !== ''));
    act(async () => { await moreApi.act(job.id, action.kind, body); setAction(null); }, 'Done.');
  };
  const skill = status.agents[job.agent]?.skills[job.skill]?.name || label(job.skill);
  const project = status.projects.find((p) => `project:${p.id}` === job.scope);
  const scopeName = project?.name || status.brands.find((b) => `brand:${b.id}` === job.scope)?.name;
  const done = job.status === 'done';

  const act = async (fn, ok) => {
    setMessage('');
    try { await fn(); setMessage(ok || ''); onChanged(); } catch (err) { setMessage(reason(err)); }
  };
  const copy = () => navigator.clipboard.writeText(text).then(() => setMessage('Copied.'), () => setMessage('Select the text and copy it yourself.'));

  return (
    <article className={`${card} space-y-2`}>
      <div className="flex flex-wrap items-center gap-2 justify-between">
        <h3 className="font-headline font-bold text-sm">{skill}{scopeName ? ` · ${scopeName}` : ''}{!job.mine ? ` · from ${job.by}` : ''}</h3>
        <div className="flex gap-1">
          {job.status !== 'done' && <Chip tone={job.status === 'failed' ? 'bg-red-200 text-red-900' : 'bg-amber-100 text-amber-800'}>
            {job.status === 'waiting' ? (job.ahead ? `Waiting · ${job.ahead} ahead` : 'Waiting') : job.status === 'running' ? 'Writing…' : label(job.status)}
          </Chip>}
          {job.review && <Chip tone={job.review === 'approved' ? 'bg-emerald-100 text-emerald-800' : undefined}>{job.review === 'submitted' ? 'In review' : label(job.review)}</Chip>}
        </div>
      </div>
      {job.input && <p className="text-sm bg-surface-container-low rounded-xl px-3 py-2 whitespace-pre-line">{job.input}</p>}
      {job.error && <p className="text-sm text-error">{job.error}</p>}
      {job.status === 'waiting' && job.mine && <button type="button" className={quietButton} onClick={() => act(() => aiApi.cancel(job.id))}>Cancel</button>}
      {done && (
        <>
          <textarea aria-label="Answer" rows={Math.min(14, Math.max(4, text.split('\n').length + 1))} className={input} value={text} onChange={(e) => setText(e.target.value)} />
          <p className="text-xs text-on-surface-variant">{job.sources.includes('Taught by your team') || job.agent === 'trained' ? 'From your team’s taught answers.' : 'Written by a small AI model. Check facts before using it.'}{job.sources.some((s) => !s.startsWith('Check: ')) ? ` It read: ${job.sources.filter((s) => !s.startsWith('Check: ')).join(', ')}.` : ''}</p>
          {job.sources.filter((s) => s.startsWith('Check: ')).map((s) => <p key={s} role="alert" className="text-sm rounded-xl px-3 py-2 bg-amber-100 text-amber-900">{s.slice(7)}</p>)}
          {job.review_note && <p className="text-sm">Reviewer note: {job.review_note}</p>}
          <div className="flex flex-wrap gap-2">
            <button type="button" className={quietButton} onClick={copy}>Copy</button>
            {job.mine && [[1, '👍', 'Good answer'], [-1, '👎', 'Poor answer']].map(([value, icon, title]) => (
              <button key={value} type="button" title={title} aria-label={title} aria-pressed={job.rating === value}
                className={`${quietButton} ${job.rating === value ? '!bg-primary !text-on-primary' : ''}`}
                onClick={() => act(() => aiApi.rate(job.id, job.rating === value ? 0 : value))}>{icon}</button>
            ))}
            {job.mine && job.review !== 'approved' && job.review !== 'submitted' && (
              <button type="button" className={quietButton} onClick={() => act(() => aiApi.submit(job.id, text), 'Sent for review.')}>Save as approved example (send for review)</button>
            )}
            {job.mine && !job.applied && taskList && (!job.scope || project?.can_lead) && (
              <button type="button" className={primaryButton} onClick={() => setTasks(readTasks())}>Create tasks…</button>
            )}
            {job.mine && !job.applied && job.agent === 'marketing' && (
              <button type="button" className={primaryButton} onClick={() => setPost({ title: job.input.slice(0, 80) || skill, platform: 'Instagram', content_type: job.skill === 'reel' ? 'Reel' : 'Post' })}>Add to content calendar…</button>
            )}
            {job.mine && !job.applied && actions.map(([kind, name, initial]) => (
              <button key={kind} type="button" className={quietButton} onClick={() => start(kind, initial())}>{name}</button>
            ))}
            {job.applied && <span className="text-xs text-on-surface-variant self-center">Added: {job.applied}</span>}
          </div>
          {job.can_review && (
            <div className="border-t border-outline-variant/30 pt-2 space-y-2">
              <input aria-label="Review note" placeholder="Note to the writer (optional)" className={input} value={note} onChange={(e) => setNote(e.target.value)} />
              <div className="flex gap-2 justify-end">
                <button type="button" className={quietButton} onClick={() => act(() => aiApi.decide(job.id, { approve: false, note }))}>Reject</button>
                <button type="button" className={primaryButton} onClick={() => act(() => aiApi.decide(job.id, { approve: true, note, text }), 'Approved and remembered.')}>Approve this wording</button>
              </div>
            </div>
          )}
          {tasks && (
            <div className="border-t border-outline-variant/30 pt-2 space-y-2">
              <p className="text-sm font-bold">Check the tasks, then confirm</p>
              {tasks.length === 0 && <p className="text-sm">No task lines found. Put each task on its own line starting with “- ”.</p>}
              {tasks.map((t, n) => (
                <div key={n} className="flex gap-2">
                  <input aria-label="Task title" className={input} value={t.title} onChange={(e) => setTasks(tasks.map((x, i) => (i === n ? { ...x, title: e.target.value } : x)))} />
                  <select aria-label="Assignee" className={`${input} !w-40`} value={t.assignee_id} onChange={(e) => setTasks(tasks.map((x, i) => (i === n ? { ...x, assignee_id: e.target.value } : x)))}>
                    <option value="">{project ? 'Nobody' : 'Me'}</option>
                    {people.map((p) => <option key={p.id} value={p.id}>{p.username}</option>)}
                  </select>
                  <button type="button" aria-label="Remove task" className={quietButton} onClick={() => setTasks(tasks.filter((_, i) => i !== n))}>×</button>
                </div>
              ))}
              <div className="flex gap-2 justify-end">
                <button type="button" className={quietButton} onClick={() => setTasks(null)}>Cancel</button>
                <button type="button" className={primaryButton} disabled={!tasks.length} onClick={() => act(async () => { await aiApi.tasks(job.id, tasks.filter((t) => t.title.trim()).map((t) => ({ ...t, assignee_id: Number(t.assignee_id) || null }))); setTasks(null); }, 'Tasks created.')}>
                  Create {tasks.length} in {project ? project.name : 'to-dos'}
                </button>
              </div>
            </div>
          )}
          {action && (
            <form onSubmit={confirm} className="border-t border-outline-variant/30 pt-2 flex flex-wrap gap-2 items-center">
              {'to' in action.fields && <input type="email" required aria-label="To" placeholder="To (email)" className={`${input} !w-60`} value={action.fields.to} onChange={(e) => field('to', e.target.value)} />}
              {['title', 'subject'].filter((k) => k in action.fields).map((k) => <input key={k} required aria-label={k} className={`${input} !w-72`} value={action.fields[k]} onChange={(e) => field(k, e.target.value)} />)}
              {'batch' in action.fields && (
                <select required aria-label="Batch" className={`${input} !w-auto`} value={action.fields.batch} onChange={(e) => field('batch', e.target.value)}>
                  <option value="">Batch…</option>{batches.map((b) => <option key={b.id} value={b.id}>{b.title}</option>)}
                </select>
              )}
              {'owner' in action.fields && (
                <select aria-label="Owner" className={`${input} !w-auto`} value={action.fields.owner} onChange={(e) => field('owner', e.target.value)}>
                  <option value="">Owner…</option>{people.map((p) => <option key={p.id} value={p.id}>{p.username}</option>)}
                </select>
              )}
              {['due', 'follow_up'].filter((k) => k in action.fields).map((k) => <input key={k} type="date" aria-label={k === 'due' ? 'Due date' : 'Follow up on'} className={`${input} !w-auto`} value={action.fields[k]} onChange={(e) => field(k, e.target.value)} />)}
              <button type="submit" className={primaryButton}>Confirm</button>
              <button type="button" className={quietButton} onClick={() => setAction(null)}>Cancel</button>
              <p className="w-full text-xs text-on-surface-variant">Read the text above first: it is used exactly as shown.</p>
            </form>
          )}
          {post && (
            <div className="border-t border-outline-variant/30 pt-2 flex flex-wrap gap-2 items-center">
              <input aria-label="Post title" className={`${input} !w-64`} value={post.title} onChange={(e) => setPost({ ...post, title: e.target.value })} />
              <select aria-label="Platform" className={`${input} !w-auto`} value={post.platform} onChange={(e) => setPost({ ...post, platform: e.target.value })}>{status.platforms.map((p) => <option key={p}>{p}</option>)}</select>
              <select aria-label="Content type" className={`${input} !w-auto`} value={post.content_type} onChange={(e) => setPost({ ...post, content_type: e.target.value })}>{status.content_types.map((p) => <option key={p}>{p}</option>)}</select>
              <button type="button" className={primaryButton} onClick={() => act(async () => { await aiApi.content(job.id, { ...post, text }); setPost(null); }, 'Saved as a draft in Marketing Studio.')}>Save draft</button>
            </div>
          )}
        </>
      )}
      {message && <p role="status" className="text-sm text-primary">{message}</p>}
    </article>
  );
};

export default AiResult;
