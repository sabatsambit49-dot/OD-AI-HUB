import React, { useState } from 'react';
import { adminApi } from '../../api/osExtraApi';
import { card, input, primaryButton, quietButton, reason } from '../../components/work/shared';
import { Page, useLoad } from '../../components/os/common';

const until = (v) => (v ? `until ${new Date(v).toLocaleString()}` : 'no end date');
const stamp = (v) => (v ? new Date(v).toISOString() : null);

const Person = ({ person, data, run }) => {
  const [permission, setPermission] = useState('');
  const [allow, setAllow] = useState(true);
  const [when, setWhen] = useState('');
  return (
    <details className={card}>
      <summary className="font-bold cursor-pointer">{person.username}
        <span className="text-xs font-normal text-on-surface-variant ml-2">{person.two_step ? 'two-step on' : ''} {person.exceptions.length ? `· ${person.exceptions.length} exception(s)` : ''}</span>
      </summary>
      <div className="mt-2 space-y-2 text-sm">
        {person.memberships.map((m) => (
          <div key={m.id} className="flex flex-wrap items-center gap-2">
            <span className="mr-auto">{m.text} · {until(m.expires_at)}</span>
            <input type="datetime-local" aria-label={`End date for ${m.text}`} className={`${input} !w-auto`} onChange={(e) => e.target.value && run(() => adminApi.expiry(m.id, stamp(e.target.value)))} />
            {m.expires_at && <button type="button" className={quietButton} onClick={() => run(() => adminApi.expiry(m.id, null))}>Make permanent</button>}
          </div>
        ))}
        {person.exceptions.map((x) => (
          <div key={x.id} className="flex items-center gap-2">
            <span className="mr-auto">{x.allow ? 'Also allowed' : 'Not allowed'}: {data.permissions[x.permission]} · {until(x.expires_at)}</span>
            <button type="button" className={quietButton} onClick={() => run(() => adminApi.clear(x.id))}>Remove</button>
          </div>
        ))}
        <div className="flex flex-wrap gap-2">
          <select aria-label="Permission" className={`${input} !w-64`} value={permission} onChange={(e) => setPermission(e.target.value)}>
            <option value="">Change one permission…</option>
            {Object.entries(data.permissions).map(([key, text]) => <option key={key} value={key}>{text}</option>)}
          </select>
          <select aria-label="Allow or remove" className={`${input} !w-auto`} value={allow ? 'yes' : 'no'} onChange={(e) => setAllow(e.target.value === 'yes')}>
            <option value="yes">Allow</option><option value="no">Take away</option>
          </select>
          <input type="datetime-local" aria-label="Until" className={`${input} !w-auto`} value={when} onChange={(e) => setWhen(e.target.value)} />
          <button type="button" className={primaryButton} disabled={!permission} onClick={() => run(() => adminApi.except(person.id, { permission, allow, expires_at: stamp(when) }))}>Save</button>
        </div>
      </div>
    </details>
  );
};

const AccessPage = () => {
  const { data, error, setError, reload } = useLoad(adminApi.access, []);
  const outbox = useLoad(adminApi.outbox, []);
  const [email, setEmail] = useState('');
  const [team, setTeam] = useState('');
  const [role, setRole] = useState('');
  const [link, setLink] = useState('');
  const run = async (fn) => {
    setError('');
    try { await fn(); reload(); outbox.reload(); } catch (err) { setError(reason(err)); }
  };
  if (!data) return <Page title="Access" error={error} />;
  const invite = (e) => {
    e.preventDefault();
    run(async () => {
      const out = await adminApi.invite({ email, team_id: Number(team) || null, role_id: Number(role) || null });
      setLink(out.emailed ? `Invitation emailed to ${email}.` : out.link);
      setEmail('');
    });
  };
  const pick = (value, set, rows, text) => (
    <select aria-label={text} className={`${input} !w-auto`} value={value} onChange={(e) => set(e.target.value)}>
      <option value="">{text}</option>{rows.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
    </select>
  );
  return (
    <Page title="Access" error={error}>
      <section className={`${card} space-y-2`}>
        <h2 className="font-headline font-bold">Invite someone</h2>
        <form onSubmit={invite} className="flex flex-wrap gap-2">
          <input type="email" required aria-label="Email" placeholder="Email" className={`${input} !w-64`} value={email} onChange={(e) => setEmail(e.target.value)} />
          {pick(team, setTeam, data.teams, 'Team (optional)')}
          {pick(role, setRole, data.roles, 'Role (optional)')}
          <button type="submit" className={primaryButton}>Invite</button>
        </form>
        {link && <p className="text-sm break-all select-all">{link}</p>}
        <label className="flex gap-2 text-sm"><input type="checkbox" checked={data.invite_only} onChange={(e) => run(() => adminApi.settings(e.target.checked))} />Sign-up by invitation only</label>
        {!data.email && <p className="text-sm text-on-surface-variant">No mail server is set up. Copy invitation and reset links from here and send them yourself.</p>}
      </section>
      {outbox.data?.length > 0 && (
        <details className={card}>
          <summary className="font-bold cursor-pointer">Messages waiting to be sent ({outbox.data.length})</summary>
          {outbox.data.map((m, n) => <p key={n} className="text-sm mt-2 whitespace-pre-line break-all"><b>{m.to}</b> — {m.subject}{'\n'}{m.body}</p>)}
        </details>
      )}
      <h2 className="font-headline font-bold">Temporary roles and individual permissions</h2>
      {data.people.map((p) => <Person key={p.id} person={p} data={data} run={run} />)}
    </Page>
  );
};

export default AccessPage;
