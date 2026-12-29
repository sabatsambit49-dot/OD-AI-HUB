import React, { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { osApi } from '../../api/osApi';
import { useOs } from '../../context/OsContext';
import { input, primaryButton, quietButton } from '../../components/work/shared';
import { Empty, Page, label, saveBlob, useLoad } from '../../components/os/common';
import RecordCard from '../../components/os/RecordCard';
import RecordForm from '../../components/os/RecordForm';

const ModulePage = () => {
  const { kind } = useParams();
  const info = useOs();
  const [filter, setFilter] = useState('');
  const [status, setStatus] = useState('');
  const [editing, setEditing] = useState(null);   // a record, or 'new'
  const { data, error, setError, reload } = useLoad(() => osApi.records(kind), [kind]);
  useEffect(() => { setFilter(''); setStatus(''); setEditing(null); }, [kind]);

  const spec = info?.modules[kind];
  if (!info) return <Page title="Loading…" />;
  if (!spec) return <Page title="Not available" error="Your role doesn't include this." />;

  const needle = filter.trim().toLowerCase();
  const rows = (data || []).filter((r) => r.kind === kind && (!status || r.status === status)
    && (!needle || JSON.stringify([r.data, r.labels]).toLowerCase().includes(needle)));
  const total = rows.reduce((sum, r) => sum + (r.data.amount || 0), 0);

  return (
    <Page title={spec.label} error={error} actions={(
      <>
        <input aria-label="Filter" placeholder="Filter…" className={`${input} !w-40`} value={filter} onChange={(e) => setFilter(e.target.value)} />
        {spec.statuses.length > 0 && (
          <select aria-label="Status" className={`${input} !w-auto`} value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All</option>
            {spec.statuses.map((s) => <option key={s} value={s}>{label(s)}</option>)}
          </select>
        )}
        <button type="button" className={quietButton} onClick={async () => saveBlob(await osApi.export(kind), `${kind}.csv`)}>Export CSV</button>
        {spec.can_add && <button type="button" className={primaryButton} onClick={() => setEditing('new')}>+ Add</button>}
      </>
    )}>
      {spec.fields.some((f) => f.key === 'amount') && rows.length > 0 && <p className="text-sm font-bold">Total shown: ₹{total.toLocaleString('en-IN')}</p>}
      {data && rows.length === 0 && <Empty>Nothing here yet.</Empty>}
      <div className="grid gap-3 md:grid-cols-2">
        {rows.map((r) => <RecordCard key={r.id} record={r} spec={spec} onEdit={setEditing} onChanged={reload} onError={setError} />)}
      </div>
      {editing && (
        <RecordForm kind={kind} spec={spec} people={info.people} record={editing === 'new' ? null : editing}
          onClose={() => setEditing(null)} onSaved={() => { setEditing(null); reload(); }} />
      )}
    </Page>
  );
};

export default ModulePage;
