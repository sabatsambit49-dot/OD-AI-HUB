import React, { useState } from 'react';
import { trainingApi } from '../../api/osExtraApi';
import { card, input, primaryButton, quietButton, reason } from '../../components/work/shared';
import { Chip, Empty, Page, useLoad } from '../../components/os/common';

const BLANK = { kind: 'answer', question: '', other_ways: '', answer: '', agent: 'all', active: true };

const Field = ({ text, children }) => (
  <label className="block"><span className="block text-xs font-bold text-on-surface-variant mb-1">{text}</span>{children}</label>
);

const TrainingPage = () => {
  const { data, error, setError, reload } = useLoad(trainingApi.all, []);
  const [form, setForm] = useState(BLANK);
  const [editing, setEditing] = useState(null);
  const [message, setMessage] = useState('');
  const [filter, setFilter] = useState('');
  const [probe, setProbe] = useState('');
  const [result, setResult] = useState(null);
  const set = (key) => (e) => setForm({ ...form, [key]: e.target.value });
  const run = async (fn, ok = '') => {
    setError(''); setMessage('');
    try { await fn(); setMessage(ok); reload(); } catch (err) { setError(reason(err)); }
  };
  const open = (entry, id = null) => {
    setForm(entry); setEditing(id); setMessage('');
    document.getElementById('teach')?.scrollIntoView({ behavior: 'smooth' });
  };
  const save = (e) => {
    e.preventDefault();
    run(async () => {
      await trainingApi.save(editing, form);
      setForm(BLANK); setEditing(null);
    }, 'Saved. Chats use it straight away.');
  };
  if (!data) return <Page title="Training" error={error} />;
  const needle = filter.trim().toLowerCase();
  const entries = data.entries.filter((t) => `${t.question} ${t.other_ways} ${t.answer}`.toLowerCase().includes(needle));
  const agentName = Object.fromEntries(data.agents);

  return (
    <Page title="Training" error={error} actions={(
      <label className={`${quietButton} cursor-pointer`}>Import CSV
        <input type="file" accept=".csv" className="sr-only" onChange={(e) => {
          const file = e.target.files[0]; e.target.value = '';
          if (file) run(async () => { const out = await trainingApi.importCsv(file); setMessage(`Imported ${out.imported}.${out.skipped_lines.length ? ` Skipped lines: ${out.skipped_lines.join(', ')}.` : ''}`); });
        }} />
      </label>
    )}>
      <p className="text-sm text-on-surface-variant">Type a question and the answer it should give. When someone asks it in a chat, this exact answer comes back from the database. You can also teach a task to run on an attached PDF.</p>
      <div className="grid grid-cols-3 gap-2">
        {[['Taught', data.entries.length], ['Times used', data.entries.reduce((n, t) => n + t.used, 0)], ['Not taught yet', data.untaught.length]].map(([text, value]) => (
          <div key={text} className={`${card} text-center`}><p className="text-2xl font-bold text-primary">{value}</p><p className="text-xs">{text}</p></div>
        ))}
      </div>
      {message && <p role="status" className="text-sm text-primary">{message}</p>}

      <form id="teach" onSubmit={save} className={`${card} space-y-3`}>
        <h2 className="font-headline font-bold">{editing ? 'Change an answer' : 'Teach a new answer'}</h2>
        <Field text="What are you teaching?">
          <select className={input} value={form.kind} onChange={set('kind')}>
            <option value="answer">An answer to a question</option>
            <option value="task">A task to do on a PDF</option>
          </select>
        </Field>
        <Field text={form.kind === 'task' ? 'Task name' : 'Question'}><input required maxLength={500} className={input} value={form.question} onChange={set('question')} placeholder={form.kind === 'task' ? 'List the deadlines' : 'What are the office timings?'} /></Field>
        <Field text="Other ways people ask it (one per line, optional)"><textarea rows={2} className={input} value={form.other_ways} onChange={set('other_ways')} placeholder={form.kind === 'task' ? 'what are the last dates' : 'when does the office open'} /></Field>
        <Field text={form.kind === 'task' ? 'Steps to follow, in plain words' : 'Answer'}><textarea required rows={4} maxLength={form.kind === 'task' ? 1200 : 6000} className={input} value={form.answer} onChange={set('answer')}
          placeholder={form.kind === 'task' ? 'List every deadline in the document with what is due. One line each.' : ''} /></Field>
        <div className="flex flex-wrap gap-3 items-end">
          {form.kind === 'answer' && (
            <Field text="Used by">
              <select className={input} value={form.agent} onChange={set('agent')}>{data.agents.map(([key, name]) => <option key={key} value={key}>{name}</option>)}</select>
            </Field>
          )}
          <label className="flex gap-2 text-sm pb-2"><input type="checkbox" checked={form.active} onChange={(e) => setForm({ ...form, active: e.target.checked })} />Switched on</label>
          <div className="ml-auto flex gap-2">
            {(editing || form.question) && <button type="button" className={quietButton} onClick={() => { setForm(BLANK); setEditing(null); }}>Cancel</button>}
            <button type="submit" className={primaryButton}>{editing ? 'Save changes' : 'Teach'}</button>
          </div>
        </div>
      </form>

      <form className={`${card} space-y-2`} onSubmit={(e) => { e.preventDefault(); run(async () => setResult(await trainingApi.tryIt(probe))); }}>
        <h2 className="font-headline font-bold">Try it</h2>
        <div className="flex gap-2">
          <input required aria-label="Test question" className={input} value={probe} onChange={(e) => { setProbe(e.target.value); setResult(null); }} placeholder="Ask the way someone else would" />
          <button type="submit" className={quietButton}>Check</button>
        </div>
        {result && (result.would_answer
          ? <p className="text-sm whitespace-pre-line"><b>Would answer ({result.match}% match):</b> {result.answer}</p>
          : <p className="text-sm">Would not answer. {result.question ? `Closest: “${result.question}” (${result.match}%). Add this wording under its “other ways”.` : 'Nothing similar has been taught.'}</p>)}
      </form>

      {data.untaught.length > 0 && (
        <section className={`${card} space-y-2`}>
          <h2 className="font-headline font-bold">Asked, but not taught yet</h2>
          {data.untaught.map((m) => (
            <div key={m.id} className="flex flex-wrap items-center gap-2 text-sm border-t border-outline-variant/20 pt-2">
              <span className="mr-auto break-words min-w-0">{m.question} <Chip>{m.times}×</Chip></span>
              <button type="button" className={primaryButton} onClick={() => open({ ...BLANK, question: m.question })}>Teach this</button>
              <button type="button" className={quietButton} onClick={() => run(() => trainingApi.dismiss(m.id))}>Ignore</button>
            </div>
          ))}
        </section>
      )}

      <div className="flex gap-2 items-center justify-between">
        <h2 className="font-headline font-bold">Taught answers</h2>
        <input aria-label="Search taught answers" placeholder="Search…" className={`${input} !w-48`} value={filter} onChange={(e) => setFilter(e.target.value)} />
      </div>
      {entries.length === 0 && <Empty>{data.entries.length ? 'No match.' : 'Nothing taught yet. The assistant starts empty.'}</Empty>}
      {entries.map((t) => (
        <article key={t.id} className={`${card} space-y-1`}>
          <div className="flex flex-wrap gap-2 items-center justify-between">
            <h3 className="font-bold text-sm">{t.question}</h3>
            <span className="flex gap-1"><Chip>{t.kind === 'task' ? 'PDF task' : agentName[t.agent] || t.agent}</Chip><Chip>used {t.used}×</Chip>{!t.active && <Chip tone="bg-amber-100 text-amber-800">Off</Chip>}</span>
          </div>
          <p className="text-sm whitespace-pre-line">{t.answer}</p>
          <div className="flex gap-2 justify-end">
            <button type="button" className={quietButton} onClick={() => open({ kind: t.kind, question: t.question, other_ways: t.other_ways, answer: t.answer, agent: t.agent, active: t.active }, t.id)}>Edit</button>
            <button type="button" className={`${quietButton} text-error`} onClick={() => window.confirm(`Remove "${t.question}"?`) && run(() => trainingApi.remove(t.id))}>Remove</button>
          </div>
        </article>
      ))}
    </Page>
  );
};

export default TrainingPage;
