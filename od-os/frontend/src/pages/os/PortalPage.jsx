import React, { useState } from 'react';
import { osApi } from '../../api/osApi';
import { moreApi } from '../../api/osExtraApi';
import { useOs } from '../../context/OsContext';
import { primaryButton, reason } from '../../components/work/shared';
import { Empty, Page, useLoad } from '../../components/os/common';
import RecordCard from '../../components/os/RecordCard';
import RecordForm from '../../components/os/RecordForm';

const SECTIONS = [['batches', 'batch', 'My classes'], ['materials', 'document', 'Class materials'], ['assignments', 'assignment', 'Assignments and quizzes'],
  ['submissions', 'submission', 'My submitted work'], ['grades', 'grade', 'Grades'], ['certificates', 'certificate', 'Certificates'], ['tickets', 'ticket', 'My questions']];

const PortalPage = () => {
  const info = useOs();
  const { data, error, setError, reload } = useLoad(moreApi.portal, []);
  const [adding, setAdding] = useState(null);
  // the form for sending work only offers this student's assignments
  const spec = (kind) => info?.modules[kind] || { label: kind, fields: [], can_add: false };
  const visibleSpec = (kind) => ({ ...spec(kind), fields: spec(kind).fields.filter((f) => !f.manage) });
  const open = (kind) => { setError(''); try { setAdding(kind); } catch (err) { setError(reason(err)); } };

  return (
    <Page title="My learning" error={error} actions={(
      <>
        {info?.modules.submission?.can_add && <button type="button" className={primaryButton} onClick={() => open('submission')}>Submit work</button>}
        {info?.modules.ticket?.can_add && <button type="button" className={primaryButton} onClick={() => open('ticket')}>Ask a question</button>}
      </>
    )}>
      {data && data.batches.length === 0 && <Empty>You are not enrolled in a class yet. Your teacher adds you to a batch.</Empty>}
      {data && SECTIONS.map(([key, kind, title]) => data[key].length > 0 && (
        <section key={key}>
          <h2 className="font-headline font-bold mb-2">{title}</h2>
          <div className="grid gap-3 md:grid-cols-2">
            {data[key].map((r) => <RecordCard key={r.id} record={r} spec={spec(kind)} onChanged={reload} onError={setError} />)}
          </div>
        </section>
      ))}
      {adding && <RecordForm kind={adding} spec={visibleSpec(adding)} people={[]} record={null}
        options={{ assignment: data?.assignments || [] }} onClose={() => setAdding(null)} onSaved={() => { setAdding(null); reload(); }} />}
    </Page>
  );
};

export default PortalPage;
