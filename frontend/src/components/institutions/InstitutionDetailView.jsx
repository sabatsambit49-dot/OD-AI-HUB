import React, { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import { institutionApi } from '../../api/institutionApi';
import { graphApi } from '../../api/graphApi';
import { saveBlob } from '../../api/bulkApi';
import SeatsEnrolledChart from '../analytics/SeatsEnrolledChart';
import CapacityMetricCards from '../analytics/CapacityMetricCards';
import EmptyState from '../common/EmptyState';

const InstitutionDetailView = () => {
  const { id } = useParams();
  const [institution, setInstitution] = useState(null);
  const [graphStats, setGraphStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [selectedBranch, setSelectedBranch] = useState(null);
  const [activeTab, setActiveTab] = useState('courses'); // courses, events, analytics

  useEffect(() => {
    const fetchDetail = async () => {
      setLoading(true);
      try {
        const [detailData, statsData] = await Promise.all([
          institutionApi.getInstitutionDetail(id),
          graphApi.getInstitutionStats(id)
        ]);
        setInstitution(detailData);
        setGraphStats(statsData);
      } catch (err) {
        console.error("Error fetching institution detail:", err);
      } finally {
        setLoading(false);
      }
    };
    fetchDetail();
  }, [id]);

  if (loading) {
    return (
      <div className="flex justify-center items-center min-h-[60vh]">
        <span className="material-symbols-outlined animate-spin text-primary text-4xl">progress_activity</span>
      </div>
    );
  }

  if (!institution) {
    return <EmptyState title="Institution Not Found" description="The requested institution record could not be retrieved." icon="search_off" />;
  }

  return (
    <div className="max-w-screen-xl mx-auto px-6 py-8">
      {/* Header Breadcrumb */}
      <div className="flex items-center gap-2 font-label text-sm text-on-surface-variant mb-6">
        <Link to="/" className="hover:text-primary transition-colors">Home</Link>
        <span>/</span>
        <Link to="/search" className="hover:text-primary transition-colors">Institutions</Link>
        <span>/</span>
        <span className="text-on-surface font-semibold">{institution.name}</span>
      </div>

      {/* Hero Profile Card */}
      <div className="bg-surface-container-lowest border border-outline-variant/30 rounded-3xl p-8 shadow-sm mb-8 relative overflow-hidden">
        <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-6">
          <div>
            <div className="flex flex-wrap items-center gap-2 mb-2">
              <span className="bg-primary-container/15 text-primary font-label text-xs font-bold px-3 py-1 rounded-full uppercase">
                {institution.institution_type_name || 'Institution'}
              </span>
              {institution.aishe_code && (
                <span className="bg-emerald-500/10 text-emerald-700 font-mono text-xs font-bold px-3 py-1 rounded-full">
                  {institution.data_source?.startsWith('NCVT') ? 'NCVT' : 'AISHE'}: {institution.aishe_code}
                </span>
              )}
              {institution.state_name && (
                <span className="bg-surface-container-high text-on-surface-variant font-label text-xs font-semibold px-3 py-1 rounded-full">
                  {institution.state_name}
                </span>
              )}
            </div>
            <h1 className="font-headline text-3xl md:text-4xl font-bold text-on-surface mb-2">
              {institution.name}
            </h1>
            <p className="font-body text-base text-on-surface-variant flex items-center gap-1">
              <span className="material-symbols-outlined text-lg">location_on</span>
              {[institution.address, institution.city, institution.district_name, institution.state_name, institution.pin_code ? `PIN ${institution.pin_code}` : null].filter(Boolean).join(', ') || 'Location Not Specified'}
            </p>
            {(institution.management_type || institution.established_year || institution.regulatory_body || institution.affiliating_university || institution.phone || institution.email || institution.website || institution.data_source || institution.verification_status) && (
              <div className="mt-4 flex flex-wrap items-center gap-2.5 text-xs font-label text-on-surface-variant">
                {institution.verification_status && (
                  <span className={`px-3 py-1 rounded-lg font-bold border ${
                    institution.verification_status === 'Verified'
                      ? 'bg-emerald-500/10 text-emerald-700 border-emerald-500/30'
                      : 'bg-amber-500/10 text-amber-700 border-amber-500/30'
                  }`}>
                    {institution.verification_status}{institution.academic_year ? ` (${institution.academic_year})` : ''}
                  </span>
                )}
                {institution.affiliating_university && (
                  <span className="px-3 py-1 rounded-lg bg-surface-container-low border border-outline-variant/30">
                    Affiliated University: <strong className="text-on-surface">{institution.affiliating_university}</strong>
                  </span>
                )}
                {institution.phone && (
                  <span className="px-3 py-1 rounded-lg bg-surface-container-low border border-outline-variant/30">
                    Phone: <strong className="text-on-surface">{institution.phone}</strong>
                  </span>
                )}
                {institution.email && (
                  <span className="px-3 py-1 rounded-lg bg-surface-container-low border border-outline-variant/30">
                    Email: <strong className="text-on-surface">{institution.email}</strong>
                  </span>
                )}
                {institution.regulatory_body && (
                  <span className="px-3 py-1 rounded-lg bg-surface-container-low border border-outline-variant/30">
                    Regulator: <strong className="text-on-surface">{institution.regulatory_body}</strong>
                  </span>
                )}
                {institution.management_type && (
                  <span className="px-3 py-1 rounded-lg bg-surface-container-low border border-outline-variant/30">
                    Management: <strong className="text-on-surface">{institution.management_type}</strong>
                  </span>
                )}
                {institution.established_year && (
                  <span className="px-3 py-1 rounded-lg bg-surface-container-low border border-outline-variant/30">
                    Established: <strong className="text-on-surface">{institution.established_year}</strong>
                  </span>
                )}
                {institution.website && (
                  <a
                    href={institution.website}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 px-3 py-1 rounded-lg bg-primary/10 text-primary font-bold hover:bg-primary/20 transition-colors"
                  >
                    Official Website
                    <span className="material-symbols-outlined text-sm">open_in_new</span>
                  </a>
                )}
                {institution.data_source && (
                  <span className="px-3 py-1 rounded-lg bg-surface-container-low border border-outline-variant/30">
                    Source: <strong className="text-on-surface">{institution.data_source}</strong>
                  </span>
                )}
              </div>
            )}
          </div>

          <div className="flex gap-3">
            <button
              onClick={() => {
                institutionApi.exportInstitutionCsv(id).then((blob) => {
                  saveBlob(new Blob([blob], { type: 'text/csv' }), `institution_${id}_report.csv`);
                });
              }}
              className="inline-flex items-center gap-2 bg-surface-container-high hover:bg-surface-container-highest text-on-surface-variant font-label text-sm font-semibold px-5 py-3 rounded-xl transition-all shadow-sm"
            >
              <span className="material-symbols-outlined text-lg">download</span>
              Export CSV
            </button>
          </div>
        </div>

        {/* Capacity Analytics Metric Strip */}
        {graphStats && (
          <CapacityMetricCards
            totalSeats={graphStats.total_seats}
            totalEnrolled={graphStats.total_enrolled}
            totalCourses={graphStats.total_courses}
            occupancyRate={graphStats.occupancy_rate}
          />
        )}
      </div>

      {/* Tabs */}
      <div className="flex border-b border-outline-variant/30 mb-8 gap-8">
        <button
          onClick={() => setActiveTab('courses')}
          className={`font-headline text-base font-bold pb-3 border-b-2 transition-all ${
            activeTab === 'courses' ? 'text-primary border-primary' : 'text-on-surface-variant border-transparent hover:text-on-surface'
          }`}
        >
          Courses & Programs ({new Set([
            ...(institution.programs || []).map((p) => (p.course_name || '').trim().toLowerCase()),
            ...(institution.courses || []).map((c) => (c.name || '').trim().toLowerCase()),
          ]).size})
        </button>
        <button
          onClick={() => setActiveTab('events')}
          className={`font-headline text-base font-bold pb-3 border-b-2 transition-all ${
            activeTab === 'events' ? 'text-primary border-primary' : 'text-on-surface-variant border-transparent hover:text-on-surface'
          }`}
        >
          Events ({institution.events?.length || 0})
        </button>
        <button
          onClick={() => setActiveTab('analytics')}
          className={`font-headline text-base font-bold pb-3 border-b-2 transition-all ${
            activeTab === 'analytics' ? 'text-primary border-primary' : 'text-on-surface-variant border-transparent hover:text-on-surface'
          }`}
        >
          Visual Analytics Graph
        </button>
      </div>

      {/* Tab 1: Academic Programs & Hierarchy */}
      {activeTab === 'courses' && (
        <div className="space-y-6">
          {institution.programs && institution.programs.length > 0 && (
            <div className="bg-surface-container-lowest border border-outline-variant/30 rounded-2xl p-6 shadow-sm">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-4">
                <div>
                  <h3 className="font-headline text-xl font-bold text-on-surface">
                    Verified Academic Programs ({institution.programs.length})
                  </h3>
                  <p className="text-xs text-on-surface-variant mt-0.5">
                    Official & directory-verified courses, intake capacity, and enrollment records.
                  </p>
                </div>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left font-body text-sm">
                  <thead>
                    <tr className="border-b border-outline-variant/30 text-on-surface-variant font-label text-xs uppercase">
                      <th className="py-2 pr-3">Course / Program</th>
                      <th className="py-2 pr-3">Level & Stream</th>
                      <th className="py-2 pr-3">Intake / Enrolled</th>
                      <th className="py-2 pr-3">Academic Year</th>
                      <th className="py-2">Verification</th>
                    </tr>
                  </thead>
                  <tbody>
                    {institution.programs.map((p) => (
                      <tr key={p.id} className="border-b border-outline-variant/15 last:border-0 hover:bg-surface-container-low/60">
                        <td className="py-3 pr-3">
                          <div className="font-semibold text-on-surface">{p.course_name}</div>
                          {(p.branch_specialization || p.duration) && (
                            <div className="text-xs text-on-surface-variant">
                              {[p.branch_specialization, p.duration].filter(Boolean).join(' • ')}
                            </div>
                          )}
                        </td>
                        <td className="py-3 pr-3 text-xs">
                          <span className="inline-block bg-primary/10 text-primary font-bold px-2 py-0.5 rounded-full">
                            {p.program_level}
                          </span>
                          {p.stream && <span className="ml-2 text-on-surface-variant">{p.stream}</span>}
                        </td>
                        <td className="py-3 pr-3 text-xs">
                          <span className="font-semibold">{p.approved_intake ?? 'N/A'}</span> intake
                          {p.enrolled_students != null && (
                            <span className="text-on-surface-variant"> • {p.enrolled_students} enrolled</span>
                          )}
                        </td>
                        <td className="py-3 pr-3 text-xs font-mono font-semibold text-on-surface">
                          {p.academic_year || '—'}
                        </td>
                        <td className="py-3 text-xs">
                          <span className={`font-semibold ${p.verification_status === 'Verified' ? 'text-emerald-700' : 'text-amber-700'}`}>
                            {p.verification_status || 'Pending Verification'}
                          </span>
                          {p.data_source && <div className="text-[11px] text-on-surface-variant">{p.data_source}</div>}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {(!institution.courses || institution.courses.length === 0) && (!institution.programs || institution.programs.length === 0) ? (
            <EmptyState
              title="No Courses Enrolled"
              description="No courses have been added to this institution yet."
              icon="school"
            />
          ) : (institution.courses || []).map((course) => (
              <div key={course.id} className="bg-surface-container-lowest border border-outline-variant/30 rounded-2xl p-6 shadow-sm">
                <div className="flex justify-between items-start mb-4">
                  <div>
                    <h3 className="font-headline text-2xl font-bold text-on-surface">{course.name}</h3>
                    {course.description && <p className="font-body text-sm text-on-surface-variant mt-1">{course.description}</p>}
                  </div>
                </div>

                {/* Branches */}
                <div className="space-y-4 mt-4 pt-4 border-t border-outline-variant/15">
                  <h4 className="font-label text-xs font-bold text-on-surface-variant uppercase tracking-wider">Branches & Academic Years</h4>
                  {!course.branches || course.branches.length === 0 ? (
                    <p className="font-body text-sm text-on-surface-variant italic">No branches configured under this course.</p>
                  ) : (
                    course.branches.map((branch) => (
                      <div key={branch.id} className="bg-surface-container-low/40 rounded-xl p-4 border border-outline-variant/20">
                        <div className="flex justify-between items-center mb-3">
                          <span className="font-headline text-lg font-bold text-primary flex items-center gap-2">
                            <span className="material-symbols-outlined text-base">account_tree</span>
                            {branch.name}
                          </span>
                        </div>

                        {/* Academic Years Table */}
                        <div className="overflow-x-auto">
                          <table className="w-full text-left font-body text-sm">
                            <thead>
                              <tr className="border-b border-outline-variant/30 text-on-surface-variant font-label text-xs uppercase">
                                <th className="py-2">Academic Year</th>
                                <th className="py-2">Approved Seats</th>
                                <th className="py-2">Student Strength</th>
                                <th className="py-2">Syllabus PDF</th>
                              </tr>
                            </thead>
                            <tbody>
                              {branch.academic_years && branch.academic_years.length > 0 ? (
                                branch.academic_years.map((year) => (
                                  <tr key={year.id} className="border-b border-outline-variant/15 last:border-0 hover:bg-surface-container-low/80">
                                    <td className="py-3 font-semibold text-on-surface">{year.year_label}{year.session_label && year.session_label !== year.year_label ? ` (${year.session_label})` : ''}</td>
                                    <td className="py-3 text-on-surface">{year.total_seats}</td>
                                    <td className="py-3 text-on-surface">{year.student_strength}</td>
                                    <td className="py-3">
                                      {year.syllabi && year.syllabi.length > 0 ? (
                                        year.syllabi.map((s) => (
                                          <span key={s.id} className="inline-flex items-center gap-1 mr-3">
                                          <a
                                            href={s.file_url || '#'}
                                            target="_blank"
                                            rel="noopener noreferrer"
                                            className="inline-flex items-center gap-1 text-xs font-label font-bold text-primary hover:underline mr-2"
                                          >
                                            <span className="material-symbols-outlined text-base">picture_as_pdf</span>
                                            {s.title}
                                          </a>
                                          {s.file_url && (
                                            <a href={s.file_url} download className="text-on-surface-variant hover:text-primary" title={`Download ${s.title}`}>
                                              <span className="material-symbols-outlined text-base">download</span>
                                            </a>
                                          )}
                                          </span>
                                        ))
                                      ) : (
                                        <span className="text-xs text-on-surface-variant italic">No Syllabus File</span>
                                      )}
                                    </td>
                                  </tr>
                                ))
                              ) : (
                                <tr>
                                  <td colSpan="4" className="py-3 text-xs text-on-surface-variant italic">No academic years added.</td>
                                </tr>
                              )}
                            </tbody>
                          </table>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            ))
          }
        </div>
      )}

      {/* Tab 2: Events */}
      {activeTab === 'events' && (
        <div className="space-y-4">
          {!institution.events || institution.events.length === 0 ? (
            <EmptyState title="No Events Scheduled" description="No academic events recorded for this institution." icon="event_busy" />
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {institution.events.map((event) => (
                <div key={event.id} className="bg-surface-container-lowest border border-outline-variant/30 rounded-2xl p-6 shadow-sm">
                  <div className="flex justify-between items-start mb-2">
                    <h4 className="font-headline text-lg font-bold text-on-surface">{event.name}</h4>
                    <span className="bg-primary-container/10 text-primary text-xs font-label font-bold px-2.5 py-1 rounded-full">
                      {new Date(event.event_date).toLocaleDateString()}
                    </span>
                  </div>
                  {event.description && <p className="font-body text-sm text-on-surface-variant mt-2">{event.description}</p>}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Tab 3: Visual Analytics Graph */}
      {activeTab === 'analytics' && graphStats && (
        <div className="space-y-6">
          <SeatsEnrolledChart graphData={graphStats.branch_graph} title={`${institution.name} Capacity & Enrolled Comparison`} />
        </div>
      )}
    </div>
  );
};

export default InstitutionDetailView;
