import React from 'react';
import { Link } from 'react-router-dom';
import { osApi } from '../../api/osApi';
import { useAuth } from '../../context/AuthContext';
import { useOs } from '../../context/OsContext';
import { card, primaryButton, reason } from '../../components/work/shared';
import { Empty, Page, clock, today, useLoad } from '../../components/os/common';

const Stat = ({ to, value, text }) => (
  <Link to={to} className={`${card} block hover:bg-surface-container-low`}>
    <span className="block text-3xl font-bold text-primary">{value}</span>
    <span className="text-sm text-on-surface-variant">{text}</span>
  </Link>
);

const OsHome = () => {
  const { user } = useAuth();
  const info = useOs();
  const { data, error, setError, reload } = useLoad(() => osApi.home(today()), [user?.id]);
  const act = async (fn) => { try { await fn(); reload(); } catch (err) { setError(reason(err)); } };

  if (info && !info.staff) {
    const mine = Object.entries(info.modules);
    return (
      <Page title={`Welcome, ${user.username}`}>
        {mine.length === 0 && <Empty>Nothing has been shared with you yet.</Empty>}
        <div className="grid gap-3 sm:grid-cols-3">
          {mine.map(([kind, m]) => <Link key={kind} to={`/os/m/${kind}`} className={`${card} font-bold`}>{m.label}</Link>)}
        </div>
      </Page>
    );
  }

  const a = data?.attendance;
  return (
    <Page title={`Welcome, ${user.username}`} error={error} actions={data && (
      !a ? <button type="button" className={primaryButton} onClick={() => act(() => osApi.checkIn(today()))}>Check in</button>
        : !a.check_out ? <button type="button" className={primaryButton} onClick={() => act(osApi.checkOut)}>Check out (in at {clock(a.check_in)})</button>
          : <span className="text-sm text-on-surface-variant">Today: {clock(a.check_in)} – {clock(a.check_out)}</span>
    )}>
      {data && (
        <>
          <div className="grid gap-3 grid-cols-2 lg:grid-cols-4">
            <Stat to="/work?tab=mine" value={data.open_tasks} text="My open tasks" />
            <Stat to="/work?tab=mine" value={data.overdue} text="Overdue" />
            <Stat to="/os/approvals" value={data.approvals} text="Waiting for my approval" />
            <Stat to="/os/projects" value={data.projects} text="Active projects" />
          </div>
          <div className="grid gap-3 lg:grid-cols-3">
            <section className={card}>
              <h2 className="font-headline font-bold mb-2">My tasks</h2>
              {data.tasks.length === 0 && <Empty>No open tasks.</Empty>}
              {data.tasks.map((t) => (
                <Link key={t.id} to={`/work?tab=mine&task=${t.id}`} className="flex justify-between gap-2 py-1.5 text-sm border-b border-outline-variant/20">
                  <span>{t.title}</span><span className="text-on-surface-variant whitespace-nowrap">{t.due_date || ''}</span>
                </Link>
              ))}
            </section>
            <section className={card}>
              <h2 className="font-headline font-bold mb-2">Announcements</h2>
              {data.announcements.length === 0 && <Empty>No announcements.</Empty>}
              {data.announcements.map((r) => (
                <div key={r.id} className="py-1.5 border-b border-outline-variant/20">
                  <p className="text-sm font-semibold">{r.title}</p>
                  <p className="text-sm text-on-surface-variant whitespace-pre-line">{r.data.body}</p>
                </div>
              ))}
            </section>
            <section className={card}>
              <h2 className="font-headline font-bold mb-2">Coming meetings</h2>
              {data.meetings.length === 0 && <Empty>No meetings planned.</Empty>}
              {data.meetings.map((r) => (
                <div key={r.id} className="py-1.5 text-sm border-b border-outline-variant/20">
                  <p className="font-semibold">{r.title}</p>
                  <p className="text-on-surface-variant">{new Date(r.data.date).toLocaleString()}</p>
                  {r.data.link && <a href={r.data.link} target="_blank" rel="noreferrer noopener" className="text-primary underline">Join</a>}
                </div>
              ))}
            </section>
          </div>
        </>
      )}
    </Page>
  );
};

export default OsHome;
