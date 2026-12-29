import React, { useState } from 'react';
import { aiApi } from '../../api/osApi';
import { moreApi } from '../../api/osExtraApi';
import { card, input, primaryButton, quietButton, reason } from '../../components/work/shared';
import { Page, useLoad } from '../../components/os/common';

const GithubPage = () => {
  const { data, error, setError } = useLoad(moreApi.github, []);
  const [repo, setRepo] = useState('');
  const [number, setNumber] = useState('');
  const [pull, setPull] = useState(null);
  const [comment, setComment] = useState('');
  const [message, setMessage] = useState('');
  const chosen = repo || data?.repos[0] || '';
  const run = async (fn) => {
    setError(''); setMessage('');
    try { await fn(); } catch (err) { setError(reason(err)); }
  };
  if (data && !data.connected) {
    return <Page title="GitHub" error={error}><p className={card}>Not connected. Set GITHUB_TOKEN and GITHUB_REPOS on the server, then restart it. See the README.</p></Page>;
  }
  return (
    <Page title="GitHub" error={error}>
      <form className="flex flex-wrap gap-2" onSubmit={(e) => { e.preventDefault(); run(async () => { setPull(null); setPull({ ...await moreApi.pull(chosen, Number(number)), repo: chosen, number: Number(number) }); }); }}>
        <select aria-label="Repository" className={`${input} !w-auto`} value={chosen} onChange={(e) => setRepo(e.target.value)}>{data?.repos.map((r) => <option key={r}>{r}</option>)}</select>
        <input aria-label="Pull request number" placeholder="Pull request number" type="number" min={1} required className={`${input} !w-48`} value={number} onChange={(e) => setNumber(e.target.value)} />
        <button type="submit" className={primaryButton}>Open</button>
      </form>
      {message && <p role="status" className="text-sm text-primary">{message}</p>}
      {pull && (
        <section className={`${card} space-y-2`}>
          <h2 className="font-bold">{pull.title} <span className="text-xs font-normal">{pull.state} · {pull.files} files</span></h2>
          <ul className="text-sm">{pull.checks.map((c, n) => <li key={n}>{c.name}: <b>{c.result}</b></li>)}{pull.checks.length === 0 && <li>No test results on this pull request.</li>}</ul>
          <pre className="text-xs bg-surface-container-low rounded-xl p-3 max-h-72 overflow-auto">{pull.diff}</pre>
          <button type="button" className={quietButton} onClick={() => run(async () => {
            await aiApi.ask({ request_id: `gh-${Date.now()}`, agent: 'development', skill: 'review', input: pull.diff.slice(0, 2000) });
            setMessage('Sent to the Development Agent. The answer appears under AI Agents; only the first 2,000 characters are reviewed.');
          })}>Ask the Development Agent to review it</button>
          <textarea aria-label="Comment" rows={4} className={input} placeholder="Write or paste a review comment" value={comment} onChange={(e) => setComment(e.target.value)} />
          <button type="button" className={primaryButton} disabled={!comment.trim()} onClick={() => window.confirm(`Post this comment on ${pull.repo} #${pull.number}?`) && run(async () => {
            await moreApi.comment({ repo: pull.repo, number: pull.number, body: comment });
            setComment(''); setMessage('Comment posted on GitHub.');
          })}>Post comment to GitHub</button>
        </section>
      )}
    </Page>
  );
};

export default GithubPage;
