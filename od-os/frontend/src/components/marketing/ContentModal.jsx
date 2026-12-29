import React, { useEffect, useState } from 'react';
import Modal from '../common/Modal';
import { marketingApi } from '../../api/marketingApi';
import { input, primaryButton, quietButton, reason } from '../work/shared';
import { Badge, Field } from './ui';

const EMPTY = { title: '', platform: 'Instagram', content_type: 'Post', brief: '', caption: '', hashtags: '',
  creative_url: '', publish_at: '', campaign_id: '', assignee_id: '', designer_id: '' };
const EDITABLE = ['idea', 'draft', 'changes'];

const toForm = (item) => ({ ...EMPTY, ...Object.fromEntries(Object.entries(item).map(([k, v]) => [k, v ?? ''])),
  publish_at: item.publish_at ? item.publish_at.slice(0, 16) : '' });

const ContentModal = ({ id, me, brands, campaigns, defaults, onClose, onChanged }) => {
  const [item, setItem] = useState(null);
  const [form, setForm] = useState({ ...EMPTY, brand_id: brands[0]?.id || '', ...defaults });
  const [note, setNote] = useState('');
  const [url, setUrl] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const show = (data) => { setItem(data); setForm(toForm(data)); setNote(''); setUrl(data.published_url || ''); };

  useEffect(() => {
    if (id) marketingApi.item(id).then(show).catch((err) => setError(reason(err)));
  }, [id]);

  const can = (right) => me.rights.includes(right);
  const involved = item && [item.created_by_id, item.assignee_id, item.designer_id].includes(me.user_id);
  const editable = !item ? can('create') : EDITABLE.includes(item.status) && (involved || can('approve') || can('manage'));
  const mayMove = item && (involved || can('approve') || can('manage'));
  const mayReview = item?.status === 'review' && can('approve') && (!involved || me.is_admin);
  const mayDelete = item && (can('manage') || (item.created_by_id === me.user_id && ['idea', 'draft'].includes(item.status)));

  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));
  const body = (isIdea) => ({
    ...form,
    brand_id: Number(form.brand_id),
    campaign_id: form.campaign_id ? Number(form.campaign_id) : null,
    assignee_id: form.assignee_id ? Number(form.assignee_id) : null,
    designer_id: form.designer_id ? Number(form.designer_id) : null,
    publish_at: form.publish_at || null,
    is_idea: Boolean(isIdea),
  });

  const run = async (action) => {
    setBusy(true);
    setError('');
    try {
      const data = await action();
      if (data) show(data);
      onChanged();
      if (data === null) onClose();
    } catch (err) {
      setError(reason(err));
    } finally {
      setBusy(false);
    }
  };

  const save = (isIdea) => run(() => (item ? marketingApi.saveContent(item.id, body()) : marketingApi.addContent(body(isIdea))));
  // unsaved edits go with the move, so "send for review" sends what is on screen
  const move = (status, extra = {}) => run(async () => {
    if (editable) await marketingApi.saveContent(item.id, body());
    return marketingApi.move(item.id, { status, ...extra });
  });
  const remove = () => {
    if (window.confirm('Delete this content?')) run(async () => { await marketingApi.deleteContent(item.id); return null; });
  };

  const textInput = (key, label, props = {}) => (
    <Field label={label} className={props.wide ? 'sm:col-span-2' : ''}>
      {props.rows
        ? <textarea rows={props.rows} className={input} value={form[key]} onChange={set(key)} disabled={!editable} />
        : <input type={props.type || 'text'} className={input} value={form[key]} onChange={set(key)} disabled={!editable} required={props.required} />}
    </Field>
  );
  const select = (key, label, options, empty) => (
    <Field label={label}>
      <select className={input} value={form[key]} onChange={set(key)} disabled={!editable}>
        {empty && <option value="">{empty}</option>}
        {options.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
      </select>
    </Field>
  );
  const people = me.people.map((p) => [p.id, p.username]);

  return (
    <Modal isOpen onClose={onClose} title={item ? item.title : 'New content'} maxWidth="max-w-2xl">
      <form onSubmit={(e) => { e.preventDefault(); save(false); }} className="space-y-4">
        {error && <div role="alert" className="p-3 rounded-xl bg-error/10 text-error text-sm">{error}</div>}
        {item && (
          <p className="flex items-center gap-2 text-sm text-on-surface-variant">
            <Badge status={item.status} /> by {item.created_by?.username || 'someone who left'}
          </p>
        )}
        {item?.review_note && <div className="p-3 rounded-xl bg-orange-100 text-orange-900 text-sm">Reviewer: {item.review_note}</div>}

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          {textInput('title', 'Title', { wide: true, required: true })}
          {select('brand_id', 'Brand', brands.map((b) => [b.id, b.name]))}
          {select('campaign_id', 'Campaign', campaigns.filter((c) => c.brand_id === Number(form.brand_id)).map((c) => [c.id, c.name]), 'None')}
          {select('platform', 'Platform', me.platforms.map((p) => [p, p]))}
          {select('content_type', 'Content type', me.content_types.map((p) => [p, p]))}
          {select('assignee_id', 'Writer', people, 'Nobody yet')}
          {select('designer_id', 'Designer', people, 'Nobody yet')}
          {textInput('publish_at', 'Publishing date and time', { type: 'datetime-local' })}
          {textInput('creative_url', 'Design / video link', { type: 'url' })}
          {textInput('brief', 'Brief', { rows: 2, wide: true })}
          {textInput('caption', 'Caption or script', { rows: 4, wide: true })}
          {textInput('hashtags', 'Hashtags', { wide: true })}
        </div>

        <div className="flex flex-wrap gap-2 justify-end">
          {mayDelete && <button type="button" className={`${quietButton} mr-auto text-error`} onClick={remove} disabled={busy}>Delete</button>}
          {!item && <button type="button" className={quietButton} disabled={busy || !form.title} onClick={() => save(true)}>Save as idea</button>}
          {editable && <button type="submit" className={primaryButton} disabled={busy}>{item ? 'Save' : 'Save draft'}</button>}
          {mayMove && item.status === 'idea' && <button type="button" className={quietButton} disabled={busy} onClick={() => move('draft')}>Start draft</button>}
          {mayMove && EDITABLE.includes(item.status) && <button type="button" className={primaryButton} disabled={busy} onClick={() => move('review')}>Send for review</button>}
          {mayMove && ['review', 'approved'].includes(item.status) && <button type="button" className={quietButton} disabled={busy} onClick={() => move('draft')}>Back to draft</button>}
          {mayMove && ['approved', 'scheduled'].includes(item.status) && (
            <>
              <button type="button" className={quietButton} disabled={busy} onClick={() => move('scheduled', { publish_at: form.publish_at || null })}>Schedule</button>
              <button type="button" className={primaryButton} disabled={busy} onClick={() => move('published', { published_url: url || null })}>Mark published</button>
            </>
          )}
        </div>

        {mayMove && ['approved', 'scheduled'].includes(item.status) && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Field label="Publishing date and time">
              <input type="datetime-local" className={input} value={form.publish_at} onChange={set('publish_at')} />
            </Field>
            <Field label="Published post link (optional)">
              <input type="url" className={input} value={url} onChange={(e) => setUrl(e.target.value)} />
            </Field>
          </div>
        )}
        {item?.published_url && item.status === 'published' && (
          <a href={item.published_url} target="_blank" rel="noreferrer noopener" className="text-sm font-bold text-primary underline">Open the published post</a>
        )}

        {mayReview && (
          <div className="border-t border-outline-variant/30 pt-3 space-y-2">
            <Field label="Review note (required when asking for changes)">
              <textarea rows={2} className={input} value={note} onChange={(e) => setNote(e.target.value)} />
            </Field>
            <div className="flex gap-2 justify-end">
              <button type="button" className={quietButton} disabled={busy || !note.trim()} onClick={() => move('changes', { note })}>Ask for changes</button>
              <button type="button" className={primaryButton} disabled={busy} onClick={() => move('approved', { note: note || null })}>Approve</button>
            </div>
          </div>
        )}

        {item?.history?.length > 0 && (
          <details className="text-xs text-on-surface-variant">
            <summary className="cursor-pointer font-bold">History ({item.history.length})</summary>
            <ul className="mt-2 space-y-1">
              {item.history.map((h, n) => (
                <li key={n}>{new Date(h.at).toLocaleString()} · {h.by} · {h.action}{h.note ? `: ${h.note}` : ''}</li>
              ))}
            </ul>
          </details>
        )}
      </form>
    </Modal>
  );
};

export default ContentModal;
