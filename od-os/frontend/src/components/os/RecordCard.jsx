import React from 'react';
import { osApi } from '../../api/osApi';
import { moreApi } from '../../api/osExtraApi';
import { card, quietButton, reason } from '../work/shared';
import { Chip, label, saveBlob } from './common';

const MOVE_LABELS = { approved: 'Approve', rejected: 'Reject', changes: 'Ask for changes', pending: 'Send for approval', published: 'Publish' };
const TONES = {
  approved: 'bg-emerald-100 text-emerald-800', published: 'bg-emerald-100 text-emerald-800', paid: 'bg-emerald-100 text-emerald-800',
  pending: 'bg-amber-100 text-amber-800', due: 'bg-amber-100 text-amber-800', changes: 'bg-orange-200 text-orange-900',
  rejected: 'bg-red-200 text-red-900',
};

const RecordCard = ({ record, spec, onEdit, onChanged, onError }) => {
  const run = async (action) => {
    try { await action(); onChanged(); } catch (err) { onError(reason(err)); }
  };
  const show = (f) => {
    const value = record.data[f.key];
    if (value === undefined) return null;
    if (f.type === 'file') {
      return <button type="button" className="text-primary underline" onClick={async () => {
        try { saveBlob(await osApi.download(record.id, f.key), value.name); } catch { onError('Could not download that file.'); }
      }}>{value.name}</button>;
    }
    if (f.type === 'link') return <a href={value} target="_blank" rel="noreferrer noopener" className="text-primary underline break-all">{value}</a>;
    if (f.type === 'datetime') return new Date(value).toLocaleString();
    return record.labels[f.key] || <span className="whitespace-pre-line">{value}</span>;
  };

  return (
    <article className={card}>
      <div className="flex flex-wrap items-center gap-2 justify-between">
        <h2 className="font-headline font-bold text-on-surface">{record.title}</h2>
        {record.stale && <Chip tone="bg-amber-100 text-amber-800">Check against latest release</Chip>}
        {record.status && <Chip tone={TONES[record.status]}>{label(record.status)}</Chip>}
      </div>
      <dl className="mt-2 text-sm space-y-1">
        {spec.fields.filter((f) => f.key !== 'title' && record.data[f.key] !== undefined).map((f) => (
          <div key={f.key} className="grid grid-cols-[9rem_1fr] gap-2">
            <dt className="text-on-surface-variant">{f.label}</dt>
            <dd className="min-w-0 break-words">{show(f)}</dd>
          </div>
        ))}
      </dl>
      {record.data._versions?.length > 0 && (
        <details className="mt-2 text-sm">
          <summary className="cursor-pointer text-on-surface-variant">Earlier versions ({record.data._versions.length})</summary>
          {record.data._versions.map((v, n) => (
            <button key={v.token} type="button" className="block text-primary underline" onClick={async () => {
              try { saveBlob(await moreApi.version(record.id, n), v.name); } catch { onError('Could not download that file.'); }
            }}>{v.name} — replaced {new Date(v.at).toLocaleString()} by {v.by}</button>
          ))}
        </details>
      )}
      <div className="flex flex-wrap items-center gap-2 mt-3">
        <span className="text-xs text-on-surface-variant mr-auto">{record.by} · {new Date(record.created_at).toLocaleDateString()}</span>
        {record.moves.map((target) => (
          <button key={target} type="button" className={quietButton} onClick={() => run(() => osApi.moveRecord(record.id, target))}>
            {MOVE_LABELS[target] || `Mark ${label(target).toLowerCase()}`}
          </button>
        ))}
        {record.can_edit && onEdit && <button type="button" className={quietButton} onClick={() => onEdit(record)}>Edit</button>}
        {record.can_delete && (
          <button type="button" className={`${quietButton} text-error`}
            onClick={() => window.confirm(`Delete "${record.title}"?`) && run(() => osApi.deleteRecord(record.id))}>Delete</button>
        )}
      </div>
    </article>
  );
};

export default RecordCard;
