import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { workApi } from '../../api/workApi';
import { card, formatDate } from './shared';

// What needs this person's attention now: late and due-today tasks, bugs to fix, fixes to retest.
const Today = ({ me, userId, tasks }) => {
  const [bugs, setBugs] = useState([]);
  const hasBugs = me.bug_view.length > 0;

  useEffect(() => {
    if (hasBugs) workApi.bugs().then(setBugs).catch(() => setBugs([]));
  }, [hasBugs]);

  const today = new Date().toLocaleDateString('en-CA');
  const open = tasks.filter((t) => t.status !== 'done' && t.due_date);
  const taskRow = (t) => ({ key: `t${t.id}`, to: `/work?tab=mine&task=${t.id}`, text: t.title, note: formatDate(t.due_date) });
  const bugRow = (b) => ({ key: `b${b.id}`, to: `/work?tab=bugs&bug=${b.id}`, text: `#${b.id} ${b.title}`, note: b.severity });
  const groups = [
    ['Overdue', open.filter((t) => t.due_date < today).map(taskRow), 'text-error'],
    ['Due today', open.filter((t) => t.due_date === today).map(taskRow), ''],
    ['Bugs for you to fix', bugs.filter((b) => b.assignee?.id === userId && ['open', 'in_progress'].includes(b.status)).map(bugRow), ''],
    ['Fixed, waiting for your retest', bugs.filter((b) => b.reporter?.id === userId && b.status === 'fixed').map(bugRow), ''],
  ].filter(([, rows]) => rows.length);

  return (
    <section className={card} aria-label="Today">
      <h2 className="font-headline text-lg font-bold mb-2">Today</h2>
      {!groups.length && <p className="text-sm text-on-surface-variant">Nothing is overdue or due today.</p>}
      <div className="grid gap-4 md:grid-cols-2">
        {groups.map(([label, rows, tone]) => (
          <div key={label}>
            <h3 className={`text-xs uppercase font-bold mb-1 ${tone || 'text-on-surface-variant'}`}>{label} ({rows.length})</h3>
            <ul className="space-y-1">
              {rows.map((r) => (
                <li key={r.key} className="text-sm flex justify-between gap-3">
                  <Link to={r.to} className="text-primary hover:underline">{r.text}</Link>
                  <span className="text-xs text-on-surface-variant capitalize whitespace-nowrap">{r.note}</span>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </section>
  );
};

export default Today;
