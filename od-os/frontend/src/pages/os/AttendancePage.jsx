import React, { useState } from 'react';
import { osApi } from '../../api/osApi';
import { card, input, quietButton } from '../../components/work/shared';
import { Empty, Page, clock, saveBlob, thisMonth, useLoad } from '../../components/os/common';

const AttendancePage = () => {
  const [month, setMonth] = useState(thisMonth());
  const { data, error } = useLoad(() => osApi.attendance(month), [month]);
  return (
    <Page title="Attendance" error={error} actions={(
      <>
        <input type="month" aria-label="Month" className={input} value={month} onChange={(e) => e.target.value && setMonth(e.target.value)} />
        <button type="button" className={quietButton} onClick={async () => saveBlob(await osApi.export('attendance', { month }), 'attendance.csv')}>Export CSV</button>
      </>
    )}>
      <p className="text-sm text-on-surface-variant">Check in and out from the Dashboard. HR sees everyone; others see their own days.</p>
      <div className={`${card} overflow-x-auto`}>
        <table className="w-full text-sm text-left">
          <thead><tr className="text-on-surface-variant"><th>Day</th><th>Person</th><th>In</th><th>Out</th></tr></thead>
          <tbody>
            {(data || []).map((a, n) => (
              <tr key={n} className="border-t border-outline-variant/20"><td className="py-1.5">{a.day}</td><td>{a.username}</td><td>{clock(a.check_in)}</td><td>{clock(a.check_out)}</td></tr>
            ))}
          </tbody>
        </table>
        {data?.length === 0 && <Empty>No attendance this month.</Empty>}
      </div>
    </Page>
  );
};

export default AttendancePage;
