import React from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { osApi } from '../../api/osApi';
import { card } from '../../components/work/shared';
import { Chip, Empty, Page, useLoad } from '../../components/os/common';

export const SearchPage = () => {
  const [params] = useSearchParams();
  const q = params.get('q') || '';
  const { data, error } = useLoad(() => osApi.search(q), [q]);
  return (
    <Page title={`Search: ${q}`} error={error}>
      {data?.length === 0 && <Empty>Nothing found. College names are searched under Institutions.</Empty>}
      <div className={card}>
        {(data || []).map((r, n) => <Link key={n} to={r.link} className="flex items-center gap-2 py-1.5 text-sm border-b border-outline-variant/20"><Chip>{r.type}</Chip>{r.title}</Link>)}
      </div>
    </Page>
  );
};

export const ReportsPage = () => {
  const { data, error } = useLoad(() => osApi.reports(), []);
  return (
    <Page title="Reports" error={error}>
      <div className="grid gap-3 md:grid-cols-2">
        {(data || []).map((c) => (
          <section key={c.title} className={card}>
            <h2 className="font-headline font-bold mb-2">{c.title}</h2>
            {c.rows.length === 0 && <Empty>No data yet.</Empty>}
            {c.rows.map(([name, value]) => (
              <p key={name} className="flex justify-between gap-3 text-sm py-1 border-b border-outline-variant/20"><span>{name}</span><span className="font-bold">{typeof value === 'number' ? value.toLocaleString('en-IN') : value}</span></p>
            ))}
          </section>
        ))}
      </div>
    </Page>
  );
};

export const AuditPage = () => {
  const { data, error } = useLoad(() => osApi.audit(), []);
  return (
    <Page title="Audit log" error={error}>
      <div className={card}>
        {(data || []).map((a, n) => (
          <p key={n} className="text-sm py-1 border-b border-outline-variant/20"><span className="text-on-surface-variant">{new Date(a.at).toLocaleString()} · {a.by}</span> — {a.action}</p>
        ))}
      </div>
    </Page>
  );
};
