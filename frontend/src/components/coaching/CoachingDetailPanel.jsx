import React, { useState, useEffect } from 'react';
import {
  BookOpen,
  IndianRupee,
  FileText,
  Plus,
  Edit2,
  Trash2,
  MapPin,
  Phone,
  Mail,
  Globe,
  ShieldCheck,
  Tag,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { fetchCoachingDetail, deleteCourse } from '../../api/coachingApi';
import AddCourseModal from './AddCourseModal';

const CoachingDetailPanel = ({ coaching, onClose, onRefresh, onEditCoaching, onDeleteCoaching }) => {
  const { isEditor, isAdmin } = useAuth();
  const [detail, setDetail] = useState(coaching);
  const [courses, setCourses] = useState(coaching.courses || []);
  const [loading, setLoading] = useState(true);
  const [courseModalOpen, setCourseModalOpen] = useState(false);
  const [editingCourse, setEditingCourse] = useState(null);

  const loadDetail = async () => {
    setLoading(true);
    try {
      const data = await fetchCoachingDetail(coaching.id);
      setDetail(data);
      setCourses(data.courses || []);
    } catch (err) {
      console.error('Failed to fetch coaching details:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setDetail(coaching);
    loadDetail();
  }, [coaching.id]);

  const handleAddCourse = () => {
    setEditingCourse(null);
    setCourseModalOpen(true);
  };

  const handleEditCourse = (course) => {
    setEditingCourse(course);
    setCourseModalOpen(true);
  };

  const handleDeleteCourse = async (courseId) => {
    if (!window.confirm('Are you sure you want to delete this course?')) return;
    try {
      await deleteCourse(coaching.id, courseId);
      setCourses((prev) => prev.filter((c) => c.id !== courseId));
      onRefresh?.();
    } catch (err) {
      console.error('Failed to delete course:', err);
      alert('Failed to delete course');
    }
  };

  const handleCourseSaved = () => {
    setCourseModalOpen(false);
    setEditingCourse(null);
    loadDetail();
    onRefresh?.();
  };

  const c = detail || coaching;
  const valOrUnavailable = (val) =>
    val && String(val).trim() ? (
      <span className="text-on-surface font-medium">{val}</span>
    ) : (
      <span className="text-on-surface-variant/70 italic">Unavailable</span>
    );

  return (
    <div className="bg-surface-container-lowest border border-outline-variant/30 rounded-2xl shadow-lg overflow-hidden animate-slide-up">
      {/* Header */}
      <div className="p-6 bg-surface-container-low/60 border-b border-outline-variant/30 flex flex-col md:flex-row md:items-start md:justify-between gap-4">
        <div className="flex items-start gap-4">
          <div className="w-14 h-14 rounded-xl bg-primary-container text-on-primary-container flex items-center justify-center flex-shrink-0">
            <BookOpen className="w-7 h-7" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2 mb-1">
              <span className="px-2.5 py-0.5 rounded-full bg-primary-container/15 text-primary text-[11px] font-label font-bold">
                {c.district || 'Ganjam'}, {c.state || 'Odisha'}
              </span>
              <span
                className={`px-2.5 py-0.5 rounded-full text-[11px] font-label font-bold ${
                  c.listing_type === 'Individual Tutor'
                    ? 'bg-tertiary-container text-on-tertiary-container'
                    : 'bg-surface-container-high text-on-surface'
                }`}
              >
                {c.listing_type || 'Coaching Institute'}
              </span>
              {c.focus_area && (
                <span className="px-2.5 py-0.5 rounded-full bg-secondary-container text-on-secondary-container text-[11px] font-label font-semibold">
                  {c.focus_area}
                </span>
              )}
            </div>
            <h3 className="font-headline text-2xl font-bold text-on-surface">{c.name}</h3>
            {c.data_source && (
              <p className="flex items-center gap-1.5 text-xs text-on-surface-variant font-label mt-1">
                <ShieldCheck className="w-3.5 h-3.5 text-primary" />
                Source: {c.data_source}
              </p>
            )}
          </div>
        </div>
        <div className="flex items-center gap-2 self-end md:self-start">
          {isEditor && onEditCoaching && (
            <button
              onClick={() => onEditCoaching(c)}
              className="p-2 rounded-xl text-on-surface-variant hover:text-primary hover:bg-surface-container-high transition-colors"
              title="Edit Coaching Center"
            >
              <Edit2 className="w-5 h-5" />
            </button>
          )}
          {isAdmin && onDeleteCoaching && (
            <button
              onClick={() => onDeleteCoaching(c.id)}
              className="p-2 rounded-xl text-on-surface-variant hover:text-error hover:bg-error/10 transition-colors"
              title="Delete Coaching Center"
            >
              <Trash2 className="w-5 h-5" />
            </button>
          )}
          {isEditor && (
            <button
              onClick={handleAddCourse}
              className="bg-primary text-on-primary px-4 py-2 rounded-xl font-label font-semibold flex items-center gap-2 hover:bg-primary-container transition-colors text-sm"
            >
              <Plus className="w-4 h-4" />
              Add Course
            </button>
          )}
          <button
            onClick={onClose}
            className="p-2 rounded-xl text-on-surface-variant hover:bg-surface-container-high transition-colors"
            title="Back to list"
          >
            <span className="material-symbols-outlined text-xl">close</span>
          </button>
        </div>
      </div>

      {/* Verified Structured Address & Contact Grid */}
      <div className="p-6 grid grid-cols-1 md:grid-cols-2 gap-5 bg-surface-container-lowest border-b border-outline-variant/25">
        <div className="p-4 rounded-xl bg-surface-container-low/60 border border-outline-variant/25 space-y-2">
          <h4 className="font-headline text-sm font-bold text-on-surface flex items-center gap-2 mb-2">
            <MapPin className="w-4 h-4 text-primary" />
            Verified Full Address
          </h4>
          <dl className="grid grid-cols-3 gap-y-1.5 text-xs font-body">
            <dt className="text-on-surface-variant font-label">Street / Locality</dt>
            <dd className="col-span-2">{valOrUnavailable(c.street_address || c.address)}</dd>
            <dt className="text-on-surface-variant font-label">Town / City</dt>
            <dd className="col-span-2">{valOrUnavailable(c.city)}</dd>
            <dt className="text-on-surface-variant font-label">Block / Tehsil</dt>
            <dd className="col-span-2">{valOrUnavailable(c.block_tehsil)}</dd>
            <dt className="text-on-surface-variant font-label">PIN Code</dt>
            <dd className="col-span-2">{valOrUnavailable(c.pin_code)}</dd>
            <dt className="text-on-surface-variant font-label">District & State</dt>
            <dd className="col-span-2 font-medium text-on-surface">
              {c.district || 'Ganjam'}, {c.state || 'Odisha'}
            </dd>
          </dl>
        </div>

        <div className="p-4 rounded-xl bg-surface-container-low/60 border border-outline-variant/25 space-y-2">
          <h4 className="font-headline text-sm font-bold text-on-surface flex items-center gap-2 mb-2">
            <Phone className="w-4 h-4 text-primary" />
            Contact & Official Links
          </h4>
          <dl className="grid grid-cols-3 gap-y-2 text-xs font-body">
            <dt className="text-on-surface-variant font-label flex items-center gap-1">
              <Phone className="w-3.5 h-3.5" /> Phone
            </dt>
            <dd className="col-span-2">{valOrUnavailable(c.phone)}</dd>
            <dt className="text-on-surface-variant font-label flex items-center gap-1">
              <Mail className="w-3.5 h-3.5" /> Email
            </dt>
            <dd className="col-span-2">
              {c.email ? (
                <a href={`mailto:${c.email.split(',')[0].trim()}`} className="text-primary hover:underline font-medium break-all">
                  {c.email}
                </a>
              ) : (
                <span className="text-on-surface-variant/70 italic">Unavailable</span>
              )}
            </dd>
            <dt className="text-on-surface-variant font-label flex items-center gap-1">
              <Globe className="w-3.5 h-3.5" /> Website
            </dt>
            <dd className="col-span-2">
              {c.website ? (
                <a
                  href={c.website}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-primary hover:underline font-medium break-all"
                >
                  {c.website}
                </a>
              ) : (
                <span className="text-on-surface-variant/70 italic">Unavailable</span>
              )}
            </dd>
          </dl>
        </div>
      </div>

      {/* Courses & Subjects List */}
      <div className="p-6 pb-2 flex items-center justify-between">
        <h4 className="font-headline text-lg font-bold text-on-surface">
          Offered Courses, Competitive Programs & Subjects ({courses.length})
        </h4>
      </div>
      <div className="divide-y divide-outline-variant/20">
        {loading && courses.length === 0 ? (
          <div className="p-12 text-center text-primary">
            <span className="material-symbols-outlined animate-spin text-3xl">progress_activity</span>
            <p className="mt-2 font-label">Loading courses...</p>
          </div>
        ) : courses.length === 0 ? (
          <div className="p-12 text-center">
            <BookOpen className="w-16 h-16 text-on-surface-variant/30 mx-auto mb-4" />
            <h4 className="font-headline text-lg font-semibold text-on-surface-variant mb-2">
              Course Information Unavailable
            </h4>
            <p className="text-on-surface-variant/70 font-body">
              {isEditor
                ? 'Click "Add Course" to add verified courses and subjects.'
                : 'Course details could not be verified publicly for this center yet.'}
            </p>
          </div>
        ) : (
          courses.map((course) => (
            <div key={course.id} className="p-6 hover:bg-surface-container-low/50 transition-colors">
              <div className="flex flex-col md:flex-row md:items-start md:justify-between gap-4">
                <div className="flex-1 space-y-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <h4 className="font-headline font-semibold text-on-surface text-lg">
                      {course.course_name}
                    </h4>
                    {course.exam_category && (
                      <span className="px-2.5 py-0.5 rounded-full bg-primary-container/15 text-primary text-[11px] font-label font-bold inline-flex items-center gap-1">
                        <Tag className="w-3 h-3" />
                        {course.exam_category}
                      </span>
                    )}
                    {course.mode && (
                      <span className="px-2.5 py-0.5 rounded-full bg-surface-container-high text-on-surface-variant text-[11px] font-label font-semibold">
                        {course.mode}
                      </span>
                    )}
                  </div>

                  {course.subjects && (
                    <p className="text-xs font-body text-on-surface">
                      <span className="font-label font-bold text-on-surface-variant">Subjects Covered: </span>
                      {course.subjects}
                    </p>
                  )}

                  {course.description && (
                    <p className="text-xs font-body text-on-surface-variant">
                      {course.description}
                    </p>
                  )}

                  <div className="flex flex-wrap items-center gap-4 text-xs font-label text-on-surface-variant pt-1">
                    {course.price !== null && course.price !== undefined ? (
                      <span className="flex items-center gap-1 font-semibold text-primary">
                        <IndianRupee className="w-3.5 h-3.5" />
                        {course.price.toLocaleString('en-IN')}
                      </span>
                    ) : (
                      <span className="italic text-on-surface-variant/75">
                        Fee not publicly disclosed
                      </span>
                    )}
                    {course.syllabus_url && (
                      <a
                        href={course.syllabus_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="flex items-center gap-1 text-primary hover:underline font-semibold"
                      >
                        <FileText className="w-3.5 h-3.5" />
                        View Syllabus
                      </a>
                    )}
                  </div>
                </div>
                {(isEditor || isAdmin) && (
                  <div className="flex items-center gap-2">
                    {isEditor && (
                      <button
                        onClick={() => handleEditCourse(course)}
                        className="p-2 rounded-lg text-on-surface-variant hover:text-primary hover:bg-surface-container-high transition-colors"
                        title="Edit"
                      >
                        <Edit2 className="w-5 h-5" />
                      </button>
                    )}
                    {isAdmin && (
                      <button
                        onClick={() => handleDeleteCourse(course.id)}
                        className="p-2 rounded-lg text-on-surface-variant hover:text-error hover:bg-error/10 transition-colors"
                        title="Delete"
                      >
                        <Trash2 className="w-5 h-5" />
                      </button>
                    )}
                  </div>
                )}
              </div>
            </div>
          ))
        )}
      </div>

      {/* Add/Edit Course Modal */}
      {courseModalOpen && (
        <AddCourseModal
          isOpen={courseModalOpen}
          onClose={() => {
            setCourseModalOpen(false);
            setEditingCourse(null);
          }}
          onSuccess={handleCourseSaved}
          coachingId={c.id}
          initialData={editingCourse}
        />
      )}
    </div>
  );
};

export default CoachingDetailPanel;
