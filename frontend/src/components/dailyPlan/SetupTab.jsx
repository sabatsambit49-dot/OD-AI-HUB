import React, { useState } from 'react';
import { dp } from '../../api/dailyPlanApi';
import { apiErrorMessage } from '../../api/bulkApi';
import { card, Empty, softBtn, useLive } from './common';

const SetupTab = ({ notify }) => {
  const [data, reload] = useLive(() => dp.get('/integration'), [], (m) => notify(m, 'error'));
  const [busy, setBusy] = useState(false);
  if (!data) return <Empty>Loading…</Empty>;
  const run = async () => {
    setBusy(true);
    try {
      const r = await dp.post('/integration/run', {}, { timeout: 120000 });
      notify(`${r.pulled} status pulled, ${r.resent} re-sent, ${r.jobs_done} job(s) done`);
      reload();
    } catch (err) { notify(apiErrorMessage(err, 'Run failed'), 'error'); } finally { setBusy(false); }
  };
  const rows = [
    ['AI planner (Groq)', data.ai_configured ? `Configured (${data.ai_model})` : 'Not configured: set GROQ_API_KEY in backend/.env'],
    ['E-mail notices', data.email_configured ? 'Configured' : 'Not configured: set SMTP_HOST and SMTP_FROM (in-app notices still work)'],
    ['WhatsApp', 'Not available: needs a WhatsApp Business account and an integration that has not been built'],
    ['Task hand-off to another system', data.sync === 'inbox' ? 'On: approved tasks are written to dp_task_inbox' : 'Off (set DAILY_PLAN_SYNC=inbox to turn on)'],
    ['People source', `${data.approved_accounts} approved login account(s), read only`],
  ];
  return (
    <div className="space-y-4">
      <div className={`${card} divide-y divide-outline-variant/30`}>
        {rows.map(([k, v]) => <div key={k} className="py-2 text-sm flex flex-wrap justify-between gap-2"><b>{k}</b><span className="text-on-surface-variant">{v}</span></div>)}
      </div>
      <div className={`${card} text-sm space-y-2`}>
        <div className="flex justify-between items-center"><b>Job queue ({data.jobs.length} waiting or failed)</b>
          <button type="button" className={softBtn} disabled={busy} onClick={run}>{busy ? 'Running…' : 'Run now and retry'}</button></div>
        {data.jobs.map((j) => <p key={j.id} className="text-xs">{j.kind} · {j.status} · attempts {j.attempts}{j.error && ` · ${j.error}`}</p>)}
      </div>
    </div>
  );
};

export default SetupTab;
