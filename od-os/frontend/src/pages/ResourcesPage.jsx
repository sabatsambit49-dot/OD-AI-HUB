import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { marketingApi } from '../api/marketingApi';
import { card, input, primaryButton, quietButton, reason } from '../components/work/shared';
import { Field } from '../components/marketing/ui';

const KIND_LABELS = { prompt: 'Prompt', caption: 'Caption', hashtags: 'Hashtags', script: 'Script' };
const OBJECTIVES = ['Product awareness', 'Engagement', 'Announcement', 'Lead generation', 'Course promotion'];
const LANGUAGES = ['English', 'Hindi', 'Odia'];
const DURATIONS = ['15-second', '30-second', '60-second', '3-minute'];

// Plain substitution of {names}; nothing is sent to any AI service.
const fill = (template, values) => template.replace(/\{(\w+)\}/g, (all, key) => (key in values ? values[key] || '(not given)' : all));

const copy = async (text, done) => {
  try {
    await navigator.clipboard.writeText(text);
    done('Copied.');
  } catch {
    done('Could not copy. Select the text and copy it yourself.');
  }
};

const Builder = ({ data, onNotice }) => {
  const prompts = data.snippets.filter((s) => s.kind === 'prompt');
  const [form, setForm] = useState({ template: '', brand: '', platform: 'Instagram', content_type: 'Reel',
    objective: OBJECTIVES[0], tone: '', language: LANGUAGES[0], duration: DURATIONS[1], instructions: '' });
  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));
  const template = prompts.find((s) => s.id === Number(form.template)) || prompts[0];
  const brand = data.brands.find((b) => b.id === Number(form.brand)) || data.brands[0];
  const result = useMemo(() => (template ? fill(template.body, {
    ...form, brand: brand?.name, description: brand?.description, audience: brand?.audience, tone: form.tone || brand?.tone,
  }) : ''), [template, brand, form]);

  const choose = (key, label, options) => (
    <Field label={label}>
      <select className={input} value={form[key]} onChange={set(key)}>
        {options.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
      </select>
    </Field>
  );
  const same = (list) => list.map((v) => [v, v]);

  if (!template) return <p className="text-sm text-on-surface-variant">Add a prompt template below to use the builder.</p>;
  return (
    <section className={card}>
      <h2 className="font-headline text-xl font-bold text-on-surface mb-3">Prompt builder</h2>
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        {choose('template', 'Template', prompts.map((s) => [s.id, s.title]))}
        {choose('brand', 'Brand', data.brands.map((b) => [b.id, b.name]))}
        {choose('platform', 'Platform', same(data.platforms))}
        {choose('content_type', 'Content type', same(data.content_types))}
        {choose('objective', 'Objective', same(OBJECTIVES))}
        {choose('language', 'Language', same(LANGUAGES))}
        {choose('duration', 'Duration', same(DURATIONS))}
        <Field label="Tone (blank uses the brand's)"><input className={input} value={form.tone} onChange={set('tone')} /></Field>
        <Field label="Additional instructions" className="sm:col-span-3"><textarea rows={2} className={input} value={form.instructions} onChange={set('instructions')} /></Field>
      </div>
      <Field label="Prepared prompt" className="mt-3"><textarea readOnly rows={10} className={input} value={result} /></Field>
      <div className="flex flex-wrap gap-2 mt-3">
        <button type="button" className={primaryButton} onClick={() => copy(result, onNotice)}>Copy prompt</button>
        {data.tools.filter((t) => t.category === 'AI writing').map((t) => (
          <a key={t.id} href={t.url} target="_blank" rel="noreferrer noopener" className={quietButton}>Open {t.name} ↗</a>
        ))}
      </div>
      <p className="text-xs text-on-surface-variant mt-2">You sign in to those tools with your own account. Only put information in a prompt that is safe to share outside the company.</p>
    </section>
  );
};

const ResourcesPage = () => {
  const { user, loading } = useAuth();
  const [data, setData] = useState(null);
  const [notice, setNotice] = useState('');
  const [tool, setTool] = useState({ name: '', url: '', category: 'Design' });
  const [snippet, setSnippet] = useState({ title: '', kind: 'prompt', category: '', body: '' });
  const [kind, setKind] = useState('');

  const load = useCallback(() => marketingApi.resources().then(setData).catch((err) => setNotice(reason(err))), []);
  useEffect(() => {
    setData(null);
    setNotice('');
    if (user) load();
  }, [user?.id, load]);

  if (!user) return <div className="p-10 text-center text-on-surface-variant">{loading ? 'Loading…' : 'Sign in to see the team resources.'}</div>;

  const act = async (action, after) => {
    try {
      await action();
      after?.();
      setNotice('Saved.');
      load();
    } catch (err) {
      setNotice(reason(err));
    }
  };
  const categories = data ? [...new Set(data.tools.map((t) => t.category))] : [];

  return (
    <main className="max-w-5xl mx-auto w-full px-4 py-8 space-y-5">
      <h1 className="font-headline text-3xl font-bold text-on-surface">Resources</h1>
      {notice && <div role="status" className="p-3 rounded-xl bg-primary/10 text-primary text-sm">{notice}</div>}
      {data && (
        <>
          <section className={card}>
            <h2 className="font-headline text-xl font-bold text-on-surface mb-3">Tools</h2>
            {categories.map((c) => (
              <div key={c} className="mb-3">
                <h3 className="text-xs font-bold uppercase text-on-surface-variant mb-1">{c}</h3>
                <div className="flex flex-wrap gap-2">
                  {data.tools.filter((t) => t.category === c).map((t) => (
                    <span key={t.id} className="inline-flex items-center gap-1 border border-outline-variant/40 rounded-xl px-3 py-2 text-sm">
                      <a href={t.url} target="_blank" rel="noreferrer noopener" className="font-semibold text-primary">{t.name} ↗</a>
                      {data.can_manage && <button type="button" aria-label={`Remove ${t.name}`} className="text-on-surface-variant hover:text-error"
                        onClick={() => window.confirm(`Remove ${t.name}?`) && act(() => marketingApi.deleteTool(t.id))}>×</button>}
                    </span>
                  ))}
                </div>
              </div>
            ))}
            {data.can_manage && (
              <form className="grid grid-cols-1 sm:grid-cols-4 gap-2 mt-3" onSubmit={(e) => { e.preventDefault(); act(() => marketingApi.addTool(tool), () => setTool({ ...tool, name: '', url: '' })); }}>
                <input required aria-label="Tool name" placeholder="Name" className={input} value={tool.name} onChange={(e) => setTool({ ...tool, name: e.target.value })} />
                <input required type="url" aria-label="Tool link" placeholder="https://…" className={input} value={tool.url} onChange={(e) => setTool({ ...tool, url: e.target.value })} />
                <input required aria-label="Tool group" placeholder="Group" className={input} value={tool.category} onChange={(e) => setTool({ ...tool, category: e.target.value })} />
                <button type="submit" className={primaryButton}>Add link</button>
              </form>
            )}
          </section>

          <Builder data={data} onNotice={setNotice} />

          <section className={card}>
            <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
              <h2 className="font-headline text-xl font-bold text-on-surface">Shared library</h2>
              <select aria-label="Kind" className={`${input} !w-auto`} value={kind} onChange={(e) => setKind(e.target.value)}>
                <option value="">Everything</option>
                {data.kinds.map((k) => <option key={k} value={k}>{KIND_LABELS[k]}</option>)}
              </select>
            </div>
            {data.snippets.filter((s) => !kind || s.kind === kind).map((s) => (
              <details key={s.id} className="border-b border-outline-variant/20 py-2">
                <summary className="cursor-pointer text-sm font-semibold text-on-surface">{s.title} <span className="text-xs text-on-surface-variant">· {KIND_LABELS[s.kind]}{s.category ? ` · ${s.category}` : ''}</span></summary>
                <pre className="whitespace-pre-wrap text-sm text-on-surface-variant my-2 font-body">{s.body}</pre>
                <div className="flex gap-2">
                  <button type="button" className={quietButton} onClick={() => copy(s.body, setNotice)}>Copy</button>
                  <button type="button" className={`${quietButton} text-error`} onClick={() => window.confirm(`Delete "${s.title}"?`) && act(() => marketingApi.deleteSnippet(s.id))}>Delete</button>
                </div>
              </details>
            ))}
            <form className="grid grid-cols-1 sm:grid-cols-3 gap-2 mt-4" onSubmit={(e) => { e.preventDefault(); act(() => marketingApi.addSnippet(snippet), () => setSnippet({ ...snippet, title: '', body: '' })); }}>
              <input required aria-label="Title" placeholder="Title" className={input} value={snippet.title} onChange={(e) => setSnippet({ ...snippet, title: e.target.value })} />
              <select aria-label="New item kind" className={input} value={snippet.kind} onChange={(e) => setSnippet({ ...snippet, kind: e.target.value })}>
                {data.kinds.map((k) => <option key={k} value={k}>{KIND_LABELS[k]}</option>)}
              </select>
              <input aria-label="Category" placeholder="Category, e.g. Instagram" className={input} value={snippet.category} onChange={(e) => setSnippet({ ...snippet, category: e.target.value })} />
              <textarea required rows={3} aria-label="Text" placeholder="Text. In prompts you can use {brand}, {platform}, {objective}, {tone}, {language}, {audience}, {instructions}" className={`${input} sm:col-span-3`} value={snippet.body} onChange={(e) => setSnippet({ ...snippet, body: e.target.value })} />
              <button type="submit" className={`${primaryButton} sm:col-start-3`}>Add to library</button>
            </form>
          </section>
        </>
      )}
    </main>
  );
};

export default ResourcesPage;
