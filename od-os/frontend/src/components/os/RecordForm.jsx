import React, { useState } from 'react';
import Modal from '../common/Modal';
import { osApi } from '../../api/osApi';
import { input, primaryButton, reason } from '../work/shared';
import { useLoad } from './common';

const RecordSelect = ({ kind, value, onChange, required, given }) => {
  const { data } = useLoad(() => (given ? Promise.resolve(given) : osApi.records(kind)), [kind]);
  return (
    <select className={input} value={value} required={required} onChange={onChange}>
      <option value="">Choose…</option>
      {(data || []).map((r) => <option key={r.id} value={r.id}>{r.title}</option>)}
    </select>
  );
};

const FileField = ({ value, onChange, onError }) => {
  const [busy, setBusy] = useState(false);
  const pick = async (e) => {
    const file = e.target.files[0];
    if (!file) return;
    setBusy(true);
    try { onChange(await osApi.upload(file)); } catch (err) { onError(reason(err)); e.target.value = ''; }
    setBusy(false);
  };
  return (
    <div className="text-sm space-y-1">
      {value && <p>{value.name} <button type="button" className="text-error underline" onClick={() => onChange('')}>remove</button></p>}
      <input type="file" onChange={pick} disabled={busy} />
      {busy && <p className="text-on-surface-variant">Uploading…</p>}
    </div>
  );
};

const RecordForm = ({ kind, spec, people, record, options, onClose, onSaved }) => {
  const [values, setValues] = useState(() => ({ ...(record?.data || {}) }));
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const set = (key, v) => setValues((prev) => ({ ...prev, [key]: v }));

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      await (record ? osApi.saveRecord(record.id, values) : osApi.addRecord(kind, values));
      onSaved();
    } catch (err) {
      setError(reason(err));
      setBusy(false);
    }
  };

  const control = (f) => {
    const props = { className: input, value: values[f.key] ?? '', required: f.required, onChange: (e) => set(f.key, e.target.value) };
    if (f.type === 'long') return <textarea rows={3} {...props} />;
    if (f.type === 'select') return <select {...props}><option value="">Choose…</option>{f.options.map((o) => <option key={o}>{o}</option>)}</select>;
    if (f.type === 'person') return <select {...props}><option value="">Nobody</option>{people.map((p) => <option key={p.id} value={p.id}>{p.username}</option>)}</select>;
    if (f.type.startsWith('record:')) return <RecordSelect given={options?.[f.type.slice(7)]} kind={f.type.slice(7)} value={props.value} required={f.required} onChange={props.onChange} />;
    if (f.type === 'people') {
      return (
        <select multiple className={`${input} h-28`} value={(values[f.key] || []).map(String)} onChange={(e) => set(f.key, [...e.target.selectedOptions].map((o) => Number(o.value)))}>
          {people.map((p) => <option key={p.id} value={p.id}>{p.username}</option>)}
        </select>
      );
    }
    if (f.type === 'file') return <FileField value={values[f.key]} onChange={(v) => set(f.key, v)} onError={setError} />;
    const type = { date: 'date', datetime: 'datetime-local', number: 'number', link: 'url' }[f.type] || 'text';
    return <input type={type} step={type === 'number' ? 'any' : undefined} min={type === 'number' ? 0 : undefined} {...props} />;
  };

  return (
    <Modal isOpen onClose={onClose} title={`${record ? 'Edit' : 'New'} — ${spec.label}`}>
      <form onSubmit={submit} className="space-y-3">
        {error && <div role="alert" className="p-3 rounded-xl bg-error/10 text-error text-sm">{error}</div>}
        {spec.fields.filter((f) => !f.manage || spec.can_manage).map((f) => (
          <label key={f.key} className="block">
            <span className="block text-xs font-bold text-on-surface-variant mb-1">{f.label}{f.required ? ' *' : ''}</span>
            {control(f)}
          </label>
        ))}
        <div className="flex justify-end"><button type="submit" className={primaryButton} disabled={busy}>Save</button></div>
      </form>
    </Modal>
  );
};

export default RecordForm;
