import React, { useState } from 'react';
import { catalogApi } from '../../../api/catalogApi';
import { hierarchyApi } from '../../../api/hierarchyApi';
import { useLoad, Table, FormModal, Field, Icon, inputCls, primaryBtn, linkBtn, dangerBtn } from './shared';

/** Institution -> Course -> Branches. Only that combination's branches are ever listed. */
const BranchesSection = ({ institutionId, linkId, onSelectLink, isAdmin, notify }) => {
  const [form, setForm] = useState(null);
  const onError = (m) => notify(m, 'error');

  const [links] = useLoad(
    () => (institutionId ? catalogApi.links({ institution_id: institutionId, limit: 200 }) : Promise.resolve({ items: [] })),
    [institutionId],
    onError,
  );
  const courses = (links?.items || []).filter((l) => String(l.institution_id) === String(institutionId));
  const link = courses.find((l) => String(l.id) === String(linkId));

  const [loaded, reload] = useLoad(
    () => (linkId ? catalogApi.branches(linkId).then((items) => ({ linkId, items })) : Promise.resolve(null)),
    [linkId],
    onError,
  );
  const branches = loaded && String(loaded.linkId) === String(linkId) ? loaded.items : null;

  if (!institutionId) {
    return <p className="p-8 text-center text-on-surface-variant">Choose an institution above to manage its branches.</p>;
  }

  const save = async () => {
    if (form.id) await hierarchyApi.updateBranch(form.id, { name: form.name });
    else await catalogApi.createBranch(linkId, form.name);
    notify('Saved.', 'success');
    reload();
  };

  const remove = async (b) => {
    if (!window.confirm(`Delete branch "${b.name}"? Its intake records and syllabi are deleted too.`)) return;
    try {
      await hierarchyApi.deleteBranch(b.id);
      notify('Branch deleted.', 'success');
      reload();
    } catch (err) {
      notify(err.response?.data?.detail || 'Delete failed', 'error');
    }
  };

  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-3 mb-3">
        <Field label="Course">
          <select className={`${inputCls} min-w-[280px]`} value={link ? linkId : ''} onChange={(e) => onSelectLink(e.target.value)}>
            <option value="">{links && !courses.length ? 'No courses — add them under College Courses' : 'Select course…'}</option>
            {courses.map((l) => <option key={l.id} value={l.id}>{l.course_name} ({l.level})</option>)}
          </select>
        </Field>
        <button type="button" disabled={!link} className={primaryBtn} onClick={() => setForm({ name: '' })}>
          <Icon name="add" /> Add Branch
        </button>
      </div>

      {link && (
        <Table
          headers={['Institution', 'Course', 'Branch / Specialization', 'Intake records', 'Actions']}
          empty="No branches for this course yet."
          rows={branches && branches.map((b) => (
            <tr key={b.id}>
              <td className="p-3 text-xs font-semibold">{link.institution_name}</td>
              <td className="p-3 text-xs">{link.course_name}</td>
              <td className="p-3 font-bold">{b.name}</td>
              <td className="p-3 text-xs">{b.intake_count}</td>
              <td className="p-3 whitespace-nowrap">
                <button type="button" className={linkBtn} onClick={() => setForm({ ...b })}>Edit</button>
                {isAdmin && <button type="button" className={dangerBtn} onClick={() => remove(b)}>Delete</button>}
              </td>
            </tr>
          ))}
        />
      )}

      {form && (
        <FormModal title={form.id ? 'Edit Branch' : `Add Branch to ${link?.course_name}`} onClose={() => setForm(null)} onSubmit={save}>
          <Field label="Branch name">
            <input required autoFocus className={inputCls} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g. Physics" />
          </Field>
        </FormModal>
      )}
    </div>
  );
};

export default BranchesSection;
