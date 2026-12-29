import React, { useCallback, useEffect, useState } from 'react';
import { workApi } from '../../api/workApi';
import { card, input, primaryButton, quietButton, reason } from './shared';

const Pick = ({ label, value, onChange, options, render }) => (
  <select required aria-label={label} value={value} onChange={(e) => onChange(e.target.value)} className={input}>
    <option value="">{label}…</option>
    {options.map((o) => <option key={o.id} value={o.id}>{render ? render(o) : o.name}</option>)}
  </select>
);
const teamName = (t) => `${t.organisation} — ${t.name}`;

const NewPerson = ({ setup, run }) => {
  const empty = { username: '', email: '', password: '', team_id: '', role_id: '' };
  const [form, setForm] = useState(empty);
  const set = (key) => (value) => setForm((f) => ({ ...f, [key]: value }));
  const submit = async (e) => {
    e.preventDefault();
    if (await run(() => workApi.addPerson({ ...form, team_id: Number(form.team_id), role_id: Number(form.role_id) }))) setForm(empty);
  };
  return (
    <form onSubmit={submit} autoComplete="off" className={`${card} grid gap-3 md:grid-cols-3`}>
      <h2 className="font-headline text-lg font-bold md:col-span-3">Add a staff member</h2>
      <input required minLength={2} aria-label="Username" placeholder="Username" value={form.username} onChange={(e) => set('username')(e.target.value)} className={input} />
      <input required type="email" aria-label="Email" placeholder="Email" value={form.email} onChange={(e) => set('email')(e.target.value)} className={input} />
      <input required type="password" autoComplete="new-password" minLength={8} aria-label="Starting password" placeholder="Starting password (8+)" value={form.password} onChange={(e) => set('password')(e.target.value)} className={input} />
      <Pick label="Team" value={form.team_id} onChange={set('team_id')} options={setup.teams} render={teamName} />
      <Pick label="Role" value={form.role_id} onChange={set('role_id')} options={setup.roles} />
      <button type="submit" className={primaryButton}>Create login</button>
    </form>
  );
};

const Person = ({ person, setup, run }) => {
  const [team, setTeam] = useState('');
  const [role, setRole] = useState('');
  const submit = async (e) => {
    e.preventDefault();
    if (await run(() => workApi.setMembership(person.id, { team_id: Number(team), role_id: Number(role) }))) {
      setTeam('');
      setRole('');
    }
  };
  return (
    <li className="py-3 border-t border-outline-variant/20 flex flex-wrap items-center gap-3">
      <div className="min-w-[10rem]">
        <p className="font-semibold">{person.username}{person.is_admin && <span className="ml-2 text-xs text-primary font-bold">ADMIN</span>}</p>
        <p className="text-xs text-on-surface-variant">{person.email}</p>
      </div>
      <div className="flex-grow flex flex-wrap gap-2">
        {person.memberships.map((m) => (
          <span key={m.id} className="text-xs rounded-lg px-2 py-1 bg-primary-container/20 text-primary font-semibold">
            {m.team.name}: {m.role.name}
            <button type="button" aria-label={`Remove ${person.username} from ${m.team.name}`} onClick={() => run(() => workApi.removeMembership(m.id))} className="ml-2 font-bold">×</button>
          </span>
        ))}
        {!person.memberships.length && <span className="text-xs text-on-surface-variant">Not in a team</span>}
      </div>
      <form onSubmit={submit} className="flex flex-wrap gap-2">
        <div><Pick label="Team" value={team} onChange={setTeam} options={setup.teams} render={teamName} /></div>
        <div><Pick label="Role" value={role} onChange={setRole} options={setup.roles} /></div>
        <button type="submit" className={quietButton}>Set role</button>
      </form>
    </li>
  );
};

const RoleCard = ({ role, permissions, run }) => {
  const [name, setName] = useState(role?.name || '');
  const [chosen, setChosen] = useState(role?.permissions || []);
  const toggle = (key) => setChosen((c) => (c.includes(key) ? c.filter((k) => k !== key) : [...c, key]));
  const submit = async (e) => {
    e.preventDefault();
    const body = { name, permissions: chosen };
    if (await run(() => (role ? workApi.updateRole(role.id, body) : workApi.addRole(body))) && !role) {
      setName('');
      setChosen([]);
    }
  };
  return (
    <form onSubmit={submit} className="border border-outline-variant/30 rounded-xl p-3 space-y-2">
      <input required minLength={2} aria-label="Role name" placeholder="New role name, e.g. Developer" value={name} onChange={(e) => setName(e.target.value)} className={input} />
      {Object.entries(permissions).map(([key, label]) => (
        <label key={key} className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={chosen.includes(key)} onChange={() => toggle(key)} />{label}
        </label>
      ))}
      <div className="flex gap-2">
        <button type="submit" className={quietButton}>{role ? 'Save role' : 'Add role'}</button>
        {role && <button type="button" onClick={() => run(() => workApi.deleteRole(role.id))} className={quietButton}>Delete</button>}
      </div>
    </form>
  );
};

const SetupPanel = ({ onError, onChanged }) => {
  const [setup, setSetup] = useState(null);
  const [team, setTeam] = useState({ name: '', organisation: 'Ciinzo' });

  const load = useCallback(async () => {
    try { setSetup(await workApi.setup()); } catch (err) { onError(reason(err)); }
  }, [onError]);

  useEffect(() => { load(); }, [load]);

  const run = async (work) => {
    try {
      await work();
      await load();
      onChanged();
      return true;
    } catch (err) {
      onError(reason(err));
      return false;
    }
  };

  if (!setup) return <p className="text-on-surface-variant">Loading…</p>;

  const addTeam = async (e) => {
    e.preventDefault();
    if (await run(() => workApi.addTeam(team))) setTeam((t) => ({ ...t, name: '' }));
  };

  return (
    <div className="space-y-5">
      <NewPerson setup={setup} run={run} />
      <div className={card}>
        <h2 className="font-headline text-lg font-bold mb-2">People</h2>
        <ul>{setup.people.map((p) => <Person key={p.id} person={p} setup={setup} run={run} />)}</ul>
      </div>
      <div className={card}>
        <h2 className="font-headline text-lg font-bold mb-3">Teams</h2>
        <div className="flex flex-wrap gap-2 mb-3">
          {setup.teams.map((t) => (
            <span key={t.id} className="text-sm rounded-lg px-3 py-1 bg-surface-container-high">
              {teamName(t)}
              <button type="button" aria-label={`Delete team ${t.name}`} onClick={() => window.confirm(`Delete the team "${t.name}"?`) && run(() => workApi.deleteTeam(t.id))} className="ml-2 font-bold">×</button>
            </span>
          ))}
        </div>
        <form onSubmit={addTeam} className="grid gap-2 md:grid-cols-3">
          <input required minLength={2} aria-label="New team name" placeholder="New team name" value={team.name} onChange={(e) => setTeam({ ...team, name: e.target.value })} className={input} />
          <select aria-label="Organisation" value={team.organisation} onChange={(e) => setTeam({ ...team, organisation: e.target.value })} className={input}>
            {setup.organisations.map((o) => <option key={o}>{o}</option>)}
          </select>
          <button type="submit" className={primaryButton}>Add team</button>
        </form>
      </div>
      <div className={card}>
        <h2 className="font-headline text-lg font-bold mb-1">Roles</h2>
        <p className="text-sm text-on-surface-variant mb-3">Everyone can keep their own to-do list and finish tasks given to them. Tick what a role can do on top of that.</p>
        <div className="grid gap-3 md:grid-cols-3">
          {setup.roles.map((r) => <RoleCard key={r.id} role={r} permissions={setup.permissions} run={run} />)}
          <RoleCard permissions={setup.permissions} run={run} />
        </div>
      </div>
    </div>
  );
};

export default SetupPanel;
