import React, { useState, useEffect } from 'react';
import { catalogApi } from '../../../api/catalogApi';
import { hierarchyApi } from '../../../api/hierarchyApi';
import { useLoad, Table, Pager, FormModal, Field, Icon, inputCls, primaryBtn, linkBtn, dangerBtn, PAGE_SIZE } from './shared';

/** view: "institutions" | "districts" (both read-only, derived) | "cities" (master records). */
const LocationsSection = ({ view, institutionId, isAdmin, notify }) => {
  const [search, setSearch] = useState('');
  const [stateId, setStateId] = useState('');
  const [page, setPage] = useState(1);
  const [form, setForm] = useState(null);
  const onError = (m) => notify(m, 'error');
  useEffect(() => setPage(1), [search, stateId, institutionId, view]);

  const [states] = useLoad(() => hierarchyApi.getStates(), [], onError);
  const [loaded, reload] = useLoad(() => {
    const q = search || undefined;
    const request = view === 'institutions'
      ? catalogApi.locations({ search: q, state_id: stateId || undefined, institution_id: institutionId || undefined, skip: (page - 1) * PAGE_SIZE, limit: PAGE_SIZE })
      : view === 'districts'
        ? catalogApi.usedDistricts({ search: q, state_id: stateId || undefined })
        : catalogApi.cities({ search: q });
    return request.then((data) => ({ view, data }));
  }, [view, search, stateId, page, institutionId], onError);
  const data = loaded?.view === view ? loaded.data : null;

  const [districts] = useLoad(
    () => (form?.state_id ? hierarchyApi.getDistricts(form.state_id) : Promise.resolve([])),
    [form?.state_id],
    onError,
  );

  const rows = view === 'institutions' ? data?.items : data;
  const visible = view === 'districts' && data ? data.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE) : rows;
  const total = view === 'institutions' ? data?.total : data?.length;

  const save = async () => {
    const body = { name: form.name, district_id: Number(form.district_id) };
    if (form.id) await catalogApi.updateCity(form.id, body);
    else await catalogApi.createCity(body);
    notify('Saved.', 'success');
    reload();
  };

  const remove = async (c) => {
    if (!window.confirm(`Delete city "${c.name}"?`)) return;
    try {
      await catalogApi.deleteCity(c.id);
      notify('City deleted.', 'success');
      reload();
    } catch (err) {
      notify(err.response?.data?.detail || 'Delete failed', 'error');
    }
  };

  const openEdit = (c) => {
    const state = (states || []).find((s) => s.name === c.state);
    setForm({ ...c, state_id: state?.id || '' });
  };

  return (
    <div>
      <div className="flex flex-wrap items-center gap-3 mb-3">
        <input className={`${inputCls} max-w-sm`} value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search…" />
        {view !== 'cities' && (
          <select className={`${inputCls} max-w-[220px]`} value={stateId} onChange={(e) => setStateId(e.target.value)}>
            <option value="">All States / UTs</option>
            {(states || []).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        )}
        {view === 'cities' && (
          <button type="button" className={`${primaryBtn} ml-auto`} onClick={() => setForm({ name: '', state_id: '', district_id: '' })}>
            <Icon name="add" /> Add City
          </button>
        )}
      </div>

      {view === 'institutions' && (
        <Table
          headers={['Institution', 'City', 'District', 'State']}
          empty="No institutions match."
          rows={visible?.map((r) => (
            <tr key={r.institution_id}>
              <td className="p-3 font-semibold">{r.institution_name}</td>
              <td className="p-3 text-xs">{r.city || <span className="text-on-surface-variant italic">Not set</span>}</td>
              <td className="p-3 text-xs">{r.district}</td>
              <td className="p-3 text-xs">{r.state}</td>
            </tr>
          )) ?? null}
        />
      )}
      {view === 'districts' && (
        <Table
          headers={['District', 'State', 'Cities', 'Institutions']}
          empty="No districts with institutions."
          rows={visible?.map((r) => (
            <tr key={r.district_id}>
              <td className="p-3 font-bold">{r.district}</td>
              <td className="p-3 text-xs">{r.state}</td>
              <td className="p-3 text-xs">{r.cities.join(', ') || '—'}</td>
              <td className="p-3 text-xs font-semibold text-primary">{r.institution_count.toLocaleString()}</td>
            </tr>
          )) ?? null}
        />
      )}
      {view === 'cities' && (
        <Table
          headers={['City', 'District', 'State', 'Institutions', 'Actions']}
          empty="No cities yet. A city appears here as soon as an institution has one."
          rows={visible?.map((c) => (
            <tr key={c.id}>
              <td className="p-3 font-bold">{c.name}</td>
              <td className="p-3 text-xs">{c.district}</td>
              <td className="p-3 text-xs">{c.state}</td>
              <td className="p-3 text-xs">{c.institution_count}</td>
              <td className="p-3">
                <button type="button" className={linkBtn} onClick={() => openEdit(c)}>Edit</button>
                {isAdmin && <button type="button" className={dangerBtn} onClick={() => remove(c)}>Delete</button>}
              </td>
            </tr>
          )) ?? null}
        />
      )}
      {view !== 'cities' && <Pager page={page} total={total} onChange={setPage} />}

      {form && (
        <FormModal title={form.id ? 'Edit City' : 'Add City'} onClose={() => setForm(null)} onSubmit={save}>
          <Field label="City name">
            <input required className={inputCls} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </Field>
          <Field label="State / UT">
            <select required className={inputCls} value={form.state_id} onChange={(e) => setForm({ ...form, state_id: e.target.value, district_id: '' })}>
              <option value="">Select…</option>
              {(states || []).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          </Field>
          <Field label="District">
            <select required className={inputCls} disabled={!form.state_id} value={form.district_id} onChange={(e) => setForm({ ...form, district_id: e.target.value })}>
              <option value="">Select…</option>
              {(districts || []).map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </Field>
        </FormModal>
      )}
    </div>
  );
};

export default LocationsSection;
