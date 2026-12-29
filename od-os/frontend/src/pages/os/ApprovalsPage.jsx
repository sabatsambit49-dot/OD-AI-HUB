import React from 'react';
import { Link } from 'react-router-dom';
import { osApi } from '../../api/osApi';
import { useOs } from '../../context/OsContext';
import { Empty, Page, useLoad } from '../../components/os/common';
import RecordCard from '../../components/os/RecordCard';

const ApprovalsPage = () => {
  const info = useOs();
  const { data, error, setError, reload } = useLoad(() => osApi.approvals(), []);
  const list = (title, items, empty) => (
    <section className="space-y-2">
      <h2 className="font-headline font-bold">{title}</h2>
      {items.length === 0 && <Empty>{empty}</Empty>}
      <div className="grid gap-3 md:grid-cols-2">
        {items.map((r) => info?.modules[r.kind] && (
          <div key={r.id}>
            <p className="text-xs font-bold text-on-surface-variant mb-1">{r.label}</p>
            <RecordCard record={r} spec={info.modules[r.kind]} onChanged={reload} onError={setError} />
          </div>
        ))}
      </div>
    </section>
  );
  return (
    <Page title="Approvals" error={error}>
      <p className="text-sm text-on-surface-variant">
        Send something for approval from <Link className="underline text-primary" to="/os/m/request">Requests</Link>, <Link className="underline text-primary" to="/os/m/leave">Leave</Link> or <Link className="underline text-primary" to="/os/m/expense">Expenses</Link>. Marketing content is reviewed in Marketing Studio.
      </p>
      {data && list('Waiting for your decision', data.waiting, 'Nothing is waiting for you.')}
      {data && list('My requests in progress', data.mine, 'You have nothing waiting.')}
    </Page>
  );
};

export default ApprovalsPage;
