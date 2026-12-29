import React, { useState } from 'react';
import Modal from '../common/Modal';
import { osApi } from '../../api/osApi';
import { useOs } from '../../context/OsContext';
import { input, primaryButton, reason } from '../work/shared';
import { label } from './common';

const STATUSES = ['planning', 'active', 'on_hold', 'completed', 'archived'];

const ProjectForm = ({ project, onClose, onSaved }) => {
  const info = useOs();
  const [f, setF] = useState(() => ({
    name: project?.name || '', key: project?.key || '', organisation: project?.organisation || 'OD AI HUB',
    description: project?.description || '', status: project?.status || 'planning', priority: project?.priority || 'medium',
    lead_id: project?.lead_id || '', member_ids: project?.members.map((m) => m.id) || [], start_date: project?.start_date || '',
    due_date: project?.due_date || '', budget: project?.budget ?? '', repo_url: project?.repo_url || '',
  }));
  const [error, setError] = useState('');
  const set = (key) => (e) => setF((prev) => ({ ...prev, [key]: e.target.value }));
  const toggle = (id) => setF((prev) => ({ ...prev, member_ids: prev.member_ids.includes(id) ? prev.member_ids.filter((x) => x !== id) : [...prev.member_ids, id] }));

  const submit = async (e) => {
    e.preventDefault();
    setError('');
    try {
      await osApi.saveProject(project?.id, {
        ...f, lead_id: f.lead_id ? Number(f.lead_id) : null, budget: f.budget === '' ? null : Number(f.budget),
        start_date: f.start_date || null, due_date: f.due_date || null,
      });
      onSaved();
    } catch (err) {
      setError(reason(err));
    }
  };
  const field = (text, control, wide) => (
    <label className={`block ${wide ? 'sm:col-span-2' : ''}`}><span className="block text-xs font-bold text-on-surface-variant mb-1">{text}</span>{control}</label>
  );
  const select = (key, options) => <select className={input} value={f[key]} onChange={set(key)}>{options.map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select>;

  return (
    <Modal isOpen onClose={onClose} title={project ? 'Edit project' : 'New project'} maxWidth="max-w-2xl">
      <form onSubmit={submit} className="space-y-3">
        {error && <div role="alert" className="p-3 rounded-xl bg-error/10 text-error text-sm">{error}</div>}
        <div className="grid gap-3 sm:grid-cols-2">
          {field('Name', <input required className={input} value={f.name} onChange={set('name')} />)}
          {field('Short code (e.g. CIN)', <input required pattern="[A-Za-z][A-Za-z0-9]{1,7}" className={input} value={f.key} onChange={set('key')} />)}
          {field('Organisation', select('organisation', [['OD AI HUB', 'OD AI HUB'], ['Ciinzo', 'Ciinzo']]))}
          {field('Status', select('status', STATUSES.map((s) => [s, label(s)])))}
          {field('Priority', select('priority', ['low', 'medium', 'high'].map((s) => [s, label(s)])))}
          {field('Lead', select('lead_id', [['', 'Nobody'], ...(info?.people || []).map((p) => [p.id, p.username])]))}
          {field('Starts', <input type="date" className={input} value={f.start_date} onChange={set('start_date')} />)}
          {field('Deadline', <input type="date" className={input} value={f.due_date} onChange={set('due_date')} />)}
          {field('Budget (₹)', <input type="number" min="0" className={input} value={f.budget} onChange={set('budget')} />)}
          {field('Code repository link', <input type="url" className={input} value={f.repo_url} onChange={set('repo_url')} />)}
          {field('Description', <textarea rows={3} className={input} value={f.description} onChange={set('description')} />, true)}
        </div>
        <fieldset>
          <legend className="text-xs font-bold text-on-surface-variant mb-1">Team</legend>
          <div className="flex flex-wrap gap-3 text-sm">
            {(info?.people || []).map((p) => (
              <label key={p.id} className="flex items-center gap-1"><input type="checkbox" checked={f.member_ids.includes(p.id)} onChange={() => toggle(p.id)} />{p.username}</label>
            ))}
          </div>
        </fieldset>
        <div className="flex justify-end"><button type="submit" className={primaryButton}>Save</button></div>
      </form>
    </Modal>
  );
};

export default ProjectForm;
