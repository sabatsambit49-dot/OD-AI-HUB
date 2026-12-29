import React, { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { accountApi } from '../../api/osExtraApi';
import { useAuth } from '../../context/AuthContext';
import { card, input, primaryButton, quietButton, reason } from '../../components/work/shared';
import { Page, useLoad } from '../../components/os/common';

// A link from an email: reset a password, confirm an address or accept an invitation.
const LinkForm = ({ action, token }) => {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const title = { reset: 'Choose a new password', verify: 'Confirm your email', invite: 'Create your account' }[action];
  const submit = async (e) => {
    e.preventDefault();
    setError('');
    try {
      const out = await (action === 'reset' ? accountApi.reset(token, password)
        : action === 'verify' ? accountApi.verify(token) : accountApi.accept({ token, username, password }));
      setMessage(out.message);
    } catch (err) { setError(reason(err)); }
  };
  if (!title) return <Page title="Account" error="That link isn't recognised." />;
  return (
    <Page title={title} error={error}>
      {message ? <p>{message} <Link to="/" className="text-primary underline">Go to the home page</Link></p> : (
        <form onSubmit={submit} className={`${card} space-y-3 max-w-sm`}>
          {action === 'invite' && <input className={input} aria-label="Username" placeholder="Username" required minLength={3} value={username} onChange={(e) => setUsername(e.target.value)} />}
          {action !== 'verify' && <input className={input} type="password" autoComplete="new-password" aria-label="New password" placeholder="New password (8 or more characters)" required minLength={8} maxLength={72} value={password} onChange={(e) => setPassword(e.target.value)} />}
          <button type="submit" className={primaryButton}>Continue</button>
        </form>
      )}
    </Page>
  );
};

const Settings = () => {
  const { data, error, setError, reload } = useLoad(accountApi.me, []);
  const [password, setPassword] = useState('');
  const [code, setCode] = useState('');
  const [setup, setSetup] = useState(null);
  const run = async (fn) => {
    setError('');
    try { await fn(); reload(); } catch (err) { setError(reason(err)); }
  };
  if (!data) return <Page title="Account security" error={error} />;
  return (
    <Page title="Account security" error={error}>
      <section className={`${card} space-y-2 max-w-xl`}>
        <h2 className="font-headline font-bold">Two-step sign-in — {data.two_step ? 'on' : 'off'}</h2>
        <p className="text-sm">Signing in also asks for a code from an authenticator app on your phone.</p>
        <input className={input} type="password" aria-label="Your password" placeholder="Your password" value={password} onChange={(e) => setPassword(e.target.value)} />
        {setup && (
          <>
            <p className="text-sm">In your authenticator app choose “Enter a setup key” and type this key:</p>
            <p className="font-mono text-sm break-all select-all">{setup.secret.match(/.{1,4}/g).join(' ')}</p>
          </>
        )}
        {(setup || data.two_step) && <input className={input} inputMode="numeric" aria-label="6-digit code" placeholder="6-digit code" value={code} onChange={(e) => setCode(e.target.value)} />}
        <div className="flex gap-2">
          {!data.two_step && !setup && <button type="button" className={primaryButton} onClick={() => run(async () => setSetup(await accountApi.twoStep('start', { password })))}>Set up</button>}
          {!data.two_step && setup && <button type="button" className={primaryButton} onClick={() => run(async () => { await accountApi.twoStep('confirm', { password, code }); setSetup(null); setCode(''); setPassword(''); })}>Turn on</button>}
          {data.two_step && <button type="button" className={quietButton} onClick={() => run(async () => { await accountApi.twoStep('off', { password, code }); setCode(''); setPassword(''); })}>Turn off</button>}
        </div>
      </section>
      <section className={`${card} space-y-2 max-w-xl`}>
        <h2 className="font-headline font-bold">Email</h2>
        <p className="text-sm">{data.email} {data.email_verified ? '(confirmed)' : ''}</p>
        <label className="flex gap-2 text-sm"><input type="checkbox" checked={data.email_alerts} onChange={(e) => run(() => accountApi.alerts(e.target.checked))} />Also email my notifications</label>
        {!data.email_configured && <p className="text-sm text-on-surface-variant">No mail server is set up yet, so nothing is emailed.</p>}
      </section>
    </Page>
  );
};

const AccountPage = () => {
  const { user } = useAuth();
  const [params] = useSearchParams();
  if (params.get('token')) return <LinkForm action={params.get('do')} token={params.get('token')} />;
  return user ? <Settings /> : <Page title="Account" error="Sign in to open this page." />;
};

export default AccountPage;
