import React, { useState } from 'react';
import {
  PieChart,
  Pie,
  Cell,
  Tooltip,
  Legend,
  ResponsiveContainer
} from 'recharts';

const COLORS = [
  '#0284c7', // sky blue
  '#10b981', // emerald
  '#f59e0b', // amber
  '#8b5cf6', // purple
  '#ec4899', // pink
  '#3b82f6', // blue
  '#14b8a6', // teal
  '#f97316', // orange
  '#6366f1', // indigo
  '#84cc16', // lime
];

const CustomTooltip = ({ active, payload }) => {
  if (active && payload && payload.length) {
    const data = payload[0].payload;
    return (
      <div className="bg-surface-container-lowest p-3 rounded-xl shadow-lg border border-outline-variant/40 text-xs font-body">
        <p className="font-bold text-on-surface text-sm mb-1">{data.name}</p>
        <p className="text-primary font-semibold">
          🎓 Enrolled Students: <span className="font-bold">{data.value.toLocaleString()}</span>
        </p>
        {data.total_seats > 0 && (
          <p className="text-on-surface-variant mt-0.5">
            Total Seats: {data.total_seats.toLocaleString()}
          </p>
        )}
        <p className="text-on-surface-variant mt-0.5">
          Branches: {data.total_branches}
        </p>
      </div>
    );
  }
  return null;
};

const CollegeCoursePieChart = ({
  institutionName = 'Selected College',
  courseDistribution = []
}) => {
  const [metric, setMetric] = useState('students'); // 'students' | 'seats'

  if (!courseDistribution || courseDistribution.length === 0) {
    return (
      <div className="bg-surface-container-lowest p-6 rounded-2xl border border-outline-variant/30 shadow-sm text-center">
        <div className="py-8 text-on-surface-variant font-body text-sm">
          No courses currently registered for {institutionName}. Add courses in the Management Console to see the course & student breakdown.
        </div>
      </div>
    );
  }

  // Check if we have student strength data
  const totalStudents = courseDistribution.reduce((acc, c) => acc + (c.student_strength || c.total_enrolled || 0), 0);
  const totalSeats = courseDistribution.reduce((acc, c) => acc + (c.total_seats || 0), 0);

  // If no enrolled data exists yet, fallback cleanly to seat capacity or 1-per-course distribution
  const chartData = courseDistribution.map((item) => {
    let val = metric === 'students' ? (item.student_strength || item.total_enrolled || 0) : item.total_seats;
    // If student metric is selected but all are 0, use 1 so user can visualize the course breakdown
    const isPlaceholder = metric === 'students' && totalStudents === 0;
    if (isPlaceholder) {
      val = 1;
    }
    return {
      name: item.course_name,
      value: val,
      realValue: metric === 'students' ? (item.student_strength || item.total_enrolled || 0) : item.total_seats,
      total_seats: item.total_seats,
      total_branches: item.total_branches,
      isPlaceholder
    };
  });

  return (
    <div className="bg-surface-container-lowest p-6 rounded-2xl border border-outline-variant/30 shadow-sm">
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 mb-6 pb-4 border-b border-outline-variant/20">
        <div>
          <div className="flex items-center gap-2">
            <h4 className="font-headline text-lg font-bold text-on-surface">
              {institutionName} - Course & Student Distribution
            </h4>
            <span className="bg-primary/10 text-primary font-label text-xs font-bold px-2.5 py-0.5 rounded-full">
              {courseDistribution.length} {courseDistribution.length === 1 ? 'Course' : 'Courses'}
            </span>
          </div>
          <p className="font-body text-xs text-on-surface-variant mt-1">
            Visual breakdown of courses offered and enrolled student strength per course.
          </p>
        </div>

        {/* Metric Toggle */}
        <div className="flex items-center gap-2 bg-surface-container-low p-1 rounded-xl text-xs font-label">
          <button
            type="button"
            onClick={() => setMetric('students')}
            className={`px-3 py-1.5 rounded-lg font-semibold transition-all ${
              metric === 'students'
                ? 'bg-primary text-on-primary shadow-sm'
                : 'text-on-surface-variant hover:text-on-surface'
            }`}
          >
            Students Enrolled ({totalStudents})
          </button>
          <button
            type="button"
            onClick={() => setMetric('seats')}
            className={`px-3 py-1.5 rounded-lg font-semibold transition-all ${
              metric === 'seats'
                ? 'bg-primary text-on-primary shadow-sm'
                : 'text-on-surface-variant hover:text-on-surface'
            }`}
          >
            Total Seats ({totalSeats})
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
        {/* Pie Chart */}
        <div className="lg:col-span-7 h-72 w-full flex items-center justify-center">
          <ResponsiveContainer width="100%" height="100%">
            <PieChart>
              <Pie
                data={chartData}
                cx="50%"
                cy="50%"
                innerRadius={65}
                outerRadius={105}
                paddingAngle={3}
                dataKey="value"
                nameKey="name"
              >
                {chartData.map((entry, index) => (
                  <Cell
                    key={`cell-${index}`}
                    fill={COLORS[index % COLORS.length]}
                    stroke="#fff"
                    strokeWidth={2}
                  />
                ))}
              </Pie>
              <Tooltip content={<CustomTooltip />} />
              <Legend
                formatter={(value) => <span className="text-xs text-on-surface font-label">{value}</span>}
              />
            </PieChart>
          </ResponsiveContainer>
        </div>

        {/* Detailed Breakdown Table */}
        <div className="lg:col-span-5 bg-surface-container-low/40 rounded-xl p-4 border border-outline-variant/30">
          <div className="flex justify-between items-center mb-3">
            <span className="text-xs font-bold uppercase tracking-wider text-on-surface-variant font-label">
              Course Breakdown
            </span>
            <span className="text-xs font-semibold text-primary font-label">
              Total Enrolled: {totalStudents}
            </span>
          </div>

          <div className="space-y-2.5 max-h-56 overflow-y-auto pr-1">
            {courseDistribution.map((c, idx) => {
              const students = c.student_strength || c.total_enrolled || 0;
              const pct = totalStudents > 0 ? Math.round((students / totalStudents) * 100) : 0;
              return (
                <div
                  key={c.course_id || idx}
                  className="flex items-center justify-between p-2 rounded-lg bg-surface-container-lowest border border-outline-variant/20 text-xs"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <span
                      className="w-3 h-3 rounded-full flex-shrink-0"
                      style={{ backgroundColor: COLORS[idx % COLORS.length] }}
                    />
                    <span className="font-semibold text-on-surface truncate">
                      {c.course_name}
                    </span>
                  </div>
                  <div className="flex items-center gap-3 text-right flex-shrink-0">
                    <span className="font-mono text-on-surface font-bold">
                      {students} <span className="text-on-surface-variant font-normal text-[11px]">students</span>
                    </span>
                    {totalStudents > 0 && (
                      <span className="text-primary font-bold w-10 text-right">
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
