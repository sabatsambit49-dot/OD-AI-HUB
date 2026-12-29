import React, { useState } from 'react';
import { moreApi } from '../../api/osExtraApi';
import { card, input, primaryButton, quietButton, reason } from '../../components/work/shared';
import { Empty, Page, today, useLoad } from '../../components/os/common';

const FIELDS = ['views', 'likes', 'comments', 'shares'];

const SocialPage = () => {
  const { data, error, setError, reload } = useLoad(moreApi.social, []);
  const [editing, setEditing] = useState(null);
  const [message, setMessage] = useState('');
  const run = async (fn) => {
    setError(''); setMessage('');
    try { await fn(); reload(); } catch (err) { setError(reason(err)); }
  };
  const total = (key) => (data || []).reduce((sum, r) => sum + (r[key] || 0), 0);
  return (
    <Page title="Social performance" error={error} actions={(
      <label className={`${quietButton} cursor-pointer`}>Import CSV
        <input type="file" accept=".csv" className="sr-only" onChange={(e) => {
          const f = e.target.files[0]; e.target.value = '';
          if (f) run(async () => { const out = await moreApi.importStats(f); setMessage(`Imported ${out.imported} rows.${out.skipped_lines.length ? ` Skipped lines: ${out.skipped_lines.join(', ')}.` : ''}`); });
        }} />
      </label>
    )}>
      <p className="text-sm text-on-surface-variant">Figures are typed in or imported from your platform's export (columns: url or title, date, views, likes, comments, shares).</p>
      {message && <p role="status" className="text-sm text-primary">{message}</p>}
      <p className="text-sm font-bold">{FIELDS.map((k) => `${total(k).toLocaleString()} ${k}`).join(' · ')}</p>
      {data?.length === 0 && <Empty>No published posts yet. Publish one in Marketing Studio first.</Empty>}
      {(data || []).map((r) => (
        <article key={r.id} className={`${card} space-y-2`}>
          <div className="flex flex-wrap gap-2 items-center justify-between">
            <h2 className="font-bold">{r.title} <span className="text-xs font-normal text-on-surface-variant">{r.brand} · {r.platform}</span></h2>
            <button type="button" className={quietButton} onClick={() => setEditing({ content_id: r.id, day: today(), views: r.views || 0, likes: r.likes || 0, comments: r.comments || 0, shares: r.shares || 0 })}>Add figures</button>
          </div>
          <p className="text-sm">{r.day ? `${FIELDS.map((k) => `${r[k]} ${k}`).join(' · ')} (as of ${r.day})` : 'No figures yet.'}</p>
          {editing?.content_id === r.id && (
            <form className="flex flex-wrap gap-2 items-end" onSubmit={(e) => { e.preventDefault(); run(async () => { await moreApi.addStat(editing); setEditing(null); }); }}>
              {['day', ...FIELDS].map((k) => (
                <label key={k} className="text-xs">{k}
                  <input className={`${input} !w-28 block`} type={k === 'day' ? 'date' : 'number'} min={0} required value={editing[k]} onChange={(e) => setEditing({ ...editing, [k]: e.target.value })} />
                </label>
              ))}
              <button type="submit" className={primaryButton}>Save</button>
            </form>
          )}
        </article>
      ))}
    </Page>
  );
};

export default SocialPage;
