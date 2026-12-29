import React, { useState } from 'react';
import Modal from '../common/Modal';
import { card, input, primaryButton, quietButton, reason } from '../work/shared';
import { Field } from './ui';

// A list of records with an add / edit form; used for brands and campaigns.
const RecordsPanel = ({ noun, records, fields, canManage, describe, save, remove, onChanged }) => {
  const [form, setForm] = useState(null);
  const [error, setError] = useState('');

  const submit = async (e) => {
    e.preventDefault();
    setError('');
    const body = Object.fromEntries(fields.map((f) => {
      const value = form[f.key] ?? '';
      if (value === '') return [f.key, null];
      return [f.key, f.type === 'number' || f.number ? Number(value) : value];
    }));
    try {
      await save(form.id, body);
      setForm(null);
      onChanged();
    } catch (err) {
      setError(reason(err));
    }
  };

  const destroy = async (record) => {
    if (!window.confirm(`Delete "${record.name}"?`)) return;
    try {
      await remove(record.id);
      onChanged();
    } catch (err) {
      window.alert(reason(err));
    }
  };

  return (
    <div className="space-y-3">
      {canManage && <button type="button" className={primaryButton} onClick={() => { setError(''); setForm({}); }}>+ New {noun}</button>}
      {records.length === 0 && <p className="text-sm text-on-surface-variant">No {noun}s yet.</p>}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {records.map((r) => (
          <div key={r.id} className={card}>
            <h3 className="font-headline font-bold text-on-surface">{r.name}</h3>
            <div className="text-sm text-on-surface-variant whitespace-pre-line mt-1">{describe(r)}</div>
            {canManage && (
              <div className="flex gap-2 mt-3">
                <button type="button" className={quietButton} onClick={() => { setError(''); setForm(r); }}>Edit</button>
                <button type="button" className={`${quietButton} text-error`} onClick={() => destroy(r)}>Delete</button>
              </div>
            )}
          </div>
        ))}
      </div>
      {form && (
        <Modal isOpen onClose={() => setForm(null)} title={`${form.id ? 'Edit' : 'New'} ${noun}`}>
          <form onSubmit={submit} className="space-y-3">
            {error && <div role="alert" className="p-3 rounded-xl bg-error/10 text-error text-sm">{error}</div>}
            {fields.map((f) => {
              const props = { className: input, value: form[f.key] ?? '', required: f.required,
                onChange: (e) => setForm((prev) => ({ ...prev, [f.key]: e.target.value })) };
              return (
                <Field key={f.key} label={f.label}>
                  {f.options ? (
                    <select {...props}><option value="">Choose…</option>{f.options.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select>
                  ) : f.rows ? <textarea rows={f.rows} {...props} /> : <input type={f.type || 'text'} {...props} />}
                </Field>
              );
            })}
            <div className="flex justify-end"><button type="submit" className={primaryButton}>Save</button></div>
          </form>
        </Modal>
      )}
    </div>
  );
};

export default RecordsPanel;
