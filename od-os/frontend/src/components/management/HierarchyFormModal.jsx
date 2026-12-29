import React, { useState, useEffect } from 'react';
import Modal from '../common/Modal';
import { hierarchyApi } from '../../api/hierarchyApi';
import { institutionApi } from '../../api/institutionApi';
import CollegePicker from '../common/CollegePicker';

// Clean degree / course names organized by academic stream
const COURSE_OPTIONS = [
  // Undergraduate Degrees
  { value: "B.Tech", label: "B.Tech (Bachelor of Technology)", stream: "Undergraduate Degrees" },
  { value: "B.Sc", label: "B.Sc (Bachelor of Science)", stream: "Undergraduate Degrees" },
  { value: "BCA", label: "BCA (Bachelor of Computer Applications)", stream: "Undergraduate Degrees" },
  { value: "B.Com", label: "B.Com (Bachelor of Commerce)", stream: "Undergraduate Degrees" },
  { value: "B.A", label: "B.A (Bachelor of Arts)", stream: "Undergraduate Degrees" },
  { value: "BBA", label: "BBA (Bachelor of Business Administration)", stream: "Undergraduate Degrees" },
  { value: "BBM", label: "BBM (Bachelor of Business Management)", stream: "Undergraduate Degrees" },
  { value: "B.Pharm", label: "B.Pharm (Bachelor of Pharmacy)", stream: "Undergraduate Degrees" },
  { value: "B.Arch", label: "B.Arch (Bachelor of Architecture)", stream: "Undergraduate Degrees" },
  { value: "B.Ed", label: "B.Ed (Bachelor of Education)", stream: "Undergraduate Degrees" },
  { value: "MBBS", label: "MBBS (Medicine & Surgery)", stream: "Undergraduate Degrees" },
  { value: "BDS", label: "BDS (Dental Surgery)", stream: "Undergraduate Degrees" },
  { value: "B.Sc Nursing", label: "B.Sc Nursing", stream: "Undergraduate Degrees" },
  { value: "BAMS", label: "BAMS (Ayurvedic Medicine)", stream: "Undergraduate Degrees" },
  { value: "BHMS", label: "BHMS (Homoeopathic Medicine)", stream: "Undergraduate Degrees" },
  { value: "BPT", label: "BPT (Physiotherapy)", stream: "Undergraduate Degrees" },
  { value: "LL.B", label: "LL.B (Bachelor of Laws)", stream: "Undergraduate Degrees" },
  { value: "Diploma / Polytechnic", label: "Diploma / Polytechnic", stream: "Undergraduate Degrees" },

  // Postgraduate Degrees
  { value: "MCA", label: "MCA (Master of Computer Applications)", stream: "Postgraduate Degrees" },
  { value: "M.Tech", label: "M.Tech (Master of Technology)", stream: "Postgraduate Degrees" },
  { value: "M.Sc", label: "M.Sc (Master of Science)", stream: "Postgraduate Degrees" },
  { value: "MBA", label: "MBA (Master of Business Administration)", stream: "Postgraduate Degrees" },
  { value: "M.Com", label: "M.Com (Master of Commerce)", stream: "Postgraduate Degrees" },
  { value: "M.A", label: "M.A (Master of Arts)", stream: "Postgraduate Degrees" },
  { value: "M.Pharm", label: "M.Pharm (Master of Pharmacy)", stream: "Postgraduate Degrees" },
  { value: "LL.M", label: "LL.M (Master of Laws)", stream: "Postgraduate Degrees" },
  { value: "M.Ed", label: "M.Ed (Master of Education)", stream: "Postgraduate Degrees" },
  { value: "Ph.D", label: "Ph.D (Doctor of Philosophy)", stream: "Postgraduate Degrees" },
];

// Branch / Specialization presets organized by stream
const BRANCH_SUGGESTIONS = [
  // Engineering & Technology Branches
  { value: "Computer Science & Engineering (CSE)", label: "Computer Science & Engineering (CSE)", stream: "Engineering & Technology" },
  { value: "Information Technology (IT)", label: "Information Technology (IT)", stream: "Engineering & Technology" },
  { value: "Artificial Intelligence & Machine Learning (AI & ML)", label: "AI & ML", stream: "Engineering & Technology" },
  { value: "Data Science (DS)", label: "Data Science (DS)", stream: "Engineering & Technology" },
  { value: "Electronics & Telecommunication Engineering (ETC / ECE)", label: "Electronics & Telecommunication (ETC / ECE)", stream: "Engineering & Technology" },
  { value: "Electrical Engineering (EE)", label: "Electrical Engineering (EE)", stream: "Engineering & Technology" },
  { value: "Electrical & Electronics Engineering (EEE)", label: "Electrical & Electronics (EEE)", stream: "Engineering & Technology" },
  { value: "Mechanical Engineering (ME)", label: "Mechanical Engineering (ME)", stream: "Engineering & Technology" },
  { value: "Civil Engineering (CE)", label: "Civil Engineering (CE)", stream: "Engineering & Technology" },
  { value: "Chemical Engineering", label: "Chemical Engineering", stream: "Engineering & Technology" },
  { value: "Metallurgical Engineering", label: "Metallurgical Engineering", stream: "Engineering & Technology" },
  { value: "Biotechnology Engineering", label: "Biotechnology Engineering", stream: "Engineering & Technology" },
  { value: "Automobile Engineering", label: "Automobile Engineering", stream: "Engineering & Technology" },
  { value: "Aerospace Engineering", label: "Aerospace Engineering", stream: "Engineering & Technology" },

  // Science Branches
  { value: "Computer Science", label: "Computer Science", stream: "Science" },
  { value: "Information Technology", label: "Information Technology", stream: "Science" },
  { value: "Physics", label: "Physics", stream: "Science" },
  { value: "Chemistry", label: "Chemistry", stream: "Science" },
  { value: "Mathematics", label: "Mathematics", stream: "Science" },
  { value: "Botany", label: "Botany", stream: "Science" },
  { value: "Zoology", label: "Zoology", stream: "Science" },
  { value: "Geology", label: "Geology", stream: "Science" },
  { value: "Biotechnology", label: "Biotechnology", stream: "Science" },
  { value: "Microbiology", label: "Microbiology", stream: "Science" },
  { value: "Statistics", label: "Statistics", stream: "Science" },
  { value: "Electronics", label: "Electronics", stream: "Science" },
  { value: "Environmental Science", label: "Environmental Science", stream: "Science" },

  // Arts & Humanities Branches
  { value: "Economics", label: "Economics", stream: "Arts & Humanities" },
  { value: "Political Science", label: "Political Science", stream: "Arts & Humanities" },
  { value: "History", label: "History", stream: "Arts & Humanities" },
  { value: "English", label: "English", stream: "Arts & Humanities" },
  { value: "Odia", label: "Odia", stream: "Arts & Humanities" },
  { value: "Hindi", label: "Hindi", stream: "Arts & Humanities" },
  { value: "Sanskrit", label: "Sanskrit", stream: "Arts & Humanities" },
  { value: "Sociology", label: "Sociology", stream: "Arts & Humanities" },
  { value: "Philosophy", label: "Philosophy", stream: "Arts & Humanities" },
  { value: "Psychology", label: "Psychology", stream: "Arts & Humanities" },
  { value: "Geography", label: "Geography", stream: "Arts & Humanities" },
  { value: "Education", label: "Education", stream: "Arts & Humanities" },
  { value: "Journalism & Mass Communication", label: "Journalism & Mass Communication", stream: "Arts & Humanities" },

  // Commerce & Management Branches
  { value: "Accounting & Finance", label: "Accounting & Finance", stream: "Commerce & Management" },
  { value: "Marketing Management", label: "Marketing Management", stream: "Commerce & Management" },
  { value: "Financial Management", label: "Financial Management", stream: "Commerce & Management" },
  { value: "Human Resource Management (HR)", label: "Human Resource Management (HR)", stream: "Commerce & Management" },
  { value: "Operations & Supply Chain", label: "Operations & Supply Chain", stream: "Commerce & Management" },
  { value: "Banking & Insurance", label: "Banking & Insurance", stream: "Commerce & Management" },
  { value: "General Management", label: "General Management", stream: "Commerce & Management" },
];

// Group branches by stream for optgroup
const BRANCHES_BY_STREAM = BRANCH_SUGGESTIONS.reduce((acc, branch) => {
  if (!acc[branch.stream]) acc[branch.stream] = [];
  acc[branch.stream].push({ value: branch.value, label: branch.label });
  return acc;
}, {});

// Group courses by stream for optgroup
const COURSES_BY_STREAM = COURSE_OPTIONS.reduce((acc, course) => {
  if (!acc[course.stream]) acc[course.stream] = [];
  acc[course.stream].push({ value: course.value, label: course.label });
  return acc;
}, {});

const HierarchyFormModal = ({ isOpen, onClose, entityType, initialData, onSuccess }) => {
  const [formData, setFormData] = useState({});
  const [states, setStates] = useState([]);
  const [districts, setDistricts] = useState([]);
  const [types, setTypes] = useState([]);
  const [courses, setCourses] = useState([]);
  const [branches, setBranches] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (initialData) {
      // an institution only stores its district; derive the state so both dropdowns show the saved values
      const stateOfDistrict = initialData.district?.state_id ?? initialData.district?.state?.id;
      let nextData = entityType === 'institution' && stateOfDistrict ? { ...initialData, state_id: stateOfDistrict } : { ...initialData };

      setFormData(nextData);
      if (entityType === 'institution' && stateOfDistrict) {
        hierarchyApi.getDistricts(stateOfDistrict).then(setDistricts).catch(console.error);
      }
    } else {
      setFormData({});
    }
  }, [initialData, entityType, isOpen]);

  useEffect(() => {
    const loadParents = async () => {
      try {
        if (entityType === 'district' || entityType === 'institution') {
          const s = await hierarchyApi.getStates();
          setStates(s);
        }
        if (entityType === 'institution') {
          const t = await hierarchyApi.getInstitutionTypes();
          setTypes(t);
        }
      } catch (err) {
        console.error("Error loading modal dropdown options:", err);
      }
    };
    if (isOpen) loadParents();
  }, [isOpen, entityType]);

  // only the chosen college's courses and branches are loaded
  useEffect(() => {
    let cancelled = false;
    const id = formData.institution_id;
    setCourses([]);
    setBranches([]);
    if (!isOpen || !id || !['branch', 'academicYear'].includes(entityType)) return undefined;
    Promise.all([
      hierarchyApi.getCourses(id),
      entityType === 'academicYear' ? hierarchyApi.getBranches(undefined, { institution_id: id }) : [],
    ])
      .then(([c, b]) => {
        if (cancelled) return;
        setCourses(c);
        setBranches(b);
      })
      .catch((err) => console.error('Error loading modal dropdown options:', err));
    return () => { cancelled = true; };
  }, [isOpen, entityType, formData.institution_id]);

  // Handle state change for district loading in institution modal
  const handleStateChangeInInst = async (stateId) => {
    setFormData((prev) => ({ ...prev, state_id: stateId, district_id: '' }));
    if (stateId) {
      const d = await hierarchyApi.getDistricts(stateId);
      setDistricts(d);
    }
  };

  const isCustom = (options) =>
    Boolean(formData.custom || (formData.name && !options.some((o) => o.value === formData.name)));
  const isCustomCourse = isCustom(COURSE_OPTIONS);
  const isCustomBranch = isCustom(BRANCH_SUGGESTIONS);
  const pickName = (value) =>
    setFormData((prev) => ({ ...prev, custom: value === '__custom__', name: value === '__custom__' ? '' : value }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      if (entityType === 'state') {
        if (formData.id) await hierarchyApi.updateState(formData.id, formData);
        else await hierarchyApi.createState(formData);
      } else if (entityType === 'district') {
        if (formData.id) await hierarchyApi.updateDistrict(formData.id, formData);
        else await hierarchyApi.createDistrict(formData);
      } else if (entityType === 'institutionType') {
        if (formData.id) await hierarchyApi.updateInstitutionType(formData.id, formData);
        else await hierarchyApi.createInstitutionType(formData);
      } else if (entityType === 'institution') {
        if (formData.id) await institutionApi.updateInstitution(formData.id, formData);
        else await institutionApi.createInstitution(formData);
      } else if (entityType === 'course') {
        if (formData.id) await hierarchyApi.updateCourse(formData.id, formData);
        else await hierarchyApi.createCourse(formData);
      } else if (entityType === 'branch') {
        if (formData.id) await hierarchyApi.updateBranch(formData.id, formData);
        else await hierarchyApi.createBranch(formData);
      } else if (entityType === 'academicYear') {
        const payload = {
          year_label: formData.year_label,
          total_seats: parseInt(formData.total_seats || 0),
          student_strength: parseInt(formData.student_strength || 0),
          branch_id: parseInt(formData.branch_id),
          college_name: formData.college_name || null,
        };
        if (formData.id) await hierarchyApi.updateAcademicYear(formData.id, payload);
        else await hierarchyApi.createAcademicYear(payload);
      }
      onSuccess();
      onClose();
    } catch (err) {
      console.error(err);
      const detail = err.response?.data?.detail;
      setError(
        typeof detail === 'string' ? detail
        : Array.isArray(detail) ? detail.map((d) => d.msg).join(', ')
        : !err.response ? `Cannot reach the server (${err.message}). Please try again.`
        : `Operation failed (HTTP ${err.response.status})`
      );
    } finally {
      setLoading(false);
    }
  };

  const titles = {
    state: "State",
    district: "District",
    institutionType: "Institution Type",
    institution: "Institution",
    course: "Course",
    branch: "Branch",
    academicYear: "Academic Year",
  };

  return (
    <Modal isOpen={isOpen} onClose={onClose} title={`${formData.id ? 'Edit' : 'Add New'} ${titles[entityType] || ''}`}>
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && <div className="p-3 rounded-xl bg-error/10 text-error text-sm font-body">{error}</div>}

        {/* State Form */}
        {entityType === 'state' && (
          <div>
            <label className="block text-sm font-label font-semibold text-on-surface mb-1">State Name</label>
            <input
              type="text"
              required
              value={formData.name || ''}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
              placeholder="e.g. California, Texas..."
              className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
            />
          </div>
        )}

        {/* District Form */}
        {entityType === 'district' && (
          <>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Select State</label>
              <select
                required
                value={formData.state_id || ''}
                onChange={(e) => setFormData({ ...formData, state_id: parseInt(e.target.value) })}
                className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
              >
                <option value="">Select State...</option>
                {states.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">District Name</label>
              <input
                type="text"
                required
                value={formData.name || ''}
                onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                placeholder="e.g. Los Angeles, Austin..."
                className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
              />
            </div>
          </>
        )}

        {/* Institution Type Form */}
        {entityType === 'institutionType' && (
          <div>
            <label className="block text-sm font-label font-semibold text-on-surface mb-1">Type Name</label>
            <input
              type="text"
              required
              value={formData.name || ''}
              onChange={(e) => setFormData({ ...formData, name: e.target.value })}
              placeholder="e.g. College, University, High School..."
              className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
            />
          </div>
        )}

        {/* Institution Form */}
        {entityType === 'institution' && (
          <>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Institution Name</label>
              <input
                type="text"
                required
                value={formData.name || ''}
                onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                placeholder="e.g. Stanford University..."
                className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Select State</label>
              <select
                value={formData.state_id || ''}
                onChange={(e) => handleStateChangeInInst(e.target.value)}
                className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
              >
                <option value="">Select State...</option>
                {states.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Select District</label>
              <select
                required
                value={formData.district_id || ''}
                onChange={(e) => setFormData({ ...formData, district_id: parseInt(e.target.value) })}
                className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
              >
                <option value="">Select District...</option>
                {districts.map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Institution Type</label>
              <select
                required
                value={formData.institution_type_id || ''}
                onChange={(e) => setFormData({ ...formData, institution_type_id: parseInt(e.target.value) })}
                className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
              >
                <option value="">Select Type...</option>
                {types.map((t) => (
                  <option key={t.id} value={t.id}>{t.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Address</label>
              <textarea
                value={formData.address || ''}
                onChange={(e) => setFormData({ ...formData, address: e.target.value })}
                placeholder="Campus address..."
                className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
                rows="2"
              />
            </div>
          </>
        )}

        {/* Course Form */}
        {entityType === 'course' && (
          <>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Select Institution</label>
              <CollegePicker
                required
                value={formData.institution_id}
                placeholder="Select Institution..."
                onChange={(c) => setFormData((prev) => ({ ...prev, institution_id: c ? c.id : '' }))}
              />
            </div>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Course Name</label>
              <select
                required
                value={isCustomCourse ? '__custom__' : formData.name || ''}
                onChange={(e) => pickName(e.target.value)}
                className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
              >
                <option value="">Select Course...</option>
                {Object.entries(COURSES_BY_STREAM).map(([stream, courses]) => (
                  <optgroup key={stream} label={stream}>
                    {courses.map((c) => (
                      <option key={c.value} value={c.value}>{c.label}</option>
                    ))}
                  </optgroup>
                ))}
                <option value="__custom__">Other (Custom Entry)</option>
              </select>
            </div>
            {isCustomCourse && (
              <div>
                <label className="block text-sm font-label font-semibold text-on-surface mb-1">Custom Course Name</label>
                <input
                  type="text"
                  required
                  value={formData.name || ''}
                  onChange={(e) => setFormData({ ...formData, custom: true, name: e.target.value })}
                  placeholder="Enter custom course name..."
                  className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
                />
              </div>
            )}
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Description</label>
              <textarea
                value={formData.description || ''}
                onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
                rows="2"
              />
            </div>
          </>
        )}

        {/* Branch Form */}
        {entityType === 'branch' && (
          <>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">
                Select College / Institution
              </label>
              <CollegePicker
                value={formData.institution_id}
                placeholder="Select the college first..."
                onChange={(c) => setFormData((prev) => ({ ...prev, institution_id: c ? c.id : '', course_id: '' }))}
              />
            </div>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Select Course</label>
              <select
                required
                value={formData.course_id || ''}
                onChange={(e) => setFormData((prev) => ({ ...prev, course_id: parseInt(e.target.value) }))}
                className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
              >
                <option value="">Select Course...</option>
                {courses.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Branch Name</label>
              <select
                value={isCustomBranch ? '__custom__' : formData.name || ''}
                onChange={(e) => pickName(e.target.value)}
                className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm mb-2"
              >
                <option value="">Select Suggested Branch...</option>
                {Object.entries(BRANCHES_BY_STREAM).map(([stream, list]) => (
                  <optgroup key={stream} label={stream}>
                    {list.map((b) => (
                      <option key={b.value} value={b.value}>{b.label}</option>
                    ))}
                  </optgroup>
                ))}
                <option value="__custom__">Other (Custom Branch Name)</option>
              </select>
              {isCustomBranch && (
                <input
                  type="text"
                  required
                  value={formData.name || ''}
                  onChange={(e) => setFormData({ ...formData, custom: true, name: e.target.value })}
                  placeholder="e.g. Computer Science, Mechanical..."
                  className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
                />
              )}
            </div>
          </>
        )}

        {/* Academic Year Form */}
        {entityType === 'academicYear' && (
          <>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">
                Select College / Institution
              </label>
              <CollegePicker
                value={formData.institution_id}
                placeholder="Select the college first..."
                onChange={(c) => setFormData((prev) => ({
                  ...prev,
                  college_name: c?.name || '',
                  institution_id: c ? c.id : '',
                  // Clear branch selection if switching college
                  branch_id: ''
                }))}
              />
            </div>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Select Branch</label>
              <select
                required
                value={formData.branch_id || ''}
                onChange={(e) => setFormData((prev) => ({ ...prev, branch_id: parseInt(e.target.value) }))}
                className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
              >
                <option value="">Select Branch...</option>
                {branches.map((b) => (
                  <option key={b.id} value={b.id}>{[b.name, b.course_name].filter(Boolean).join(' • ')}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Year Label</label>
              <input
                type="text"
                required
                value={formData.year_label || ''}
                onChange={(e) => setFormData({ ...formData, year_label: e.target.value })}
                placeholder="e.g. 1st Year, 2nd Year..."
                className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
              />
            </div>
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-label font-semibold text-on-surface mb-1">Total Seats</label>
                <input
                  type="number"
                  min="0"
                  required
                  value={formData.total_seats ?? ''}
                  onChange={(e) => setFormData({ ...formData, total_seats: e.target.value })}
                  placeholder="e.g. 60"
                  className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
                />
              </div>
              <div>
                <label className="block text-sm font-label font-semibold text-on-surface mb-1">Student Strength</label>
                <input
                  type="number"
                  min="0"
                  required
                  value={formData.student_strength ?? ''}
                  onChange={(e) => setFormData({ ...formData, student_strength: e.target.value })}
                  placeholder="e.g. 58"
                  className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
                />
              </div>
            </div>
          </>
        )}

        <div className="pt-4 flex justify-end gap-3">
          <button
            type="button"
            onClick={onClose}
            className="px-5 py-2.5 rounded-xl border border-outline-variant/40 text-on-surface-variant font-label text-sm font-semibold hover:bg-surface-container-low"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={loading}
            className="px-6 py-2.5 rounded-xl bg-primary text-on-primary font-label text-sm font-semibold hover:bg-primary-container transition-colors shadow-sm"
          >
            {loading ? 'Saving...' : 'Save Record'}
          </button>
        </div>
      </form>
    </Modal>
  );
};

export default HierarchyFormModal;
