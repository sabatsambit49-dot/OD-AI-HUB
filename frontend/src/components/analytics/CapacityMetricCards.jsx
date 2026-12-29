import React from 'react';
import CountUpNumber from '../common/CountUpNumber';

const CapacityMetricCards = ({
  totalSeats = 0,
  totalEnrolled = 0,
  reportedEnrolled = undefined,
  enrolledReportingStatus = 'complete',
  totalCourses = 0,
  occupancyRate = 0,
}) => {
  const numericRate = Number(occupancyRate) || 0;
  const rateDecimals = Number.isInteger(numericRate) ? 0 : 1;
  const enrollmentAvailable =
    reportedEnrolled !== undefined
      ? reportedEnrolled !== null && enrolledReportingStatus !== 'not_reported'
      : true;
  const displayEnrolled = reportedEnrolled !== undefined && reportedEnrolled !== null ? reportedEnrolled : totalEnrolled;

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 my-6">
      <div className="stagger-item curator-card bg-surface-container-lowest p-5 rounded-2xl border border-outline-variant/35 shadow-sm flex items-center gap-4" style={{ animationDelay: '40ms' }}>
        <div className="w-12 h-12 rounded-xl bg-primary-container/15 text-primary flex items-center justify-center">
          <span className="material-symbols-outlined text-2xl">event_seat</span>
        </div>
        <div>
          <span className="font-label text-xs text-on-surface-variant font-semibold uppercase tracking-wider block">
            Approved Intake / Seats
          </span>
          <span className="font-headline text-2xl font-bold text-on-surface">
            <CountUpNumber value={totalSeats} />
          </span>
        </div>
      </div>

      <div className="stagger-item curator-card bg-surface-container-lowest p-5 rounded-2xl border border-outline-variant/35 shadow-sm flex items-center gap-4" style={{ animationDelay: '100ms' }}>
        <div className="w-12 h-12 rounded-xl bg-amber-500/15 text-amber-600 flex items-center justify-center">
          <span className="material-symbols-outlined text-2xl">groups</span>
        </div>
        <div>
          <span className="font-label text-xs text-on-surface-variant font-semibold uppercase tracking-wider block">
            Reported Enrolled
          </span>
          {enrollmentAvailable ? (
            <span className="font-headline text-2xl font-bold text-on-surface">
              <CountUpNumber value={displayEnrolled} />
            </span>
          ) : (
            <span className="font-headline text-base font-bold text-amber-700 block mt-0.5" title="Enrollment count not published in AICTE per-course intake feed">
              Not Published
            </span>
          )}
        </div>
      </div>

      <div className="stagger-item curator-card bg-surface-container-lowest p-5 rounded-2xl border border-outline-variant/35 shadow-sm flex items-center gap-4" style={{ animationDelay: '160ms' }}>
        <div className="w-12 h-12 rounded-xl bg-emerald-500/15 text-emerald-600 flex items-center justify-center">
          <span className="material-symbols-outlined text-2xl">percent</span>
        </div>
        <div>
          <span className="font-label text-xs text-on-surface-variant font-semibold uppercase tracking-wider block">
            Seat Occupancy
          </span>
          {enrollmentAvailable ? (
            <span className="font-headline text-2xl font-bold text-on-surface">
              <CountUpNumber value={numericRate} decimals={rateDecimals} suffix="%" />
            </span>
          ) : (
            <span className="font-headline text-base font-bold text-on-surface-variant block mt-0.5">
              N/A (Awaiting Enrollment)
            </span>
          )}
        </div>
      </div>

      <div className="stagger-item curator-card bg-surface-container-lowest p-5 rounded-2xl border border-outline-variant/35 shadow-sm flex items-center gap-4" style={{ animationDelay: '220ms' }}>
        <div className="w-12 h-12 rounded-xl bg-purple-500/15 text-purple-600 flex items-center justify-center">
          <span className="material-symbols-outlined text-2xl">auto_stories</span>
        </div>
        <div>
          <span className="font-label text-xs text-on-surface-variant font-semibold uppercase tracking-wider block">
            Offered Courses / Programs
          </span>
          <span className="font-headline text-2xl font-bold text-on-surface">
            <CountUpNumber value={totalCourses} />
          </span>
        </div>
      </div>
    </div>
  );
};

export default CapacityMetricCards;
