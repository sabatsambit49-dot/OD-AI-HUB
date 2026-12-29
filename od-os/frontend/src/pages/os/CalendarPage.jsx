import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { osApi } from '../../api/osApi';
import { card, input } from '../../components/work/shared';
import { Chip, Empty, Page, thisMonth, useLoad } from '../../components/os/common';

const CalendarPage = () => {
  const [month, setMonth] = useState(thisMonth());
  const { data, error } = useLoad(() => osApi.calendar(month), [month]);
  const days = [...new Set((data || []).map((e) => e.date))];
  return (
    <Page title="Calendar" error={error} actions={<input type="month" aria-label="Month" className={input} value={month} onChange={(e) => e.target.value && setMonth(e.target.value)} />}>
      {data && days.length === 0 && <Empty>Nothing on the calendar this month.</Empty>}
      {days.map((day) => (
        <section key={day} className={card}>
          <h2 className="font-headline font-bold mb-1">{new Date(`${day}T00:00`).toLocaleDateString([], { weekday: 'long', day: 'numeric', month: 'long' })}</h2>
          {data.filter((e) => e.date === day).map((e, n) => (
            <Link key={n} to={e.link} className="flex items-center gap-2 text-sm py-1"><Chip>{e.type}</Chip>{e.title}</Link>
          ))}
        </section>
      ))}
    </Page>
  );
};

export default CalendarPage;
