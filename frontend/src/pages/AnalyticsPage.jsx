import React, { useState, useEffect, useMemo } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { institutionApi } from '../api/institutionApi';
import { graphApi } from '../api/graphApi';
import { saveBlob } from '../api/bulkApi';
import SeatsEnrolledChart from '../components/analytics/SeatsEnrolledChart';
import CapacityMetricCards from '../components/analytics/CapacityMetricCards';
import CollegeCoursePieChart from '../components/analytics/CollegeCoursePieChart';
import CollegeMultiFilterPanel from '../components/analytics/CollegeMultiFilterPanel';
import EmptyState from '../components/common/EmptyState';

const LEVEL_BADGES = {
  UG: 'bg-sky-500/10 text-sky-700',
  PG: 'bg-purple-500/10 text-purple-700',
  Diploma: 'bg-amber-500/10 text-amber-700',
  Doctoral: 'bg-emerald-500/10 text-emerald-700',
  'Integrated / Dual Degree': 'bg-pink-500/10 text-pink-700',
};

const AnalyticsPage = () => {
  const { isEditor } = useAuth();
  const [selectedColleges, setSelectedColleges] = useState([]);
  const [academicYear, setAcademicYear] = useState('');       // '' = Prioritize 2026-27 + latest available
  const [programLevel, setProgramLevel] = useState('');
  const [streamFilter, setStreamFilter] = useState('');
  const [catalogSearch, setCatalogSearch] = useState('');
  const [graphStats, setGraphStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [syncingLive, setSyncingLive] = useState(false);
  const [syncFeedback, setSyncFeedback] = useState(null);
  const [statsError, setStatsError] = useState(null);

  // Default to the first college with recorded courses so charts render on load
  useEffect(() => {
    let cancelled = false;
    const initDefault = async () => {
      try {
        let data = await institutionApi.getInstitutions({ has_courses: true, limit: 10 });
        if (!data || data.length === 0) {
          data = await institutionApi.getInstitutions({ limit: 5 });
        }
        if (!cancelled && data && data.length > 0) {
          setSelectedColleges([{ id: data[0].id, name: data[0].name }]);
        } else if (!cancelled) {
          setLoading(false);
        }
      } catch (err) {
        console.error(err);
        if (!cancelled) setLoading(false);
      }
    };
    initDefault();
    return () => { cancelled = true; };
  }, []);

  const selectedIds = useMemo(() => selectedColleges.map((c) => c.id), [selectedColleges]);
  const selectedIdsKey = useMemo(() => selectedIds.join(','), [selectedIds]);

  const loadAggregate = async (syncLive = true) => {
    if (selectedIds.length === 0) {
      setGraphStats(null);
      setStatsError(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    setStatsError(null);
    try {
      const stats = await graphApi.getAggregateInstitutionStats(selectedIds, {
        academicYear: academicYear || null,
        programLevel: programLevel || null,
        stream: streamFilter || null,
        syncLive,
      });
      setGraphStats(stats);
    } catch (err) {
      console.error('Failed to load aggregated analytics:', err);
      setStatsError('Failed to load analytics data for the selected colleges.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAggregate(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedIdsKey, academicYear, programLevel, streamFilter]);

  const handleForceSync2026_27 = async () => {
    if (selectedIds.length === 0 || syncingLive) return;
    setSyncingLive(true);
    setSyncFeedback(null);
    try {
      const res = await graphApi.syncInstitutions2026_27(selectedIds);
      setSyncFeedback(
        `Synced live AICTE 2026–27 data: ${res.synced_institutions} institution(s) queried, ${res.programs_inserted} new course row(s) added.`
      );
      await loadAggregate(false);
    } catch (err) {
      setSyncFeedback(`Live 2026–27 sync note: ${err.response?.data?.detail || err.message}`);
    } finally {
      setSyncingLive(false);
    }
  };

  const handleToggleCollege = (college) => {
    setSelectedColleges((prev) => {
      const exists = prev.some((c) => c.id === college.id);
      if (exists) return prev.filter((c) => c.id !== college.id);
      return [...prev, { id: college.id, name: college.name }];
    });
  };

  const handleSelectMany = (items) => {
    setSelectedColleges((prev) => {
      const map = new Map(prev.map((c) => [c.id, c]));
      (items || []).forEach((item) => {
        if (item?.id && !map.has(item.id)) {
          map.set(item.id, { id: item.id, name: item.name });
        }
      });
      return Array.from(map.values());
    });
  };

  const handleClearSelection = () => {
    setSelectedColleges([]);
    setAcademicYear('');
    setProgramLevel('');
    setStreamFilter('');
  };

  const handleExportGraphCsv = async () => {
    if (!graphStats?.branch_graph) return;
    try {
      const blob = await graphApi.exportGraphCsv(graphStats.branch_graph);
      const suffix = selectedIds.length === 1 ? selectedIds[0] : `${selectedIds.length}_colleges`;
      saveBlob(new Blob([blob], { type: 'text/csv' }), `graph_analytics_${suffix}.csv`);
    } catch (err) {
      console.error(err);
    }
  };

  const filteredCatalog = useMemo(() => {
    const items = graphStats?.program_catalog || [];
    const q = catalogSearch.trim().toLowerCase();
    if (!q) return items;
    return items.filter(
      (p) =>
        p.course_name?.toLowerCase().includes(q) ||
        p.institution_name?.toLowerCase().includes(q) ||
        p.stream?.toLowerCase().includes(q) ||
        p.program_level?.toLowerCase().includes(q)
    );
  }, [graphStats?.program_catalog, catalogSearch]);

  const cov = graphStats?.coverage_summary;

  return (
    <div className="max-w-screen-xl mx-auto px-6 py-10">
      {/* Header */}
      <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 mb-6 bg-surface-container-lowest p-6 rounded-2xl border border-outline-variant/30 shadow-sm">
        <div>
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-primary/10 text-primary text-xs font-label font-bold uppercase tracking-wider mb-2">
            <span className="material-symbols-outlined text-sm">calendar_month</span>
            Academic Session Prioritized: 2026–27
          </div>
          <h1 className="font-headline text-3xl font-bold text-on-surface flex items-center gap-2">
            <span className="material-symbols-outlined text-primary text-3xl">insights</span>
            Deep Visual Analytics Hub
          </h1>
          <p className="font-body text-sm text-on-surface-variant mt-1">
            Search, filter by State or District, and analyze all UG, PG, Diploma & Doctoral courses with verified intake and enrollment records.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <span className="px-3.5 py-2 rounded-xl bg-primary/10 text-primary font-label text-xs font-bold">
            {selectedColleges.length} {selectedColleges.length === 1 ? 'College' : 'Colleges'} Selected
          </span>

          {isEditor && selectedColleges.length > 0 && (
            <button
              type="button"
              disabled={syncingLive}
              onClick={handleForceSync2026_27}
              className="btn-curator bg-primary hover:bg-primary-container text-on-primary font-label text-xs font-bold px-4 py-2.5 rounded-xl transition-all flex items-center gap-1.5 disabled:opacity-55"
            >
              <span className={`material-symbols-outlined text-base ${syncingLive ? 'animate-spin' : ''}`}>sync</span>
              {syncingLive ? 'Syncing 2026–27...' : 'Sync Live 2026–27'}
            </button>
          )}

          {graphStats && selectedColleges.length > 0 && (
            <button
              onClick={handleExportGraphCsv}
              className="bg-surface-container-high hover:bg-surface-container-highest text-on-surface-variant font-label text-sm font-semibold px-4 py-2.5 rounded-xl transition-all flex items-center gap-2"
            >
              <span className="material-symbols-outlined text-lg">download</span>
              Export CSV
            </button>
          )}
        </div>
      </div>

      {/* Location + Search + Multi-Select College Panel */}
      <CollegeMultiFilterPanel
        selectedColleges={selectedColleges}
        onToggleCollege={handleToggleCollege}
        onSelectMany={handleSelectMany}
        onClearSelection={handleClearSelection}
      />

      {syncFeedback && (
        <div className="mb-6 p-3.5 rounded-xl bg-primary/10 border border-primary/25 text-primary text-xs font-label font-semibold">
          {syncFeedback}
        </div>
      )}

      {/* Analytics Content */}
      {selectedColleges.length === 0 ? (
        <EmptyState
          title="No Colleges Selected"
          description="Select one or more colleges from the filter panel above (or use Select All Filtered) to inspect all offered courses, intakes, and enrollment metrics."
          icon="analytics"
        />
      ) : loading ? (
        <div className="flex flex-col justify-center items-center min-h-[35vh] gap-3">
          <span className="material-symbols-outlined animate-spin text-primary text-4xl">progress_activity</span>
          <span className="text-xs font-label text-on-surface-variant">Aggregating verified academic program data...</span>
        </div>
      ) : statsError ? (
        <div className="p-5 rounded-2xl bg-error-container text-on-error-container text-sm font-medium">
          {statsError}
        </div>
      ) : !graphStats ? (
        <EmptyState
          title="No Analytics Available"
          description="Select colleges with course records or add academic programs via the Management Console."
          icon="analytics"
        />
      ) : (
        <div className="space-y-6">
          {/* Academic Year, Level & Stream Filter Bar + Data Currency & Source Transparency */}
          <div className="bg-surface-container-low/80 border border-outline-variant/35 rounded-2xl p-5 space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label htmlFor="analytics-year-filter" className="block text-[11px] font-label font-bold uppercase tracking-wider text-on-surface-variant mb-1">
                  Academic Year
                </label>
                <select
                  id="analytics-year-filter"
                  value={academicYear}
                  onChange={(e) => setAcademicYear(e.target.value)}
                  className="w-full bg-surface text-on-surface border border-outline-variant/50 rounded-xl px-3.5 py-2 text-xs font-label font-semibold focus:outline-none focus:ring-2 focus:ring-primary"
                >
                  <option value="">Current (2026–27 Priority) + Latest Available</option>
                  {(graphStats.available_academic_years || []).map((yr) => (
                    <option key={yr} value={yr}>
                      {yr === '2026-27' ? `${yr} (Current Academic Year)` : `${yr} (Latest Published Fallback)`}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="analytics-level-filter" className="block text-[11px] font-label font-bold uppercase tracking-wider text-on-surface-variant mb-1">
                  Program Level
                </label>
                <select
                  id="analytics-level-filter"
                  value={programLevel}
                  onChange={(e) => setProgramLevel(e.target.value)}
                  className="w-full bg-surface text-on-surface border border-outline-variant/50 rounded-xl px-3.5 py-2 text-xs font-label font-semibold focus:outline-none focus:ring-2 focus:ring-primary"
                >
                  <option value="">All Program Levels ({(graphStats.available_program_levels || []).length})</option>
                  {(graphStats.available_program_levels || []).map((lvl) => (
                    <option key={lvl} value={lvl}>{lvl}</option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="analytics-stream-filter" className="block text-[11px] font-label font-bold uppercase tracking-wider text-on-surface-variant mb-1">
                  Stream / Department
                </label>
                <select
                  id="analytics-stream-filter"
                  value={streamFilter}
                  onChange={(e) => setStreamFilter(e.target.value)}
                  className="w-full bg-surface text-on-surface border border-outline-variant/50 rounded-xl px-3.5 py-2 text-xs font-label font-semibold focus:outline-none focus:ring-2 focus:ring-primary"
                >
                  <option value="">All Streams / Departments ({(graphStats.available_streams || []).length})</option>
                  {(graphStats.available_streams || []).map((st) => (
                    <option key={st} value={st}>{st}</option>
                  ))}
                </select>
              </div>
            </div>

            {/* Coverage & Data Currency Strip */}
            {cov && (
              <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-outline-variant/25 text-xs font-label">
                <div className="flex flex-wrap items-center gap-2">
                  {cov.colleges_with_2026_27_data > 0 && (
                    <span className="px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-700 font-bold">
                      {cov.colleges_with_2026_27_data} verified for 2026–27
                    </span>
                  )}
                  {cov.colleges_with_older_data_only > 0 && (
                    <span className="px-2.5 py-1 rounded-full bg-amber-500/15 text-amber-800 font-bold">
                      {cov.colleges_with_older_data_only} using latest available (2025–26 / prior)
                    </span>
                  )}
                  {cov.colleges_without_course_data > 0 && (
                    <span className="px-2.5 py-1 rounded-full bg-error-container text-on-error-container font-bold">
                      {cov.colleges_without_course_data} missing course records
                    </span>
                  )}
                  {cov.enrolled_reporting_status === 'not_reported' && cov.total_program_rows > 0 && (
                    <span className="px-2.5 py-1 rounded-full bg-surface-container-high text-on-surface-variant font-semibold">
                      Note: Per-course enrollment counts not published in AICTE intake feed
                    </span>
                  )}
                </div>

                {cov.sources_used && cov.sources_used.length > 0 && (
                  <div className="flex flex-wrap items-center gap-2 text-[11px] text-on-surface-variant">
                    <span className="font-bold">Sources:</span>
                    {cov.sources_used.map((src) =>
                      src.url ? (
                        <a
                          key={src.name}
                          href={src.url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="underline hover:text-primary font-semibold"
                        >
                          {src.name} ({src.records_count})
                        </a>
                      ) : (
                        <span key={src.name} className="font-semibold">
                          {src.name} ({src.records_count})
                        </span>
                      )
                    )}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* KPI Metric Cards */}
          <CapacityMetricCards
            totalSeats={graphStats.total_seats}
            totalEnrolled={graphStats.total_enrolled}
            reportedEnrolled={graphStats.reported_enrolled_students}
            enrolledReportingStatus={cov?.enrolled_reporting_status || 'complete'}
            totalCourses={graphStats.total_courses}
            occupancyRate={graphStats.occupancy_rate}
          />

          {/* Missing Data Disclosure Panel (never fabricate values) */}
          {cov?.colleges_missing_data && cov.colleges_missing_data.length > 0 && (
            <div className="bg-amber-500/8 border border-amber-500/30 rounded-2xl p-5">
              <div className="flex items-start gap-3">
                <span className="material-symbols-outlined text-amber-700 text-xl mt-0.5">info</span>
                <div className="flex-1">
                  <h4 className="font-headline text-base font-bold text-on-surface">
                    Missing / Unavailable Course Data Disclosure ({cov.colleges_without_course_data})
                  </h4>
                  <p className="text-xs text-on-surface-variant mt-0.5 mb-3">
                    The following selected institutions do not publish course-level intake records in AICTE/AISHE APIs; no dummy values are generated:
                  </p>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2 max-h-40 overflow-y-auto pr-1">
                    {cov.colleges_missing_data.map((m) => (
                      <div key={m.institution_id} className="bg-surface-container-lowest/90 rounded-xl p-2.5 border border-outline-variant/30 text-xs">
                        <Link to={`/institution/${m.institution_id}`} className="font-bold text-on-surface hover:text-primary hover:underline">
                          {m.institution_name}
                        </Link>
                        <div className="text-[11px] text-on-surface-variant">{m.reason}</div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Charts */}
          <CollegeCoursePieChart
            institutionName={graphStats.institution_name}
            courseDistribution={graphStats.course_distribution || []}
            programLevelBreakdown={graphStats.program_level_breakdown || []}
            streamBreakdown={graphStats.stream_breakdown || []}
          />
          <SeatsEnrolledChart
            graphData={graphStats.branch_graph}
            title={`${graphStats.institution_name} — Intake Capacity vs Reported Enrollment`}
            enrolledReportingStatus={cov?.enrolled_reporting_status || 'complete'}
          />

          {/* Complete Multi-College Course & Program Catalog */}
          <div className="bg-surface-container-lowest p-6 rounded-2xl border border-outline-variant/30 shadow-sm">
            <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-3 mb-4 pb-3 border-b border-outline-variant/20">
              <div>
                <h4 className="font-headline text-lg font-bold text-on-surface">
                  All Offered Courses & Programs ({graphStats.total_catalog_count?.toLocaleString() || filteredCatalog.length})
                </h4>
                <p className="font-body text-xs text-on-surface-variant">
                  Complete program-level breakdown across all selected colleges including level (UG, PG, Diploma, Doctoral), stream, sanctioned intake, academic year, and source.
                </p>
              </div>
              <input
                type="search"
                value={catalogSearch}
                onChange={(e) => setCatalogSearch(e.target.value)}
                placeholder="Filter table by course, college, stream..."
                className="w-full md:w-72 bg-surface border border-outline-variant/50 rounded-xl px-3.5 py-2 text-xs text-on-surface focus:outline-none focus:ring-2 focus:ring-primary"
              />
            </div>

            {filteredCatalog.length === 0 ? (
              <div className="p-6 text-center text-xs text-on-surface-variant bg-surface-container-low/40 rounded-xl">
                No verified course rows match the selected filters.
              </div>
            ) : (
              <div className="overflow-x-auto max-h-96 overflow-y-auto">
                <table className="w-full text-left border-collapse text-xs font-body">
                  <thead className="sticky top-0 bg-surface-container-low text-on-surface-variant font-label uppercase tracking-wider border-b border-outline-variant/30">
                    <tr>
                      <th className="p-3">Course / Program</th>
                      <th className="p-3">Level</th>
                      <th className="p-3">Stream / Department</th>
                      <th className="p-3">College</th>
                      <th className="p-3 text-right">Intake</th>
                      <th className="p-3 text-right">Enrolled</th>
                      <th className="p-3">Year & Source</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-outline-variant/20">
                    {filteredCatalog.slice(0, 400).map((row, idx) => (
                      <tr key={`${row.institution_id}-${row.course_name}-${row.shift}-${idx}`} className="hover:bg-surface-container-low/50 transition-colors">
                        <td className="p-3 font-semibold text-on-surface">
                          <div>{row.course_name}</div>
                          {(row.study_mode || row.shift) && (
                            <span className="text-[10px] font-label text-on-surface-variant">
                              {[row.study_mode, row.shift].filter(Boolean).join(' · ')}
                            </span>
                          )}
                        </td>
                        <td className="p-3">
                          <span className={`px-2 py-0.5 rounded-full text-[10px] font-label font-bold ${LEVEL_BADGES[row.program_level] || 'bg-surface-container-high text-on-surface-variant'}`}>
                            {row.program_level}
                          </span>
                        </td>
                        <td className="p-3 text-on-surface-variant">{row.stream || '—'}</td>
                        <td className="p-3">
                          <Link to={`/institution/${row.institution_id}`} className="font-semibold text-on-surface hover:text-primary hover:underline block">
                            {row.institution_name}
                          </Link>
                          <span className="text-[10px] text-on-surface-variant">
                            {[row.district_name, row.state_name].filter(Boolean).join(', ')}
                          </span>
                        </td>
                        <td className="p-3 text-right font-mono font-bold text-primary">
                          {row.approved_intake !== null && row.approved_intake !== undefined ? row.approved_intake.toLocaleString() : 'Not Reported'}
                        </td>
                        <td className="p-3 text-right font-mono">
                          {row.enrolled_students !== null && row.enrolled_students !== undefined ? (
                            <span className="font-bold text-on-surface">{row.enrolled_students.toLocaleString()}</span>
                          ) : (
                            <span className="text-on-surface-variant/75">Not Reported</span>
                          )}
                        </td>
                        <td className="p-3">
                          <span className={`inline-block px-2 py-0.5 rounded font-label text-[10px] font-bold ${row.is_current_year ? 'bg-emerald-500/10 text-emerald-700' : 'bg-amber-500/15 text-amber-800'}`}>
                            {row.academic_year}
                          </span>
                          <div className="text-[10px] text-on-surface-variant mt-0.5">{row.data_source}</div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                {filteredCatalog.length > 400 && (
                  <p className="p-3 text-center text-[11px] text-on-surface-variant bg-surface-container-low/40">
                    Showing first 400 of {filteredCatalog.length.toLocaleString()} matching courses. Use the filter box above to narrow further.
                  </p>
                )}
              </div>
            )}
          </div>

          {/* Per-College Comparison Breakdown */}
          {graphStats.institution_breakdown && graphStats.institution_breakdown.length > 0 && (
            <div className="bg-surface-container-lowest p-6 rounded-2xl border border-outline-variant/30 shadow-sm">
              <div className="flex flex-wrap justify-between items-center gap-2 mb-4 pb-3 border-b border-outline-variant/20">
                <div>
                  <h4 className="font-headline text-lg font-bold text-on-surface">
                    Selected Colleges Breakdown
                  </h4>
                  <p className="font-body text-xs text-on-surface-variant">
                    College-level capacity, program levels, data year, and source comparison across {graphStats.selected_count} selected {graphStats.selected_count === 1 ? 'college' : 'colleges'}.
                  </p>
                </div>
                <span className="text-xs font-label font-bold text-primary bg-primary/10 px-3 py-1 rounded-full">
                  {graphStats.institution_breakdown.length} Listed
                </span>
              </div>

              <div className="overflow-x-auto max-h-80 overflow-y-auto">
                <table className="w-full text-left border-collapse text-xs font-body">
                  <thead className="sticky top-0 bg-surface-container-low text-on-surface-variant font-label uppercase tracking-wider border-b border-outline-variant/30">
                    <tr>
                      <th className="p-3">College</th>
                      <th className="p-3">Location</th>
                      <th className="p-3">Levels</th>
                      <th className="p-3 text-right">Courses</th>
                      <th className="p-3 text-right">Intake</th>
                      <th className="p-3 text-right">Enrolled</th>
                      <th className="p-3">Year / Source</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-outline-variant/20">
                    {graphStats.institution_breakdown.map((row) => (
                      <tr key={row.institution_id} className="hover:bg-surface-container-low/50 transition-colors">
                        <td className="p-3 font-semibold text-on-surface">
                          <Link to={`/institution/${row.institution_id}`} className="hover:text-primary hover:underline">
                            {row.institution_name}
                          </Link>
                          {row.affiliating_university && (
                            <span className="block text-[10px] font-normal text-on-surface-variant">
                              Affiliated: {row.affiliating_university}
                            </span>
                          )}
                        </td>
                        <td className="p-3 text-on-surface-variant">
                          {[row.district_name, row.state_name].filter(Boolean).join(', ') || '—'}
                        </td>
                        <td className="p-3">
                          {row.levels && row.levels.length > 0 ? (
                            <div className="flex flex-wrap gap-1">
                              {row.levels.map((l) => (
                                <span key={l} className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${LEVEL_BADGES[l] || 'bg-surface-container-high text-on-surface-variant'}`}>
                                  {l}
                                </span>
                              ))}
                            </div>
                          ) : (
                            <span className="text-on-surface-variant/70">Unavailable</span>
                          )}
                        </td>
                        <td className="p-3 text-right font-mono font-semibold">{row.total_courses}</td>
                        <td className="p-3 text-right font-mono font-bold text-primary">{row.total_seats.toLocaleString()}</td>
                        <td className="p-3 text-right font-mono">
                          {row.reported_enrolled !== null && row.reported_enrolled !== undefined ? (
                            <span className="font-bold text-on-surface">{row.reported_enrolled.toLocaleString()} ({row.occupancy_rate}%)</span>
                          ) : (
                            <span className="text-on-surface-variant/75">Not Reported</span>
                          )}
                        </td>
                        <td className="p-3">
                          {row.data_status === 'current_2026_27' ? (
                            <span className="px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-700 font-bold text-[10px]">
                              2026–27
                            </span>
                          ) : row.data_status === 'latest_available' ? (
                            <span className="px-2 py-0.5 rounded bg-amber-500/15 text-amber-800 font-bold text-[10px]">
                              {row.latest_academic_year || 'Prior Year'}
                            </span>
                          ) : (
                            <span className="px-2 py-0.5 rounded bg-error-container text-on-error-container font-bold text-[10px]">
                              Unavailable
                            </span>
                          )}
                          {row.data_source && (
                            <div className="text-[10px] text-on-surface-variant mt-0.5">{row.data_source}</div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default AnalyticsPage;
