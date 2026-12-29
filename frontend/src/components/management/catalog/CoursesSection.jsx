import React, { useState, useEffect } from 'react';
import { catalogApi } from '../../../api/catalogApi';
import InstitutionSelector from '../../common/InstitutionSelector';
import { useLoad, Table, Pager, FormModal, Field, Icon, inputCls, primaryBtn, linkBtn, dangerBtn, LEVELS, PAGE_SIZE } from './shared';

const LevelSelect = ({ value, onChange }) => (
  <select className={inputCls} value={value || 'UG'} onChange={(e) => onChange(e.target.value)}>
    {value && !LEVELS.includes(value) && <option value={value}>{value}</option>}
    {LEVELS.map((l) => <option key={l}>{l}</option>)}
  </select>
);

/** view="institution": courses per institution. view="master": the unique course list. */
const CoursesSection = ({ view, institutionId, isAdmin, notify, onOpenBranches, onShowOfferings }) => {
  const isMaster = view === 'master';
  const [search, setSearch] = useState('');
  const [page, setPage] = useState(1);
  const [courseFilter, setCourseFilter] = useState(null);
  const [form, setForm] = useState(null);
  useEffect(() => setPage(1), [search, institutionId, view, courseFilter]);

  const params = { search: search || undefined, skip: (page - 1) * PAGE_SIZE, limit: PAGE_SIZE, institution_id: institutionId || undefined };
  const [data, reload] = useLoad(
    () => (isMaster ? catalogApi.courses(params) : catalogApi.links({ ...params, course_id: courseFilter?.id })),
    [view, search, page, institutionId, courseFilter],
    (m) => notify(m, 'error'),
  );
  // Only render rows that belong to the current view (avoids a flash of the other list's shape).
  const items = data?.items?.filter((r) => (isMaster ? r.name !== undefined : r.course_name !== undefined)) ?? null;

  const done = (message) => { notify(message, 'success'); reload(); };
  const set = (patch) => setForm((f) => ({ ...f, ...patch }));

  const remove = async (question, action, message) => {
    if (!window.confirm(question)) return;
    try {
      await action();
      done(message);
    } catch (err) {
      notify(err.response?.data?.detail || 'Delete failed', 'error');
    }
  };

  const submit = async () => {
    if (form.kind === 'course') {
      const body = { name: form.name, level: form.level || null, department: form.department || null };
      if (form.id) await catalogApi.updateCourse(form.id, body);
      else await catalogApi.createCourse(body);
    } else if (form.kind === 'link') {
      if (form.id) {
        await catalogApi.updateLink(form.id, { level: form.level || 'UG', department: form.department || null });
      } else {
        if (!form.institution_id) throw { response: { data: { detail: 'Choose an institution.' } } };
        await catalogApi.createLink({
          institution_id: Number(form.institution_id),
          course_id: form.course_id || null,
          name: form.name || null,
          level: form.level || null,
          department: form.department || null,
        });
      }
    }
    done('Saved.');
  };

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
        <input className={`${inputCls} max-w-sm`} value={search} onChange={(e) => setSearch(e.target.value)} placeholder={isMaster ? 'Search course or department…' : 'Search course or institution…'} />
        {courseFilter && !isMaster && (
          <button type="button" className={linkBtn} onClick={() => setCourseFilter(null)}>Showing “{courseFilter.name}” only — clear ✕</button>
        )}
        <button
          type="button"
          className={primaryBtn}
          onClick={() => setForm(isMaster ? { kind: 'course', level: 'UG' } : { kind: 'link', level: 'UG', institution_id: institutionId || '' })}
        >
          <Icon name="add" /> {isMaster ? 'Add Course' : 'Add Course to Institution'}
        </button>
      </div>

      {isMaster ? (
        <Table
          headers={['Course', 'Level', 'Department', 'Institutions', 'Actions']}
          empty="No courses found."
          rows={items && items.map((c) => (
            <tr key={c.id}>
              <td className="p-3 font-bold">{c.name}</td>
              <td className="p-3 text-xs">{c.level || '—'}</td>
              <td className="p-3 text-xs">{c.department || '—'}</td>
              <td className="p-3 text-xs">
                <button type="button" className={linkBtn} onClick={() => { setCourseFilter(c); onShowOfferings(); }}>{c.institution_count.toLocaleString()} view</button>
              </td>
              <td className="p-3 whitespace-nowrap">
                <button type="button" className={linkBtn} onClick={() => setForm({ kind: 'link', course_id: c.id, name: c.name, level: c.level || 'UG', department: c.department, institution_id: institutionId || '' })}>Add to institution</button>
                <button type="button" className={linkBtn} onClick={() => setForm({ kind: 'course', ...c })}>Edit</button>
                {isAdmin && <button type="button" className={dangerBtn} onClick={() => remove(`Delete the course "${c.name}"?`, () => catalogApi.deleteCourse(c.id), 'Course deleted.')}>Delete</button>}
              </td>
            </tr>
          ))}
        />
      ) : (
        <Table
          headers={['Institution', 'Course', 'Level / Department', 'Academic Years', 'Branches', 'Actions']}
          empty={institutionId ? 'This institution has no courses yet.' : 'No courses found.'}
          rows={items && items.map((l) => (
            <tr key={l.id}>
              <td className="p-3 text-xs font-semibold">{l.institution_name}</td>
              <td className="p-3 font-bold">{l.course_name}</td>
              <td className="p-3 text-xs">{[l.level, l.department].filter(Boolean).join(' • ') || '—'}</td>
              <td className="p-3 text-xs font-mono">{l.academic_years.join(', ') || '—'}</td>
              <td className="p-3 text-xs">
                <button type="button" className={linkBtn} onClick={() => onOpenBranches(l)}>{l.branch_count} manage</button>
              </td>
              <td className="p-3 whitespace-nowrap">
                <button type="button" className={linkBtn} onClick={() => setForm({ kind: 'link', ...l, name: l.course_name })}>Edit</button>
                {isAdmin && <button type="button" className={dangerBtn} onClick={() => remove(`Remove "${l.course_name}" from ${l.institution_name}? Its program records, branches, intakes and syllabi for this institution are deleted.`, () => catalogApi.deleteLink(l.id), 'Course removed from institution.')}>Remove</button>}
              </td>
            </tr>
          ))}
        />
      )}
      <Pager page={page} total={data?.total} onChange={setPage} />

      {form && (
        <FormModal
          title={form.kind === 'course' ? (form.id ? 'Edit Course' : 'Add Course') : form.id ? `Edit: ${form.name}` : 'Add Course to Institution'}
          onClose={() => setForm(null)}
          onSubmit={submit}
        >
          {form.kind === 'link' && !form.id && (
            <Field label="Institution">
              <InstitutionSelector value={form.institution_id} onChange={(id) => set({ institution_id: id || '' })} />
            </Field>
          )}
          {(form.kind === 'course' || (!form.id && !form.course_id)) && (
            <Field label="Course name">
              <input required className={inputCls} value={form.name || ''} onChange={(e) => set({ name: e.target.value })} placeholder="e.g. B.Sc" />
            </Field>
          )}
          {form.course_id && !form.id && <p className="text-sm">Course: <strong>{form.name}</strong></p>}
          {form.kind === 'course' && form.id && <p className="text-xs text-on-surface-variant">Renaming updates every institution that offers this course.</p>}
          <Field label="Level"><LevelSelect value={form.level} onChange={(level) => set({ level })} /></Field>
          <Field label="Department / Stream">
            <input className={inputCls} value={form.department || ''} onChange={(e) => set({ department: e.target.value })} />
          </Field>
        </FormModal>
      )}
    </div>
  );
};

export default CoursesSection;
