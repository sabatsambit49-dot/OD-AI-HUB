import React, { useCallback, useEffect, useRef, useState } from 'react';
import Comments from './Comments';
import { workApi } from '../../api/workApi';
import { STATUS_LABELS, TONES, card, formatDate, input, primaryButton, quietButton, reason } from './shared';

const EMPTY = { team_id: '', title: '', area: '', severity: 'medium', steps: '', expected: '', actual: '' };

// With `bug`, edits that report; otherwise files a new one.
const BugForm = ({ teams, bug, onAdded, onError, onCancel }) => {
  const [form, setForm] = useState(() => (bug
    ? { ...EMPTY, ...Object.fromEntries(Object.keys(EMPTY).map((k) => [k, bug[k] || ''])) }
    : EMPTY));
  const [busy, setBusy] = useState(false);
  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      if (bug) {
        const { team_id, ...changes } = form;
        await workApi.updateBug(bug.id, changes);
      } else {
        await workApi.addBug({ ...form, team_id: Number(form.team_id || teams[0].id) });
        setForm({ ...EMPTY, team_id: form.team_id });
      }
      onAdded();
    } catch (err) {
      onError(reason(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className={`${card} grid gap-3 md:grid-cols-4`}>
      <h2 className="font-headline text-lg font-bold md:col-span-4">{bug ? `Edit bug #${bug.id}` : 'Report a bug'}</h2>
      <input required minLength={3} maxLength={200} aria-label="Bug title" placeholder="Short title of the problem" value={form.title} onChange={set('title')} className={`${input} md:col-span-4`} />
      {!bug && teams.length > 1 && (
        <select aria-label="Team" value={form.team_id || teams[0].id} onChange={set('team_id')} className={input}>
          {teams.map((t) => <option key={t.id} value={t.id}>{t.organisation} — {t.name}</option>)}
        </select>
      )}
      <input maxLength={100} aria-label="Area" placeholder="Screen or feature" value={form.area} onChange={set('area')} className={`${input} md:col-span-2`} />
      <select aria-label="Severity" value={form.severity} onChange={set('severity')} className={input}>
        {['low', 'medium', 'high', 'critical'].map((s) => <option key={s} value={s}>{s[0].toUpperCase() + s.slice(1)} severity</option>)}
      </select>
      <textarea required minLength={3} rows={3} aria-label="Steps to reproduce" placeholder="Steps to reproduce" value={form.steps} onChange={set('steps')} className={`${input} md:col-span-4`} />
      <textarea rows={2} aria-label="Expected result" placeholder="What should happen" value={form.expected} onChange={set('expected')} className={`${input} md:col-span-2`} />
      <textarea rows={2} aria-label="Actual result" placeholder="What actually happens" value={form.actual} onChange={set('actual')} className={`${input} md:col-span-2`} />
      <div className="md:col-span-4 flex gap-2 justify-end">
        {bug && <button type="button" onClick={onCancel} className={quietButton}>Cancel</button>}
        <button type="submit" disabled={busy} className={primaryButton}>{bug ? 'Save changes' : 'Submit bug'}</button>
      </div>
    </form>
  );
};

const Bug = ({ bug, me, act, focusKey, reload, onError }) => {
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState(false);
  const row = useRef(null);
  const fixers = me.fixers[bug.organisation] || [];

  useEffect(() => {
    if (focusKey) {
      setOpen(true);
      row.current?.scrollIntoView({ block: 'center' });
    }
  }, [focusKey]);

  return (
    <li ref={row} className={`${card} !p-4 ${focusKey ? 'ring-2 ring-primary' : ''}`}>
      <button type="button" onClick={() => setOpen(!open)} aria-expanded={open} className="w-full flex flex-wrap items-center gap-3 text-left">
        <span className="text-xs text-on-surface-variant">#{bug.id}</span>
        <span className="flex-grow font-semibold text-on-surface">{bug.title}</span>
        <span className={`text-xs rounded px-2 py-0.5 font-semibold capitalize ${TONES[bug.severity]}`}>{bug.severity}</span>
        <span className="text-xs rounded px-2 py-0.5 font-bold bg-primary-container/20 text-primary">{STATUS_LABELS[bug.status]}</span>
        <span className="w-full text-xs text-on-surface-variant">
          {[bug.area, `reported by ${bug.reporter?.username || 'a removed user'}`, formatDate(bug.created_at), bug.assignee ? `fixer: ${bug.assignee.username}` : 'no fixer yet', bug.comments.length && `${bug.comments.length} comment(s)`].filter(Boolean).join(' · ')}
        </span>
      </button>
      {open && (
        <div className="mt-3 pt-3 border-t border-outline-variant/20 space-y-3 text-sm">
          {[['Steps to reproduce', bug.steps], ['Expected', bug.expected], ['Actual', bug.actual]].filter(([, v]) => v).map(([label, value]) => (
            <div key={label}><p className="text-xs uppercase font-bold text-on-surface-variant">{label}</p><p className="whitespace-pre-line">{value}</p></div>
          ))}
          <div className="flex flex-wrap items-center gap-2">
            {bug.moves.map((status) => (
              <button key={status} type="button" onClick={() => act(() => workApi.updateBug(bug.id, { status }))} className={quietButton}>
                {status === 'open' ? 'Reopen' : `Mark ${STATUS_LABELS[status].toLowerCase()}`}
              </button>
            ))}
            {bug.can_manage && (
              <select aria-label="Who fixes it" value={bug.assignee?.id || ''} onChange={(e) => act(() => workApi.updateBug(bug.id, { assignee_id: Number(e.target.value) || null }))} className={`${input} !w-auto`}>
                <option value="">No fixer yet</option>
                {fixers.map((p) => <option key={p.id} value={p.id}>{p.username}</option>)}
              </select>
            )}
            {bug.can_edit && <button type="button" onClick={() => setEditing(!editing)} className={quietButton}>Edit</button>}
            {me.is_admin && (
              <button type="button" onClick={() => window.confirm(`Delete bug #${bug.id}?`) && act(() => workApi.deleteBug(bug.id))} className={quietButton}>Delete</button>
            )}
          </div>
          {editing && <BugForm bug={bug} teams={[]} onError={onError} onCancel={() => setEditing(false)} onAdded={() => { setEditing(false); reload(); }} />}
          <Comments comments={bug.comments} onSend={(body) => act(() => workApi.comment(bug.id, body))} />
        </div>
      )}
    </li>
  );
};

const BugsPanel = ({ me, focus, focusKey, onError }) => {
  const [bugs, setBugs] = useState(null);
  const [filter, setFilter] = useState('active');

  const load = useCallback(async () => {
    try { setBugs(await workApi.bugs()); } catch (err) { onError(reason(err)); }
  }, [onError]);

  useEffect(() => { load(); }, [load, focusKey]);

  const act = async (work) => {
    try {
      await work();
      await load();
      return true;
    } catch (err) {
      onError(reason(err));
      return false;
    }
  };

  if (!bugs) return <p className="text-on-surface-variant">Loading…</p>;
  const active = ['open', 'in_progress', 'fixed'];
  const shown = bugs.filter((b) => b.id === focus || filter === 'all' || (filter === 'active' ? active.includes(b.status) : b.status === filter));

  return (
    <div className="space-y-5">
      {me.report_teams.length > 0 && <BugForm teams={me.report_teams} onAdded={load} onError={onError} />}
      <select aria-label="Show bugs" value={filter} onChange={(e) => setFilter(e.target.value)} className={`${input} !w-auto`}>
        <option value="active">Still being worked on</option>
        <option value="all">All bugs</option>
        {['open', 'in_progress', 'fixed', 'closed', 'rejected'].map((s) => <option key={s} value={s}>{STATUS_LABELS[s]}</option>)}
      </select>
      {shown.length ? (
        <ul className="space-y-2">{shown.map((b) => <Bug key={b.id} bug={b} me={me} act={act} focusKey={b.id === focus ? focusKey : null} reload={load} onError={onError} />)}</ul>
      ) : (
        <p className={`${card} text-sm text-on-surface-variant`}>No bugs here.</p>
      )}
    </div>
  );
};

export default BugsPanel;
