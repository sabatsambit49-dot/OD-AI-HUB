import React, { useState } from 'react';
import { dp } from '../../api/dailyPlanApi';
import { Field, FormModal, inputCls, linkBtn, Table } from '../management/catalog/shared';
import Modal from '../common/Modal';
import TaskHistory from './TaskHistory';
import { Badge, card, inZone, softBtn, useLive } from './common';

const LISTS = [
  ['responsibilities', 'Responsibilities'], ['allowed_task_types', 'Allowed task types'], ['typical_tasks', 'Typical tasks'],
  ['tools', 'Tools used'], ['done_rules', 'Completion rules'], ['not_this_role', 'Tasks that do not belong to this role'],
];
const num = (v) => (v === '' || v === null ? null : Number(v));

const PersonForm = ({ person, teams, roles, accounts, isOwner, onClose, onSaved }) => {
  const [f, setF] = useState(person
    ? { name: person.name, phone: person.phone || '', team_id: person.team_id || '', role_id: person.role_id || '', daily_capacity_hours: person.daily_capacity_hours || '', access_level: person.access_level, active: person.active, notify_email: person.notify_email }
    : { user_id: '', name: '', phone: '', team_id: '', role_id: '', daily_capacity_hours: '', access_level: 'member' });
  const set = (k) => (e) => setF((o) => ({ ...o, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value }));
  const submit = async () => {
    const body = { ...f, phone: f.phone || null, team_id: num(f.team_id), role_id: num(f.role_id), daily_capacity_hours: num(f.daily_capacity_hours) };
    if (person) await dp.patch(`/people/${person.id}`, body);
    else await dp.post('/people', { ...body, user_id: Number(f.user_id) });
    onSaved('Team member saved');
  };
  return (
    <FormModal title={person ? `Edit ${person.name}` : 'Add team member'} onClose={onClose} onSubmit={submit}>
      {!person && (
        <Field label="Login account (approved accounts only)">
          <select required className={inputCls} value={f.user_id}
            onChange={(e) => setF((o) => ({ ...o, user_id: e.target.value, name: o.name || accounts.find((a) => String(a.id) === e.target.value)?.username || '' }))}>
            <option value="">{accounts.length ? 'Choose an account' : 'No unlinked accounts: ask them to register, then approve them under Users'}</option>
            {accounts.map((a) => <option key={a.id} value={a.id}>{a.username}</option>)}
          </select>
        </Field>
      )}
      <Field label="Name"><input required className={inputCls} value={f.name} onChange={set('name')} /></Field>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Team"><select className={inputCls} value={f.team_id} onChange={set('team_id')} required={!isOwner}><option value="">None</option>{teams.filter((t) => isOwner || t.can_manage).map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select></Field>
        <Field label="Job role"><select className={inputCls} value={f.role_id} onChange={set('role_id')}><option value="">None</option>{roles.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}</select></Field>
        <Field label="Access"><select className={inputCls} value={f.access_level} onChange={set('access_level')}><option value="member">Team member</option><option value="lead">Team lead</option>{isOwner && <option value="manager">Manager</option>}</select></Field>
        <Field label="Hours a day (empty = role default)"><input type="number" min="0.5" max="24" step="0.5" className={inputCls} value={f.daily_capacity_hours} onChange={set('daily_capacity_hours')} /></Field>
      </div>
      <Field label="Phone (optional)"><input className={inputCls} value={f.phone} onChange={set('phone')} /></Field>
      {person && (
        <div className="flex gap-4 text-sm">
          <label className="flex gap-2"><input type="checkbox" checked={f.active} onChange={set('active')} />Active</label>
          <label className="flex gap-2"><input type="checkbox" checked={f.notify_email} onChange={set('notify_email')} />E-mail notices</label>
        </div>
      )}
    </FormModal>
  );
};

const TeamForm = ({ team, people, isOwner, onClose, onSaved }) => {
  const [f, setF] = useState({ name: team?.name || '', manager_person_id: team?.manager_person_id || '', lead_person_id: team?.lead_person_id || '', lead_can_plan: team?.lead_can_plan || false, active: team?.active ?? true });
  const set = (k) => (e) => setF((o) => ({ ...o, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value }));
  const submit = async () => {
    const body = { name: f.name, lead_person_id: num(f.lead_person_id), lead_can_plan: f.lead_can_plan };
    if (isOwner) body.manager_person_id = num(f.manager_person_id);
    if (isOwner && team) body.active = f.active;
    if (team) await dp.patch(`/teams/${team.id}`, body);
    else await dp.post('/teams', body);
    onSaved('Team saved');
  };
  return (
    <FormModal title={team ? `Edit ${team.name}` : 'Create team'} onClose={onClose} onSubmit={submit}>
      <Field label="Team name"><input required className={inputCls} value={f.name} onChange={set('name')} /></Field>
      {isOwner && <Field label="Manager (a person with manager access)"><select className={inputCls} value={f.manager_person_id} onChange={set('manager_person_id')}><option value="">Owner only</option>{people.filter((p) => p.access_level === 'manager').map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></Field>}
      {team && <Field label="Team lead (a member of this team)"><select className={inputCls} value={f.lead_person_id} onChange={set('lead_person_id')}><option value="">None</option>{people.filter((p) => p.team_id === team.id).map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></Field>}
      <label className="flex gap-2 text-sm"><input type="checkbox" checked={f.lead_can_plan} onChange={set('lead_can_plan')} />The team lead may write notes and approve plans</label>
      {isOwner && team && <label className="flex gap-2 text-sm"><input type="checkbox" checked={f.active} onChange={set('active')} />Team is active</label>}
    </FormModal>
  );
};

const RoleForm = ({ role, onClose, onSaved }) => {
  const [name, setName] = useState(role?.name || '');
  const [hours, setHours] = useState(role?.profile?.default_daily_hours || 7);
  const [lists, setLists] = useState(() => Object.fromEntries(LISTS.map(([k]) => [k, (role?.profile?.[k] || []).join('\n')])));
  const [created, setCreated] = useState(null);
  const submit = async () => {
    let id = role?.id || created;
    if (!id) { id = (await dp.post('/roles', { name })).id; setCreated(id); }
    else if (role && name !== role.name) await dp.patch(`/roles/${id}`, { name });
    await dp.put(`/roles/${id}/profile`, { ...Object.fromEntries(LISTS.map(([k]) => [k, lists[k].split('\n')])), default_daily_hours: Number(hours) });
    onSaved('Role profile saved');
  };
  return (
    <FormModal title={role ? `Role profile: ${role.name}` : 'Create role'} onClose={onClose} onSubmit={submit}>
      <Field label="Role name"><input required className={inputCls} value={name} onChange={(e) => setName(e.target.value)} /></Field>
      {LISTS.map(([k, label]) => (
        <Field key={k} label={`${label} (one per line)`}><textarea rows={2} className={inputCls} value={lists[k]} onChange={(e) => setLists((o) => ({ ...o, [k]: e.target.value }))} /></Field>
      ))}
      <Field label="Default working hours a day"><input type="number" min="0.5" max="24" step="0.5" required className={inputCls} value={hours} onChange={(e) => setHours(e.target.value)} /></Field>
    </FormModal>
  );
};

const PersonHistory = ({ person, zone, onClose, notify }) => {
  const [data] = useLive(() => dp.get(`/people/${person.id}/tasks`), [person.id], (m) => notify(m, 'error'), 0);
  const [open, setOpen] = useState(null);
  return (
    <Modal isOpen onClose={onClose} title={`Task history: ${person.name}`} maxWidth="max-w-2xl">
      {!data ? <p className="text-sm">Loading…</p> : data.items.length === 0 ? <p className="text-sm">No published tasks yet.</p> : (
        <>
          <p className="text-xs text-on-surface-variant mb-2">{data.total} task(s){data.total > data.items.length && `, newest ${data.items.length} shown`}</p>
          <ul className="divide-y divide-outline-variant/30">
            {data.items.map((t) => (
              <li key={t.id} className="py-2 space-y-1 text-sm">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge label={t.state === 'removed' ? 'Removed' : t.status_label} />
                  <b>{t.title}</b>
                </div>
                <p className="text-xs text-on-surface-variant">Plan {t.plan_date} · {t.estimate_h} h · due {inZone(t.due_at, zone)}{t.carry_count > 0 && ` · carried ${t.carry_count}×`}</p>
                <button type="button" className={linkBtn} onClick={() => setOpen(open === t.id ? null : t.id)}>{open === t.id ? 'Hide updates' : 'Updates'}</button>
                {open === t.id && <TaskHistory taskId={t.id} zone={zone} version={t.last_update} />}
              </li>
            ))}
          </ul>
        </>
      )}
    </Modal>
  );
};

const TeamTab = ({ me, onChanged, notify }) => {
  const fail = (m) => notify(m, 'error');
  const isOwner = me.level === 'owner';
  const canEdit = isOwner || me.level === 'manager';
  const [teams, reloadTeams] = useLive(() => dp.get('/teams'), [], fail, 0);
  const [people, reloadPeople] = useLive(() => dp.get('/people'), [], fail, 0);
  const [roles, reloadRoles] = useLive(() => dp.get('/roles'), [], fail, 0);
  const [accounts, reloadAccounts] = useLive(() => (canEdit ? dp.get('/accounts') : Promise.resolve([])), [canEdit], fail, 0);
  const [form, setForm] = useState(null);
  const [historyOf, setHistoryOf] = useState(null);
  const [suggest, setSuggest] = useState(null);
  const [text, setText] = useState('');
  const saved = (m) => { notify(m); reloadTeams(); reloadPeople(); reloadRoles(); reloadAccounts(); onChanged(); };
  const teamName = (id) => teams?.find((t) => t.id === id)?.name || '—';
  const personName = (id) => people?.find((p) => p.id === id)?.name || '—';
  const close = () => { setForm(null); reloadRoles(); };

  return (
    <div className="space-y-6">
      <section className="space-y-2">
        <div className="flex justify-between items-center"><h3 className="font-headline font-bold text-lg">Team members</h3>
          {canEdit && <button type="button" className={softBtn} onClick={() => setForm({ kind: 'person' })}>Add member</button>}</div>
        <Table headers={['Name', 'Role', 'Team', 'Access', 'Hours', 'Status', '']} empty="No team members yet." rows={people && people.map((p) => (
          <tr key={p.id}>
            <td className="p-3 font-semibold">{p.name}{p.username && <span className="block text-xs font-normal text-on-surface-variant">{p.username}</span>}</td>
            <td className="p-3">{p.role_name || '—'}</td><td className="p-3">{teamName(p.team_id)}</td>
            <td className="p-3 capitalize">{p.access_level}</td><td className="p-3">{p.capacity}</td>
            <td className="p-3">{p.eligible ? 'Active' : 'Inactive'}</td>
            <td className="p-3 whitespace-nowrap">
              <button type="button" className={linkBtn} onClick={() => setHistoryOf(p)}>History</button>
              {p.user_id !== undefined && canEdit && <button type="button" className={linkBtn} onClick={() => setForm({ kind: 'person', item: p })}>Edit</button>}
            </td>
          </tr>))} />
      </section>

      <section className="space-y-2">
        <div className="flex justify-between items-center"><h3 className="font-headline font-bold text-lg">Teams</h3>
          {isOwner && <button type="button" className={softBtn} onClick={() => setForm({ kind: 'team' })}>Create team</button>}</div>
        <Table headers={['Team', 'Manager', 'Lead', 'Lead can plan', '']} empty="No teams yet." rows={teams && teams.map((t) => (
          <tr key={t.id}>
            <td className="p-3 font-semibold">{t.name}{!t.active && <span className="text-xs font-normal text-on-surface-variant"> (inactive)</span>}</td><td className="p-3">{personName(t.manager_person_id)}</td>
            <td className="p-3">{personName(t.lead_person_id)}</td><td className="p-3">{t.lead_can_plan ? 'Yes' : 'No'}</td>
            <td className="p-3">{t.can_manage && <button type="button" className={linkBtn} onClick={() => setForm({ kind: 'team', item: t })}>Edit</button>}</td>
          </tr>))} />
      </section>

      <section className="space-y-2">
        <div className="flex justify-between items-center"><h3 className="font-headline font-bold text-lg">Job roles and profiles</h3>
          {canEdit && <button type="button" className={softBtn} onClick={() => setForm({ kind: 'role' })}>Create role</button>}</div>
        {roles && roles.length === 0 && <p className={`${card} text-sm text-on-surface-variant`}>No roles yet. Create the roles your team actually has; the AI planner reads these profiles.</p>}
        <div className="grid md:grid-cols-2 gap-3">
          {(roles || []).map((r) => (
            <div key={r.id} className={`${card} text-sm space-y-1`}>
              <div className="flex justify-between"><b>{r.name}</b>
                {r.can_edit ? <button type="button" className={linkBtn} onClick={() => setForm({ kind: 'role', item: r })}>Edit profile</button>
                  : <button type="button" className={linkBtn} onClick={() => setSuggest(r)}>Suggest a change</button>}</div>
              {r.profile ? (
                <p className="text-xs text-on-surface-variant">{r.profile.responsibilities.join('; ') || 'No responsibilities written'} · {r.profile.default_daily_hours} h a day · version {r.profile.version}</p>
              ) : <p className="text-xs text-amber-700">No profile yet: the planner will skip people with this role.</p>}
            </div>
          ))}
        </div>
      </section>

      {historyOf && <PersonHistory person={historyOf} zone={me.timezone} onClose={() => setHistoryOf(null)} notify={notify} />}
      {form?.kind === 'person' && teams && roles && <PersonForm person={form.item} teams={teams} roles={roles} accounts={accounts || []} isOwner={isOwner} onClose={close} onSaved={saved} />}
      {form?.kind === 'team' && <TeamForm team={form.item} people={people || []} isOwner={isOwner} onClose={close} onSaved={saved} />}
      {form?.kind === 'role' && <RoleForm role={form.item} onClose={close} onSaved={saved} />}
      {suggest && (
        <FormModal title={`Suggest a change: ${suggest.name}`} submitLabel="Send" onClose={() => setSuggest(null)}
          onSubmit={async () => { await dp.post(`/roles/${suggest.id}/suggest`, { message: text }); setText(''); notify('Suggestion sent'); }}>
          <Field label="Suggestion"><textarea required rows={3} className={inputCls} value={text} onChange={(e) => setText(e.target.value)} /></Field>
        </FormModal>
      )}
    </div>
  );
};

export default TeamTab;
