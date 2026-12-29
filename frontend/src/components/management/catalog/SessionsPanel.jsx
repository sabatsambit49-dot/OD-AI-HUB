import React, { useState } from 'react';
import { catalogApi } from '../../../api/catalogApi';
import { useLoad, FormModal, Field, Icon, inputCls, primaryBtn, linkBtn, dangerBtn } from './shared';

/** The central list of academic years. Clicking one filters the intake records below. */
const SessionsPanel = ({ selectedId, onSelect, isAdmin, notify, onChanged }) => {
  const [form, setForm] = useState(null);
  const [sessions, reload] = useLoad(() => catalogApi.sessions(), [], (m) => notify(m, 'error'));

  const changed = () => { reload(); onChanged?.(); };

  const save = async () => {
    const body = { label: form.label.trim(), is_current: Boolean(form.is_current) };
    if (form.id) await catalogApi.updateSession(form.id, body);
    else await catalogApi.createSession(body);
    notify('Saved.', 'success');
    changed();
  };

  const remove = async (s) => {
    if (!window.confirm(`Delete academic year ${s.label}?`)) return;
    try {
      await catalogApi.deleteSession(s.id);
      notify('Academic year deleted.', 'success');
      if (String(selectedId) === String(s.id)) onSelect('');
      changed();
    } catch (err) {
      notify(err.response?.data?.detail || 'Delete failed', 'error');
    }
  };

  return (
    <div className="mb-5 bg-surface-container-low/60 border border-outline-variant/30 rounded-2xl p-4">
      <div className="flex items-center justify-between mb-3">
        <h3 className="font-headline font-bold">Academic Years</h3>
        <button type="button" className={primaryBtn} onClick={() => setForm({ label: '' })}><Icon name="add" /> Add Academic Year</button>
      </div>
      <div className="flex flex-wrap gap-2">
        {(sessions || []).map((s) => (
          <div key={s.id} className={`rounded-xl border px-3 py-2 bg-surface-container-lowest ${String(selectedId) === String(s.id) ? 'border-primary ring-1 ring-primary' : 'border-outline-variant/30'}`}>
            <button type="button" className="font-mono font-bold text-sm" onClick={() => onSelect(String(selectedId) === String(s.id) ? '' : String(s.id))}>
              {s.label}
            </button>
            {s.is_current && <span className="ml-2 text-[10px] font-label font-bold uppercase text-emerald-700">Current</span>}
            <div className="text-[11px] text-on-surface-variant">{s.usage.toLocaleString()} linked record(s)</div>
            <button type="button" className={linkBtn} onClick={() => setForm({ ...s })}>Edit</button>
            {isAdmin && !s.is_current && <button type="button" className={dangerBtn} onClick={() => remove(s)}>Delete</button>}
          </div>
        ))}
      </div>

      {form && (
        <FormModal title={form.id ? 'Edit Academic Year' : 'Add Academic Year'} onClose={() => setForm(null)} onSubmit={save}>
          <Field label="Academic year (YYYY-YY)">
            <input required pattern="\d{4}-\d{2}" className={inputCls} value={form.label} onChange={(e) => setForm({ ...form, label: e.target.value })} placeholder="2027-28" />
          </Field>
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={Boolean(form.is_current)} onChange={(e) => setForm({ ...form, is_current: e.target.checked })} />
            This is the current academic year
          </label>
        </FormModal>
      )}
    </div>
  );
};

export default SessionsPanel;
