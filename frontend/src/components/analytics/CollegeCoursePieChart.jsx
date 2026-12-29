import React, { useState, useEffect, useMemo } from 'react';
import {
  PieChart,
  Pie,
  Cell,
  Tooltip,
  Legend,
  ResponsiveContainer
} from 'recharts';

const COLORS = [
  '#A65A3A', // terracotta
  '#0284c7', // sky blue
  '#10b981', // emerald
  '#f59e0b', // amber
  '#8b5cf6', // purple
  '#ec4899', // pink
  '#14b8a6', // teal
  '#f97316', // orange
  '#6366f1', // indigo
  '#68705A', // muted olive
];

const CustomTooltip = ({ active, payload, metric }) => {
  if (active && payload && payload.length) {
    const data = payload[0].payload;
    return (
      <div className="bg-surface-container-lowest p-3 rounded-xl shadow-lg border border-outline-variant/40 text-xs font-body">
        <p className="font-bold text-on-surface text-sm mb-1">{data.name}</p>
        {data.program_level && (
          <p className="text-on-surface-variant mb-1 font-label uppercase text-[10px] font-bold">
            {data.program_level}{data.stream ? ` · ${data.stream}` : ''}
          </p>
        )}
        <p className="text-primary font-semibold">
          {metric === 'seats' ? 'Approved Intake / Seats:' : 'Reported Enrolled:'}{' '}
          <span className="font-bold">{(data.realValue ?? data.value).toLocaleString()}</span>
        </p>
        {data.total_seats > 0 && metric === 'students' && (
          <p className="text-on-surface-variant mt-0.5">
            Approved Intake: {data.total_seats.toLocaleString()}
          </p>
        )}
        {data.courses_count > 1 && (
          <p className="text-on-surface-variant mt-0.5">
            Programs / Courses: {data.courses_count}
          </p>
        )}
      </div>
    );
  }
  return null;
};

const CollegeCoursePieChart = ({
  institutionName = 'Selected College',
  courseDistribution = [],
  programLevelBreakdown = [],
  streamBreakdown = [],
}) => {
  const totalStudents = useMemo(
    () => courseDistribution.reduce((acc, c) => acc + (c.student_strength || c.total_enrolled || 0), 0),
    [courseDistribution]
  );
  const totalSeats = useMemo(
    () => courseDistribution.reduce((acc, c) => acc + (c.total_seats || 0), 0),
    [courseDistribution]
  );

  // Default honestly to Approved Intake when enrollment isn't reported yet (e.g. 2026-27 AICTE course feed)
  const [metric, setMetric] = useState(totalStudents > 0 ? 'students' : 'seats');
  const [groupBy, setGroupBy] = useState(courseDistribution.length > 12 && streamBreakdown.length > 1 ? 'stream' : 'course');

  useEffect(() => {
    if (totalStudents === 0 && metric === 'students') {
      setMetric('seats');
    }
  }, [totalStudents, metric]);

  const activeItems = useMemo(() => {
    if (groupBy === 'level' && programLevelBreakdown.length > 0) {
      return programLevelBreakdown.map((l) => ({
        name: l.level,
        total_seats: l.total_intake,
        enrolled: l.reported_enrolled || 0,
        courses_count: l.courses_count,
        subtitle: `${l.colleges_count} college${l.colleges_count === 1 ? '' : 's'} · ${l.courses_count} courses`,
      }));
    }
    if (groupBy === 'stream' && streamBreakdown.length > 0) {
      return streamBreakdown.map((s) => ({
        name: s.stream,
        total_seats: s.total_intake,
        enrolled: s.reported_enrolled || 0,
        courses_count: s.courses_count,
        subtitle: `${s.colleges_count} college${s.colleges_count === 1 ? '' : 's'} · ${s.courses_count} courses`,
      }));
    }
    return courseDistribution.map((c) => ({
      name: c.course_name,
      program_level: c.program_level,
      stream: c.stream,
      total_seats: c.total_seats || 0,
      enrolled: c.student_strength || c.total_enrolled || 0,
      courses_count: c.total_branches || 1,
      subtitle: [c.program_level, c.stream].filter(Boolean).join(' · '),
    }));
  }, [groupBy, courseDistribution, programLevelBreakdown, streamBreakdown]);

  if (!courseDistribution || courseDistribution.length === 0) {
    return (
      <div className="bg-surface-container-lowest p-6 rounded-2xl border border-outline-variant/30 shadow-sm text-center">
        <div className="py-8 text-on-surface-variant font-body text-sm">
          No course-level records published for {institutionName} yet. Non-AICTE institutions can have courses added via the Management Console.
        </div>
      </div>
    );
  }

  // Group tail slices beyond top 9 into "Other" so the donut legend stays crisp across 100+ courses
  const topSliceLimit = 9;
  const sortedByMetric = [...activeItems].sort((a, b) => {
    const va = metric === 'students' ? a.enrolled : a.total_seats;
    const vb = metric === 'students' ? b.enrolled : b.total_seats;
    return vb - va;
  });

  const pieSlices = sortedByMetric.slice(0, topSliceLimit).map((item) => {
    const realVal = metric === 'students' ? item.enrolled : item.total_seats;
    return {
      ...item,
      value: realVal,
      realValue: realVal,
    };
  });

  if (sortedByMetric.length > topSliceLimit) {
    const rest = sortedByMetric.slice(topSliceLimit);
    const restSum = rest.reduce((acc, i) => acc + (metric === 'students' ? i.enrolled : i.total_seats), 0);
    if (restSum > 0) {
      pieSlices.push({
        name: `Other (${rest.length} more)`,
        value: restSum,
        realValue: restSum,
        total_seats: rest.reduce((acc, i) => acc + i.total_seats, 0),
        courses_count: rest.length,
      });
    }
  }

  const chartHasNonZero = pieSlices.some((s) => s.value > 0);
  const effectiveDenominator = metric === 'students' ? totalStudents : totalSeats;

  return (
    <div className="bg-surface-container-lowest p-6 rounded-2xl border border-outline-variant/30 shadow-sm">
      <div className="flex flex-col lg:flex-row justify-between items-start lg:items-center gap-3 mb-6 pb-4 border-b border-outline-variant/20">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h4 className="font-headline text-lg font-bold text-on-surface">
              {institutionName} — Program & Intake Distribution
            </h4>
            <span className="bg-primary/10 text-primary font-label text-xs font-bold px-2.5 py-0.5 rounded-full">
              {courseDistribution.length} Distinct {courseDistribution.length === 1 ? 'Course' : 'Courses'}
            </span>
          </div>
          <p className="font-body text-xs text-on-surface-variant mt-1">
            Breakdown across {groupBy === 'level' ? 'program levels (UG/PG/Diploma/Doctoral)' : groupBy === 'stream' ? 'academic streams & departments' : 'individual courses'}.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Dimension Toggle */}
          <div className="flex items-center gap-1 bg-surface-container-low p-1 rounded-xl text-xs font-label">
            <button
              type="button"
              onClick={() => setGroupBy('course')}
              className={`px-2.5 py-1.5 rounded-lg font-semibold transition-all ${
                groupBy === 'course' ? 'bg-surface-container-lowest text-primary shadow-sm' : 'text-on-surface-variant hover:text-on-surface'
              }`}
            >
              Courses
            </button>
            {streamBreakdown.length > 0 && (
              <button
                type="button"
                onClick={() => setGroupBy('stream')}
                className={`px-2.5 py-1.5 rounded-lg font-semibold transition-all ${
                  groupBy === 'stream' ? 'bg-surface-container-lowest text-primary shadow-sm' : 'text-on-surface-variant hover:text-on-surface'
                }`}
              >
                Streams ({streamBreakdown.length})
              </button>
            )}
            {programLevelBreakdown.length > 0 && (
              <button
                type="button"
                onClick={() => setGroupBy('level')}
                className={`px-2.5 py-1.5 rounded-lg font-semibold transition-all ${
                  groupBy === 'level' ? 'bg-surface-container-lowest text-primary shadow-sm' : 'text-on-surface-variant hover:text-on-surface'
                }`}
              >
                Levels ({programLevelBreakdown.length})
              </button>
            )}
          </div>

          {/* Metric Toggle */}
          <div className="flex items-center gap-1 bg-surface-container-low p-1 rounded-xl text-xs font-label">
            <button
              type="button"
              onClick={() => setMetric('seats')}
              className={`px-3 py-1.5 rounded-lg font-semibold transition-all ${
                metric === 'seats'
                  ? 'bg-primary text-on-primary shadow-sm'
                  : 'text-on-surface-variant hover:text-on-surface'
              }`}
            >
              Intake ({totalSeats.toLocaleString()})
            </button>
            <button
              type="button"
              disabled={totalStudents === 0}
              onClick={() => setMetric('students')}
              title={totalStudents === 0 ? 'Enrollment counts not published for these courses' : ''}
              className={`px-3 py-1.5 rounded-lg font-semibold transition-all disabled:opacity-45 disabled:cursor-not-allowed ${
                metric === 'students'
                  ? 'bg-primary text-on-primary shadow-sm'
                  : 'text-on-surface-variant hover:text-on-surface'
              }`}
            >
              Enrolled ({totalStudents > 0 ? totalStudents.toLocaleString() : 'N/A'})
            </button>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
        {/* Pie Chart */}
        <div className="lg:col-span-7 h-72 w-full flex items-center justify-center">
          {!chartHasNonZero ? (
            <div className="text-center text-xs text-on-surface-variant p-6 bg-surface-container-low/50 rounded-xl">
              Approved intake seats were not published numerically for this selection.
            </div>
          ) : (
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={pieSlices}
                  cx="50%"
                  cy="50%"
                  innerRadius={62}
                  outerRadius={102}
                  paddingAngle={2}
                  dataKey="value"
                  nameKey="name"
                >
                  {pieSlices.map((entry, index) => (
                    <Cell
                      key={`cell-${index}`}
                      fill={COLORS[index % COLORS.length]}
                      stroke="#fff"
                      strokeWidth={2}
                    />
                  ))}
                </Pie>
                <Tooltip content={<CustomTooltip metric={metric} />} />
                <Legend
                  formatter={(value) => <span className="text-xs text-on-surface font-label">{value}</span>}
                />
              </PieChart>
            </ResponsiveContainer>
          )}
        </div>

        {/* Detailed Breakdown Table */}
        <div className="lg:col-span-5 bg-surface-container-low/40 rounded-xl p-4 border border-outline-variant/30">
          <div className="flex justify-between items-center mb-3">
            <span className="text-xs font-bold uppercase tracking-wider text-on-surface-variant font-label">
              {groupBy === 'level' ? 'Level Breakdown' : groupBy === 'stream' ? 'Stream Breakdown' : 'Top Courses'}
            </span>
            <span className="text-xs font-semibold text-primary font-label">
              Total {metric === 'students' ? 'Enrolled' : 'Intake'}: {effectiveDenominator.toLocaleString()}
            </span>
          </div>

          <div className="space-y-2 max-h-60 overflow-y-auto pr-1">
            {sortedByMetric.slice(0, 50).map((c, idx) => {
              const val = metric === 'students' ? c.enrolled : c.total_seats;
              const pct = effectiveDenominator > 0 ? Math.round((val / effectiveDenominator) * 100) : 0;
              return (
                <div
                  key={`${c.name}-${idx}`}
                  className="flex items-center justify-between gap-2 p-2.5 rounded-lg bg-surface-container-lowest border border-outline-variant/20 text-xs"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <span
                      className="w-2.5 h-2.5 rounded-full flex-shrink-0"
                      style={{ backgroundColor: COLORS[idx % COLORS.length] }}
                    />
                    <div className="min-w-0">
                      <div className="font-semibold text-on-surface truncate" title={c.name}>{c.name}</div>
                      {c.subtitle && (
                        <div className="text-[10px] text-on-surface-variant truncate">{c.subtitle}</div>
                      )}
                    </div>
                  </div>
                  <div className="flex items-center gap-2.5 text-right flex-shrink-0">
                    <span className="font-mono text-on-surface font-bold">
                      {val.toLocaleString()} <span className="text-on-surface-variant font-normal text-[11px]">{metric === 'students' ? 'enrolled' : 'seats'}</span>
                    </span>
                    {effectiveDenominator > 0 && (
                      <span className="text-primary font-bold w-9 text-right">
                        {pct}%
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>
    </div>
  );
};

export default CollegeCoursePieChart;
