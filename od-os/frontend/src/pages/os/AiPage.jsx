import React, { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { aiApi } from '../../api/osApi';
import { docApi } from '../../api/osExtraApi';
import { card, input, primaryButton, quietButton, reason } from '../../components/work/shared';
import { Empty, Page, saveBlob } from '../../components/os/common';
import AiResult from '../../components/os/AiResult';

const newId = () => `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
const OPTIONAL = ['general:none', 'project:progress', 'management:daily', 'management:weekly', 'founder:brief'];
const TILES = [['Create social posts', 'marketing', 'plan'], ['Generate reports', 'management', 'weekly'],
  ['Review code', 'development', 'review'], ['Prepare assignments', 'academy', 'assignment']];
const ENGINE = {
  offline: 'The AI engine (Ollama) is not running on this server, so requests will fail. An administrator needs to install or start it.',
  'no-model': 'Ollama is running but the model is not downloaded yet.',
};

const Meter = ({ text, used, limit }) => (
  <div>
    <p className="flex justify-between text-xs"><span>{text}</span><span>{used} of {limit}</span></p>
    <div className="h-1.5 rounded-full bg-surface-container-high overflow-hidden">
      <div className="h-full bg-primary" style={{ width: `${Math.min(100, (100 * used) / limit)}%` }} />
    </div>
  </div>
);

const Heading = ({ children }) => <p className="text-[11px] font-bold uppercase tracking-wide text-on-surface-variant mt-3 mb-1">{children}</p>;

const AiPage = () => {
  const [params, setParams] = useSearchParams();
  const tab = params.get('tab') === 'review' ? 'review' : 'chat';
  const [status, setStatus] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [waiting, setWaiting] = useState([]);
  const [thread, setThread] = useState(null);       // id of the open chat
  const [agent, setAgent] = useState('general');
  const [skill, setSkill] = useState('');
  const [scope, setScope] = useState('');
  const [knowledge, setKnowledge] = useState('');
  const [text, setText] = useState('');
  const [preference, setPreference] = useState('');
  const [error, setError] = useState('');
  const [requestId, setRequestId] = useState(newId);
  const [file, setFile] = useState(null);       // an attached document
  const [task, setTask] = useState('');
  const [taughtTasks, setTaughtTasks] = useState([]);
  const [reading, setReading] = useState(false);
  useEffect(() => { docApi.tasks().then(setTaughtTasks).catch(() => {}); }, []);
  const attach = async (e) => {
    const picked = e.target.files[0];
    e.target.value = '';
    if (!picked) return;
    setError('');
    setReading(true);
    try { setFile(await docApi.attach(picked)); } catch (err) { setError(reason(err)); }
    setReading(false);
  };
  const [menu, setMenu] = useState(false);      // phones: agents and past chats are folded away

  const load = useCallback(async () => {
    try {
      const [s, mine] = await Promise.all([aiApi.status(), aiApi.jobs()]);
      setStatus(s);
      setJobs(mine);
      setWaiting(s.can_review ? await aiApi.review() : []);
    } catch (err) { setError(reason(err)); }
  }, []);

  useEffect(() => { load(); }, [load]);
  useEffect(() => { if (status) setPreference(status.preference); }, [status?.preference]);
  const busy = jobs.some((j) => ['waiting', 'running'].includes(j.status));
  useEffect(() => {
    if (!busy) return undefined;
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [busy, load]);

  if (!status) return <Page title="OD Intelligence" error={error} />;

  const keys = Object.keys(status.agents).sort((a, b) => (b === 'trained') - (a === 'trained'));
  const turns = jobs.filter((j) => j.thread_id === thread).reverse();
  const open = turns[0];
  const agentKey = open?.agent || (status.agents[agent] ? agent : 'general');
  const current = status.agents[agentKey];
  const skillKey = current?.skills[skill] ? skill : open?.skill || Object.keys(current?.skills || {})[0];
  const options = current?.scope === 'brand' ? status.brands.map((b) => [`brand:${b.id}`, b.name])
    : current?.scope === 'project' ? status.projects.map((p) => [`project:${p.id}`, p.name]) : [];
  const needsScope = current?.scope === 'brand' || skillKey === 'progress';
  const scopeValue = open ? open.scope : options.some(([v]) => v === scope) ? scope : (needsScope ? options[0]?.[0] || '' : '');
  const optional = OPTIONAL.includes(`${agentKey}:${skillKey}`);
  const chats = [...new Set(jobs.map((j) => j.thread_id))].map((id) => [id, [...jobs].reverse().find((j) => j.thread_id === id)]);
  const u = status.usage;

  const newChat = (nextAgent = agentKey, nextSkill = '') => {
    setMenu(false); setThread(null); setAgent(nextAgent); setSkill(nextSkill); setScope(''); setText(''); setError(''); setParams({});
  };

  const ask = async (e) => {
    e?.preventDefault();
    setError('');
    try {
      const job = await aiApi.ask({ request_id: requestId, agent: agentKey, skill: skillKey, scope: scopeValue, input: text, knowledge, thread_id: thread,
        ...(agentKey === 'trained' && file ? { upload_id: file.id, task_id: Number(task) || null } : {}) });
      setRequestId(newId());
      setText('');
      setFile(null);
      setTask('');
      await load();
      setThread(job.thread_id);
    } catch (err) { setError(reason(err)); }
  };

  const side = (active) => `block w-full text-left px-2 py-1 rounded-lg text-sm truncate ${active ? 'bg-primary text-on-primary' : 'hover:bg-surface-container-high'}`;
  const select = (label, value, onChange, list, disabled) => (
    <select aria-label={label} className={`${input} !w-auto`} value={value} disabled={disabled} onChange={(e) => onChange(e.target.value)}>
      {list.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
    </select>
  );

  return (
    <Page title="OD Intelligence" error={error} actions={(
      <>
        {status.admin && <button type="button" className={quietButton} onClick={async () => saveBlob(await aiApi.dataset(), 'approved-examples.jsonl')}>Export approved examples</button>}
        {status.can_review && <button type="button" className={tab === 'review' ? primaryButton : quietButton} onClick={() => setParams(tab === 'review' ? {} : { tab: 'review' })}>To review ({waiting.length})</button>}
      </>
    )}>
      {ENGINE[status.engine] && agentKey !== 'trained' && <div className="p-3 rounded-xl bg-amber-100 text-amber-900 text-sm">{ENGINE[status.engine]}</div>}

      <div className="grid gap-4 md:grid-cols-[14rem_1fr] items-start">
        <button type="button" className={`${quietButton} md:hidden flex justify-between items-center`} aria-expanded={menu} onClick={() => setMenu(!menu)}>
          <span>{current.name} · agents and chats</span>
          <span className="material-symbols-outlined">{menu ? 'expand_less' : 'expand_more'}</span>
        </button>
        <aside className={`${card} ${menu ? '' : 'hidden md:block'}`}>
          <button type="button" className={`${primaryButton} w-full`} onClick={() => newChat()}>+ New chat</button>
          <Heading>My agents</Heading>
          {keys.map((k) => <button key={k} type="button" className={side(!open && k === agentKey)} onClick={() => newChat(k)}>{status.agents[k].name}</button>)}
          <Heading>Knowledge</Heading>
          {['', ...status.folders].map((f) => <button key={f || 'all'} type="button" className={side(knowledge === f)} onClick={() => setKnowledge(f)}>{f || 'All documents'}</button>)}
          <Link to="/os/m/document" className="block px-2 py-1 text-xs text-primary underline">Upload documents</Link>
          <Heading>Recent chats</Heading>
          {chats.length === 0 && <p className="px-2 text-xs text-on-surface-variant">None yet.</p>}
          {chats.slice(0, 12).map(([id, first]) => (
            <button key={id} type="button" className={side(thread === id)} onClick={() => { setMenu(false); setThread(id); setSkill(''); setParams({}); }}>
              {first.input || status.agents[first.agent]?.skills[first.skill]?.name || first.skill}
            </button>
          ))}
          <Heading>Usage</Heading>
          <div className="space-y-2">
            <Meter text="Today" used={u.my_day} limit={status.limits.my_day} />
            <Meter text="This week" used={u.my_week} limit={status.limits.my_week} />
          </div>
          <details className="mt-3 text-xs">
            <summary className="cursor-pointer font-bold">How I like answers</summary>
            <textarea aria-label="Preferences" rows={3} maxLength={600} className={`${input} mt-1`} placeholder="e.g. short, friendly, no emojis" value={preference} onChange={(e) => setPreference(e.target.value)} />
            <button type="button" className={`${quietButton} mt-1`} onClick={async () => { try { await aiApi.preference(preference); load(); } catch (err) { setError(reason(err)); } }}>
              {preference.trim() === status.preference ? 'Saved' : 'Save'}
            </button>
          </details>
        </aside>

        {tab === 'review' ? (
          <div className="space-y-3">
            {waiting.length === 0 && <Empty>Nothing is waiting for review.</Empty>}
            {waiting.map((j) => <AiResult key={`${j.id}-${j.review}`} job={j} status={status} onChanged={load} />)}
          </div>
        ) : (
          <div className="space-y-3 min-w-0">
            {!open && (
              <div className="text-center py-6 space-y-4">
                <h2 className="font-headline text-xl font-bold">How can I help you today?</h2>
                <div className="grid grid-cols-2 gap-3 max-w-lg mx-auto">
                  {TILES.filter(([, a]) => status.agents[a]).map(([title, a, s]) => (
                    <button key={title} type="button" className={`${card} font-semibold text-sm hover:bg-surface-container-low`} onClick={() => newChat(a, s)}>{title}</button>
                  ))}
                </div>
              </div>
            )}
            {turns.map((j) => <AiResult key={`${j.id}-${j.status}-${j.review}`} job={j} status={status} onChanged={load} />)}
            <form onSubmit={ask} className={`${card} space-y-2`}>
              <div className="flex flex-wrap gap-2 items-center">
                <span className="font-headline font-bold text-sm">{current.name}</span>
                {select('Task', skillKey, setSkill, Object.entries(current.skills).map(([k, s]) => [k, s.name]))}
                {current.scope && select(current.scope === 'brand' ? 'Brand' : 'Project', scopeValue, setScope,
                  [...(needsScope ? [] : [['', 'No project']]), ...options], Boolean(open))}
                {knowledge && <span className="text-xs text-on-surface-variant">Reading: {knowledge}</span>}
              </div>
              {agentKey === 'trained' && (
                <div className="flex flex-wrap gap-2 items-center">
                  <label className={`${quietButton} cursor-pointer flex items-center gap-1`}>
                    <span className="material-symbols-outlined text-lg">attach_file</span>{reading ? 'Reading…' : 'Attach PDF'}
                    <input type="file" accept=".pdf,.docx,.txt,.md,.csv" className="sr-only" disabled={reading} onChange={attach} />
                  </label>
                  {file && (
                    <>
                      <span className="text-sm break-all">{file.name} · {file.pages ? `${file.pages} pages, ` : ''}{file.words} words
                        <button type="button" className="ml-2 text-error underline" onClick={() => { setFile(null); setTask(''); }}>remove</button></span>
                      {select('Task on the document', task, setTask, [['', 'Answer my question'], ...taughtTasks.map((t) => [String(t.id), t.name])])}
                    </>
                  )}
                </div>
              )}
              <textarea aria-label="Request" rows={3} maxLength={2000} required={!optional && !(agentKey === 'trained' && file)} className={input}
                placeholder={agentKey === 'trained' ? 'Ask a question…' : current.skills[skillKey].hint} value={text} onChange={(e) => setText(e.target.value)}
                onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); e.currentTarget.form.requestSubmit(); } }} />
              <div className="flex justify-between items-center">
                <span className="text-xs text-on-surface-variant">{agentKey === 'trained' ? current.skills[skillKey].hint : `${status.model} on our own server. Chats are private, except that questions nobody has taught go to the trainer without your name.`}</span>
                <button type="submit" className={primaryButton}>Send</button>
              </div>
            </form>
          </div>
        )}
      </div>
    </Page>
  );
};

export default AiPage;
