import React, { useState, useEffect, useMemo, useRef } from 'react';
import { catalogApi } from '../../api/catalogApi';
import Modal from '../common/Modal';
import InstitutionSelector from '../common/InstitutionSelector';
import { hierarchyApi } from '../../api/hierarchyApi';
import { institutionApi } from '../../api/institutionApi';

const COURSE_OPTIONS = [
  { value: "B.Tech", label: "B.Tech (Bachelor of Technology)", stream: "Undergraduate Degrees" },
  { value: "B.Sc", label: "B.Sc (Bachelor of Science)", stream: "Undergraduate Degrees" },
  { value: "BCA", label: "BCA (Bachelor of Computer Applications)", stream: "Undergraduate Degrees" },
  { value: "B.Com", label: "B.Com (Bachelor of Commerce)", stream: "Undergraduate Degrees" },
  { value: "B.A", label: "B.A (Bachelor of Arts)", stream: "Undergraduate Degrees" },
  { value: "BBA", label: "BBA (Bachelor of Business Administration)", stream: "Undergraduate Degrees" },
  { value: "B.Pharm", label: "B.Pharm (Bachelor of Pharmacy)", stream: "Undergraduate Degrees" },
  { value: "B.Arch", label: "B.Arch (Bachelor of Architecture)", stream: "Undergraduate Degrees" },
  { value: "B.Ed", label: "B.Ed (Bachelor of Education)", stream: "Undergraduate Degrees" },
  { value: "MBBS", label: "MBBS (Medicine & Surgery)", stream: "Undergraduate Degrees" },
  { value: "BDS", label: "BDS (Dental Surgery)", stream: "Undergraduate Degrees" },
  { value: "B.Sc Nursing", label: "B.Sc Nursing", stream: "Undergraduate Degrees" },
  { value: "LL.B", label: "LL.B (Bachelor of Laws)", stream: "Undergraduate Degrees" },
  { value: "Diploma / Polytechnic", label: "Diploma / Polytechnic", stream: "Undergraduate Degrees" },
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

const BRANCH_SUGGESTIONS = [
  { value: "Computer Science & Engineering (CSE)", label: "Computer Science & Engineering (CSE)", stream: "Engineering & Technology" },
  { value: "Information Technology (IT)", label: "Information Technology (IT)", stream: "Engineering & Technology" },
  { value: "Artificial Intelligence & Machine Learning (AI & ML)", label: "AI & ML", stream: "Engineering & Technology" },
  { value: "Data Science (DS)", label: "Data Science (DS)", stream: "Engineering & Technology" },
  { value: "Electronics & Telecommunication Engineering (ETC / ECE)", label: "Electronics & Telecommunication (ETC / ECE)", stream: "Engineering & Technology" },
  { value: "Electrical Engineering (EE)", label: "Electrical Engineering (EE)", stream: "Engineering & Technology" },
  { value: "Electrical & Electronics Engineering (EEE)", label: "Electrical & Electronics (EEE)", stream: "Engineering & Technology" },
  { value: "Mechanical Engineering (ME)", label: "Mechanical Engineering (ME)", stream: "Engineering & Technology" },
  { value: "Civil Engineering (CE)", label: "Civil Engineering (CE)", stream: "Engineering & Technology" },
  { value: "Computer Science", label: "Computer Science", stream: "Science" },
  { value: "Physics", label: "Physics", stream: "Science" },
  { value: "Chemistry", label: "Chemistry", stream: "Science" },
  { value: "Mathematics", label: "Mathematics", stream: "Science" },
  { value: "Botany", label: "Botany", stream: "Science" },
  { value: "Zoology", label: "Zoology", stream: "Science" },
  { value: "Biotechnology", label: "Biotechnology", stream: "Science" },
  { value: "Economics", label: "Economics", stream: "Arts & Humanities" },
  { value: "Political Science", label: "Political Science", stream: "Arts & Humanities" },
  { value: "History", label: "History", stream: "Arts & Humanities" },
  { value: "English", label: "English", stream: "Arts & Humanities" },
  { value: "Odia", label: "Odia", stream: "Arts & Humanities" },
  { value: "Accounting & Finance", label: "Accounting & Finance", stream: "Commerce & Management" },
  { value: "Marketing Management", label: "Marketing Management", stream: "Commerce & Management" },
  { value: "Financial Management", label: "Financial Management", stream: "Commerce & Management" },
  { value: "Human Resource Management (HR)", label: "Human Resource Management (HR)", stream: "Commerce & Management" },
  { value: "General Management", label: "General Management", stream: "Commerce & Management" },
];

const BRANCHES_BY_STREAM = BRANCH_SUGGESTIONS.reduce((acc, b) => {
  (acc[b.stream] = acc[b.stream] || []).push(b);
  return acc;
}, {});

const COURSES_BY_STREAM = COURSE_OPTIONS.reduce((acc, c) => {
  (acc[c.stream] = acc[c.stream] || []).push(c);
  return acc;
}, {});

const VERIFICATION_OPTIONS = ['Verified', 'Pending Verification', 'Unverified', 'Outdated'];
const LEVEL_OPTIONS = ['UG', 'PG', 'Diploma', 'Doctoral', 'Integrated / Dual Degree', 'Post Diploma', 'Certificate', 'Other'];
const ENTITY_ALIASES = {
  institutions: 'institution',
  institution: 'institution',
  cities: 'district',
  districts: 'district',
  district: 'district',
  states: 'state',
  state: 'state',
  types: 'institutionType',
  institution_types: 'institutionType',
  institutionType: 'institutionType',
  courses: 'course',
  course: 'course',
  branches: 'branch',
  branch: 'branch',
  years: 'academicYear',
  academicYear: 'academicYear',
};

const emptyMappedCourse = (year = '2026-27') => ({
  course_name: '',
  program_level: 'UG',
  stream: '',
  branch_specialization: '',
  duration: '',
  academic_year: year,
  approved_intake: '',
  enrolled_students: '',
  sync_to_course_matrix: true,
});

const inputCls =
  'w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-3.5 py-2.5 text-sm text-on-surface focus:outline-none focus:ring-2 focus:ring-primary';

const HierarchyFormModal = ({ isOpen, onClose, entityType: rawEntityType, initialData, onSuccess }) => {
  const entityType = ENTITY_ALIASES[rawEntityType] || rawEntityType;
  const [formData, setFormData] = useState({});
  const [mappedCourses, setMappedCourses] = useState([]);
  const [existingPrograms, setExistingPrograms] = useState([]);
  const [states, setStates] = useState([]);
  const [districts, setDistricts] = useState([]);
  const [types, setTypes] = useState([]);
  const [coursesOverview, setCoursesOverview] = useState([]);
  const [branchesOverview, setBranchesOverview] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [sessions, setSessions] = useState([]);
  const [courseNames, setCourseNames] = useState([]);
  const errorRef = useRef(null);

  // The form is tall: bring a save error into view.
  useEffect(() => {
    if (error) errorRef.current?.scrollIntoView({ block: 'nearest' });
  }, [error]);

  useEffect(() => {
    if (!isOpen) return;
    setMappedCourses([]);
    setExistingPrograms([]);
    if (initialData) {
      const stateOfDistrict = initialData.district?.state_id ?? initialData.district?.state?.id ?? initialData.state_id;
      const nextData = {
        ...initialData,
        ...(entityType === 'institution' && stateOfDistrict ? { state_id: stateOfDistrict } : {}),
        ...(entityType === 'institution' && !initialData.academic_year ? { academic_year: '2026-27' } : {}),
        ...(entityType === 'institution' && !initialData.verification_status ? { verification_status: 'Pending Verification' } : {}),
        custom_name: '',
      };

      if (entityType === 'branch' && initialData.course_id && coursesOverview.length > 0) {
        const c = coursesOverview.find((x) => x.id === initialData.course_id);
        if (c?.institution_id) nextData.institution_id = c.institution_id;
      }
      if (entityType === 'academicYear' && initialData.branch_id && branchesOverview.length > 0) {
        const b = branchesOverview.find((x) => x.id === initialData.branch_id);
        if (b?.institution_id) nextData.institution_id = b.institution_id;
        if (b?.institution_name && !nextData.college_name) nextData.college_name = b.institution_name;
      }
      setFormData(nextData);
      if (entityType === 'institution' && stateOfDistrict) {
        hierarchyApi.getDistricts(stateOfDistrict).then(setDistricts).catch(console.error);
      }
      if (entityType === 'institution' && initialData.id) {
        institutionApi.getInstitutionDetail(initialData.id)
          .then((detail) => setExistingPrograms(detail?.programs || []))
          .catch(() => setExistingPrograms([]));
      }
    } else {
      setFormData(
        entityType === 'institution'
          ? { academic_year: '2026-27', verification_status: 'Pending Verification', data_source: 'Manual Entry', custom_name: '' }
          : { custom_name: '' }
      );
    }
    setError(null);
  }, [initialData, entityType, isOpen, coursesOverview.length, branchesOverview.length]);

  useEffect(() => {
    const loadParents = async () => {
      try {
        if (entityType === 'district' || entityType === 'institution') {
          setStates(await hierarchyApi.getStates());
        }
        if (entityType === 'institution') {
          setTypes(await hierarchyApi.getInstitutionTypes());
        }
        if (entityType === 'branch' || entityType === 'academicYear') {
          setCoursesOverview(await hierarchyApi.getCoursesOverview());
        }
        if (entityType === 'institution') {
          setCourseNames((await catalogApi.courses({ limit: 200 })).items);
        }
        if (entityType === 'academicYear') {
          setSessions(await catalogApi.sessions());
          setBranchesOverview(await hierarchyApi.getBranchesOverview());
        }
      } catch (err) {
        console.error('Error loading modal dropdown options:', err);
      }
    };
    if (isOpen) loadParents();
  }, [isOpen, entityType]);

  const availableCoursesForBranch = useMemo(() => {
    if (!formData.institution_id) return coursesOverview;
    return coursesOverview.filter((c) => c.institution_id === Number(formData.institution_id));
  }, [coursesOverview, formData.institution_id]);

  const availableBranchesForYear = useMemo(() => {
    if (!formData.institution_id && !formData.college_name) return branchesOverview;
    return branchesOverview.filter((b) => {
      if (formData.institution_id && b.institution_id === Number(formData.institution_id)) return true;
      if (formData.college_name && b.institution_name) {
        return b.institution_name.toLowerCase() === formData.college_name.toLowerCase();
      }
      return false;
    });
  }, [branchesOverview, formData.institution_id, formData.college_name]);

  const handleStateChangeInInst = async (stateId) => {
    setFormData((prev) => ({ ...prev, state_id: stateId, district_id: '' }));
    if (stateId) {
      const d = await hierarchyApi.getDistricts(stateId);
      setDistricts(d);
    } else {
      setDistricts([]);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      if (entityType === 'state') {
        const payload = {
          name: formData.name,
          is_union_territory: Boolean(formData.is_union_territory),
          lgd_code: formData.lgd_code || null,
        };
        if (formData.id) await hierarchyApi.updateState(formData.id, payload);
        else await hierarchyApi.createState(payload);
      } else if (entityType === 'district') {
        const payload = {
          name: formData.name,
          state_id: parseInt(formData.state_id, 10),
          lgd_code: formData.lgd_code || null,
        };
        if (formData.id) await hierarchyApi.updateDistrict(formData.id, payload);
        else await hierarchyApi.createDistrict(payload);
      } else if (entityType === 'institutionType') {
        const payload = {
          name: formData.name,
          category: formData.category || null,
          regulatory_body: formData.regulatory_body || null,
        };
        if (formData.id) await hierarchyApi.updateInstitutionType(formData.id, payload);
        else await hierarchyApi.createInstitutionType(payload);
      } else if (entityType === 'institution') {
        const validMapped = mappedCourses
          .filter((mc) => mc.course_name && mc.course_name.trim())
          .map((mc) => ({
            course_name: mc.course_name.trim(),
            program_level: mc.program_level || 'UG',
            stream: mc.stream?.trim() || null,
            branch_specialization: mc.branch_specialization?.trim() || null,
            duration: mc.duration?.trim() || null,
            academic_year: mc.academic_year?.trim() || formData.academic_year || '2026-27',
            approved_intake: mc.approved_intake !== '' && mc.approved_intake != null ? parseInt(mc.approved_intake, 10) : null,
            enrolled_students: mc.enrolled_students !== '' && mc.enrolled_students != null ? parseInt(mc.enrolled_students, 10) : null,
            verification_status: formData.verification_status || 'Pending Verification',
            data_source: formData.data_source || 'Manual Entry',
            sync_to_course_matrix: mc.sync_to_course_matrix !== false,
          }));
        const payload = {
          name: formData.name,
          district_id: parseInt(formData.district_id, 10),
          institution_type_id: parseInt(formData.institution_type_id, 10),
          address: formData.address || null,
          city: formData.city || null,
          pin_code: formData.pin_code || null,
          phone: formData.phone || null,
          email: formData.email || null,
          website: formData.website || null,
          affiliating_university: formData.affiliating_university || null,
          aishe_code: formData.aishe_code || null,
          aicte_id: formData.aicte_id || null,
          management_type: formData.management_type || null,
          established_year: formData.established_year || null,
          location_type: formData.location_type || null,
          academic_year: formData.academic_year || '2026-27',
          verification_status: formData.verification_status || 'Pending Verification',
          data_source: formData.data_source || 'Manual Entry',
          ...(validMapped.length > 0 ? { mapped_courses: validMapped } : {}),
        };
        if (formData.id) await institutionApi.updateInstitution(formData.id, payload);
        else await institutionApi.createInstitution(payload);
      } else if (entityType === 'course') {
        const payload = {
          name: formData.name === '__custom__' ? formData.custom_name : formData.name,
          description: formData.description || null,
          institution_id: parseInt(formData.institution_id, 10),
        };
        if (formData.id) await hierarchyApi.updateCourse(formData.id, payload);
        else await hierarchyApi.createCourse(payload);
      } else if (entityType === 'branch') {
        const payload = {
          name: formData.name === '__custom__' ? formData.custom_name : formData.name,
          course_id: parseInt(formData.course_id, 10),
        };
        if (formData.id) await hierarchyApi.updateBranch(formData.id, payload);
        else await hierarchyApi.createBranch(payload);
      } else if (entityType === 'academicYear') {
        const payload = {
          year_label: formData.year_label,
          total_seats: parseInt(formData.total_seats || 0, 10),
          student_strength: parseInt(formData.student_strength || 0, 10),
          branch_id: parseInt(formData.branch_id, 10),
          college_name: formData.college_name || null,
          session_id: formData.session_id ? parseInt(formData.session_id, 10) : null,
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
        typeof detail === 'string'
          ? detail
          : Array.isArray(detail)
          ? detail.map((d) => d.msg).join(', ')
          : !err.response
          ? `Cannot reach the server (${err.message}). Please try again.`
          : `Operation failed (HTTP ${err.response.status})`
      );
    } finally {
      setLoading(false);
    }
  };

  const titles = {
    state: 'State / Union Territory',
    district: 'District / City',
    institutionType: 'Institution Type',
    institution: 'Institution',
    course: 'College Course',
    branch: 'Branch / Specialization',
    academicYear: 'Academic Year',
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={`${formData.id ? 'Edit' : 'Add New'} ${titles[entityType] || ''}`}
      maxWidth={entityType === 'institution' ? 'max-w-3xl' : 'max-w-lg'}
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && <div ref={errorRef} role="alert" className="p-3 rounded-xl bg-error/10 text-error text-sm font-body">{error}</div>}

        {/* State Form */}
        {entityType === 'state' && (
          <>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">State / UT Name</label>
              <input
                type="text"
                required
                value={formData.name || ''}
                onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                placeholder="e.g. Odisha, Maharashtra, Chandigarh..."
                className={inputCls}
              />
            </div>
            <div className="grid grid-cols-2 gap-3 items-center">
              <div>
                <label className="block text-xs font-label font-semibold text-on-surface mb-1">LGD Code (Optional)</label>
                <input
                  type="text"
                  value={formData.lgd_code || ''}
                  onChange={(e) => setFormData({ ...formData, lgd_code: e.target.value })}
                  placeholder="e.g. 21"
                  className={inputCls}
                />
              </div>
              <label className="flex items-center gap-2 text-sm font-label text-on-surface pt-5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={Boolean(formData.is_union_territory)}
                  onChange={(e) => setFormData({ ...formData, is_union_territory: e.target.checked })}
                  className="w-4 h-4 rounded text-primary"
                />
                Union Territory (UT)
              </label>
            </div>
          </>
        )}

        {/* District Form */}
        {entityType === 'district' && (
          <>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Select State / UT</label>
              <select
                required
                value={formData.state_id || ''}
                onChange={(e) => setFormData({ ...formData, state_id: parseInt(e.target.value, 10) })}
                className={inputCls}
              >
                <option value="">Select State / UT...</option>
                {states.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}{s.is_union_territory ? ' (UT)' : ''}
                  </option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div className="sm:col-span-2">
                <label className="block text-sm font-label font-semibold text-on-surface mb-1">District Name</label>
                <input
                  type="text"
                  required
                  value={formData.name || ''}
                  onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                  placeholder="e.g. Ganjam, Khordha, Pune..."
                  className={inputCls}
                />
              </div>
              <div>
                <label className="block text-sm font-label font-semibold text-on-surface mb-1">LGD Code</label>
                <input
                  type="text"
                  value={formData.lgd_code || ''}
                  onChange={(e) => setFormData({ ...formData, lgd_code: e.target.value })}
                  placeholder="Optional"
                  className={inputCls}
                />
              </div>
            </div>
          </>
        )}

        {/* Institution Type Form */}
        {entityType === 'institutionType' && (
          <>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Type Name</label>
              <input
                type="text"
                required
                value={formData.name || ''}
                onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                placeholder="e.g. Affiliated College, Technical/Polytechnic..."
                className={inputCls}
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-label font-semibold text-on-surface mb-1">Category</label>
                <input
                  type="text"
                  value={formData.category || ''}
                  onChange={(e) => setFormData({ ...formData, category: e.target.value })}
                  placeholder="e.g. College, University, Vocational"
                  className={inputCls}
                />
              </div>
              <div>
                <label className="block text-xs font-label font-semibold text-on-surface mb-1">Regulatory Body</label>
                <input
                  type="text"
                  value={formData.regulatory_body || ''}
                  onChange={(e) => setFormData({ ...formData, regulatory_body: e.target.value })}
                  placeholder="e.g. AICTE, UGC, AISHE, NCVT"
                  className={inputCls}
                />
              </div>
            </div>
          </>
        )}

        {/* Institution Form (Full Real-World Metadata) */}
        {entityType === 'institution' && (
          <>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <div className="md:col-span-2">
                <label className="block text-sm font-label font-semibold text-on-surface mb-1">
                  Institution Name <span className="text-error">*</span>
                </label>
                <input
                  type="text"
                  required
                  value={formData.name || ''}
                  onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                  placeholder="Full official college / university name"
                  className={inputCls}
                />
              </div>

              <div>
                <label className="block text-xs font-label font-semibold text-on-surface mb-1">State / UT <span className="text-error">*</span></label>
                <select
                  required
                  value={formData.state_id || ''}
                  onChange={(e) => handleStateChangeInInst(e.target.value)}
                  className={inputCls}
                >
                  <option value="">Select State / UT...</option>
                  {states.map((s) => (
                    <option key={s.id} value={s.id}>{s.name}{s.is_union_territory ? ' (UT)' : ''}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-label font-semibold text-on-surface mb-1">District <span className="text-error">*</span></label>
                <select
                  required
                  disabled={!formData.state_id}
                  value={formData.district_id || ''}
                  onChange={(e) => setFormData({ ...formData, district_id: parseInt(e.target.value, 10) })}
                  className={`${inputCls} disabled:opacity-60`}
                >
                  <option value="">{formData.state_id ? 'Select District...' : 'Select a State / UT first'}</option>
                  {districts.map((d) => (
                    <option key={d.id} value={d.id}>{d.name}</option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-label font-semibold text-on-surface mb-1">City / Town</label>
                <input
                  type="text"
                  value={formData.city || ''}
                  onChange={(e) => setFormData({ ...formData, city: e.target.value })}
                  placeholder="e.g. Berhampur"
                  className={inputCls}
                />
              </div>
              <div>
                <label className="block text-xs font-label font-semibold text-on-surface mb-1">PIN Code</label>
                <input
                  type="text"
                  value={formData.pin_code || ''}
                  onChange={(e) => setFormData({ ...formData, pin_code: e.target.value })}
                  placeholder="e.g. 760001"
                  className={inputCls}
                />
              </div>

              <div>
                <label className="block text-xs font-label font-semibold text-on-surface mb-1">Institution Type <span className="text-error">*</span></label>
                <select
                  required
                  value={formData.institution_type_id || ''}
                  onChange={(e) => setFormData({ ...formData, institution_type_id: parseInt(e.target.value, 10) })}
                  className={inputCls}
                >
                  <option value="">Select Type...</option>
                  {types.map((t) => (
                    <option key={t.id} value={t.id}>{t.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-label font-semibold text-on-surface mb-1">Affiliating University</label>
                <input
                  type="text"
                  value={formData.affiliating_university || ''}
                  onChange={(e) => setFormData({ ...formData, affiliating_university: e.target.value })}
                  placeholder="e.g. Berhampur University / BPUT"
                  className={inputCls}
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-label font-semibold text-on-surface mb-1">Full Address</label>
              <textarea
                value={formData.address || ''}
                onChange={(e) => setFormData({ ...formData, address: e.target.value })}
                placeholder="Street, locality, campus address..."
                className={inputCls}
                rows="2"
              />
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              <div>
                <label className="block text-xs font-label font-semibold text-on-surface mb-1">Official Website</label>
                <input
                  type="text"
                  value={formData.website || ''}
                  onChange={(e) => setFormData({ ...formData, website: e.target.value })}
                  placeholder="https://..."
                  className={inputCls}
                />
              </div>
              <div>
                <label className="block text-xs font-label font-semibold text-on-surface mb-1">Contact Phone</label>
                <input
                  type="text"
                  value={formData.phone || ''}
                  onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                  placeholder="Optional verified phone"
                  className={inputCls}
                />
              </div>
              <div>
                <label className="block text-xs font-label font-semibold text-on-surface mb-1">Official Email</label>
                <input
                  type="email"
                  value={formData.email || ''}
                  onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                  placeholder="Optional official email"
                  className={inputCls}
                />
              </div>
            </div>

            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              <div>
                <label className="block text-xs font-label font-semibold text-on-surface mb-1">AISHE Code</label>
                <input
                  type="text"
                  value={formData.aishe_code || ''}
                  onChange={(e) => setFormData({ ...formData, aishe_code: e.target.value })}
                  placeholder="e.g. C-39625"
                  className={inputCls}
                />
              </div>
              <div>
                <label className="block text-xs font-label font-semibold text-on-surface mb-1">AICTE ID</label>
                <input
                  type="text"
                  value={formData.aicte_id || ''}
                  onChange={(e) => setFormData({ ...formData, aicte_id: e.target.value })}
                  placeholder="e.g. 1-462..."
                  className={inputCls}
                />
              </div>
              <div>
                <label className="block text-xs font-label font-semibold text-on-surface mb-1">Academic Year</label>
                <input
                  type="text"
                  value={formData.academic_year || ''}
                  onChange={(e) => setFormData({ ...formData, academic_year: e.target.value })}
                  placeholder="2026-27"
                  className={inputCls}
                />
              </div>
              <div>
                <label className="block text-xs font-label font-semibold text-on-surface mb-1">Established Year</label>
                <input
                  type="text"
                  value={formData.established_year || ''}
                  onChange={(e) => setFormData({ ...formData, established_year: e.target.value })}
                  placeholder="e.g. 1998"
                  className={inputCls}
                />
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 p-3 rounded-xl bg-surface-container-low/60 border border-outline-variant/25">
              <div>
                <label className="block text-xs font-label font-semibold text-on-surface mb-1">Management Type</label>
                <input
                  type="text"
                  value={formData.management_type || ''}
                  onChange={(e) => setFormData({ ...formData, management_type: e.target.value })}
                  placeholder="Government / Private / Aided"
                  className={inputCls}
                />
              </div>
              <div>
                <label className="block text-xs font-label font-semibold text-on-surface mb-1">Verification Status</label>
                <select
                  value={formData.verification_status || 'Pending Verification'}
                  onChange={(e) => setFormData({ ...formData, verification_status: e.target.value })}
                  className={inputCls}
                >
                  {VERIFICATION_OPTIONS.map((v) => (
                    <option key={v} value={v}>{v}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-label font-semibold text-on-surface mb-1">Data Source</label>
                <input
                  type="text"
                  value={formData.data_source || ''}
                  onChange={(e) => setFormData({ ...formData, data_source: e.target.value })}
                  placeholder="AISHE / AICTE / Official Website"
                  className={inputCls}
                />
              </div>
            </div>

            {/* Multiple Courses / Branches / Academic Year Mapping */}
            <div className="p-4 rounded-xl bg-surface-container-low/50 border border-outline-variant/30 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h4 className="font-headline text-sm font-bold text-on-surface">
                    Associated Courses, Branches & Intake Mapping
                  </h4>
                  <p className="text-xs text-on-surface-variant">
                    Map multiple courses and branches to this institution (synced automatically to Course Matrix & Analytics Hub).
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setMappedCourses((prev) => [...prev, emptyMappedCourse(formData.academic_year || '2026-27')])}
                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-primary/10 hover:bg-primary/20 text-primary font-label text-xs font-bold transition-colors"
                >
                  <span className="material-symbols-outlined text-sm">add_circle</span>
                  Add Course / Program
                </button>
              </div>

              {existingPrograms.length > 0 && (
                <div className="bg-surface-container-lowest rounded-lg p-2.5 border border-outline-variant/25">
                  <div className="text-[11px] font-label font-bold uppercase text-on-surface-variant mb-1.5">
                    Currently Mapped Programs ({existingPrograms.length} preserved on save)
                  </div>
                  <div className="flex flex-wrap gap-1.5 max-h-24 overflow-y-auto">
                    {existingPrograms.map((ep) => (
                      <span
                        key={ep.id}
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-emerald-500/10 text-emerald-800 text-[11px] font-medium border border-emerald-500/20"
                      >
                        {ep.course_name} ({ep.program_level}, AY {ep.academic_year})
                      </span>
                    ))}
                  </div>
                </div>
              )}

              <datalist id="known-course-names">
                {courseNames.map((c) => <option key={c.id} value={c.name} />)}
              </datalist>

              {mappedCourses.map((mc, idx) => (
                <div key={idx} className="p-3 rounded-xl bg-surface-container-lowest border border-outline-variant/30 space-y-2.5">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-label font-bold text-primary">New Mapped Course #{idx + 1}</span>
                    <button
                      type="button"
                      onClick={() => setMappedCourses((prev) => prev.filter((_, i) => i !== idx))}
                      className="text-error hover:bg-error/10 p-1 rounded-lg text-xs inline-flex items-center gap-0.5"
                    >
                      <span className="material-symbols-outlined text-sm">close</span>
                      Remove
                    </button>
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                    <div className="sm:col-span-2">
                      <input
                        type="text"
                        value={mc.course_name}
                        list="known-course-names"
                        onChange={(e) => setMappedCourses((prev) => prev.map((r, i) => (i === idx ? { ...r, course_name: e.target.value } : r)))}
                        placeholder="Course Name (e.g. B.Tech Computer Science, B.Sc Physics)"
                        className={inputCls}
                      />
                    </div>
                    <select
                      value={mc.program_level}
                      onChange={(e) => setMappedCourses((prev) => prev.map((r, i) => (i === idx ? { ...r, program_level: e.target.value } : r)))}
                      className={inputCls}
                    >
                      {LEVEL_OPTIONS.map((lvl) => (
                        <option key={lvl} value={lvl}>{lvl}</option>
                      ))}
                    </select>
                    <input
                      type="text"
                      value={mc.stream}
                      onChange={(e) => setMappedCourses((prev) => prev.map((r, i) => (i === idx ? { ...r, stream: e.target.value } : r)))}
                      placeholder="Department / Stream"
                      className={inputCls}
                    />
                    <input
                      type="text"
                      value={mc.branch_specialization}
                      onChange={(e) => setMappedCourses((prev) => prev.map((r, i) => (i === idx ? { ...r, branch_specialization: e.target.value } : r)))}
                      placeholder="Branch / Specialization"
                      className={inputCls}
                    />
                    <input
                      type="text"
                      value={mc.duration}
                      onChange={(e) => setMappedCourses((prev) => prev.map((r, i) => (i === idx ? { ...r, duration: e.target.value } : r)))}
                      placeholder="Duration (e.g. 4 Years)"
                      className={inputCls}
                    />
                    <input
                      type="text"
                      value={mc.academic_year}
                      onChange={(e) => setMappedCourses((prev) => prev.map((r, i) => (i === idx ? { ...r, academic_year: e.target.value } : r)))}
                      placeholder="Academic Year (2026-27)"
                      className={inputCls}
                    />
                    <input
                      type="number"
                      min="0"
                      value={mc.approved_intake}
                      onChange={(e) => setMappedCourses((prev) => prev.map((r, i) => (i === idx ? { ...r, approved_intake: e.target.value } : r)))}
                      placeholder="Approved Seats / Intake"
                      className={inputCls}
                    />
                    <input
                      type="number"
                      min="0"
                      value={mc.enrolled_students}
                      onChange={(e) => setMappedCourses((prev) => prev.map((r, i) => (i === idx ? { ...r, enrolled_students: e.target.value } : r)))}
                      placeholder="Enrolled Students"
                      className={inputCls}
                    />
                  </div>
                </div>
              ))}
            </div>
          </>
        )}

        {/* Course Form */}
        {entityType === 'course' && (
          <>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Select Institution</label>
              <InstitutionSelector
                required
                value={formData.institution_id || ''}
                onChange={(id) => setFormData({ ...formData, institution_id: id ? parseInt(id, 10) : '' })}
                placeholder="Search any Indian institution..."
              />
            </div>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Course Name</label>
              <select
                required
                value={formData.name || ''}
                onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                className={inputCls}
              >
                <option value="">Select Course...</option>
                {Object.entries(COURSES_BY_STREAM).map(([stream, list]) => (
                  <optgroup key={stream} label={stream}>
                    {list.map((c) => (
                      <option key={c.value} value={c.value}>{c.label}</option>
                    ))}
                  </optgroup>
                ))}
                {formData.name && !COURSE_OPTIONS.some((c) => c.value === formData.name) && formData.name !== '__custom__' && (
                  <option value={formData.name}>{formData.name}</option>
                )}
                <option value="__custom__">Other (Custom Entry)</option>
              </select>
            </div>
            {formData.name === '__custom__' && (
              <div>
                <label className="block text-sm font-label font-semibold text-on-surface mb-1">Custom Course Name</label>
                <input
                  type="text"
                  required
                  value={formData.custom_name || ''}
                  onChange={(e) => setFormData({ ...formData, custom_name: e.target.value })}
                  placeholder="Enter custom course name..."
                  className={inputCls}
                />
              </div>
            )}
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Description</label>
              <textarea
                value={formData.description || ''}
                onChange={(e) => setFormData({ ...formData, description: e.target.value })}
                className={inputCls}
                rows="2"
              />
            </div>
          </>
        )}

        {/* Branch Form */}
        {entityType === 'branch' && (
          <>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Filter by Institution</label>
              <InstitutionSelector
                allowClear
                clearLabel="All Colleges / Institutions"
                preferWithCourses
                value={formData.institution_id || ''}
                onChange={(instId) => {
                  const nextId = instId ? parseInt(instId, 10) : '';
                  setFormData((prev) => ({
                    ...prev,
                    institution_id: nextId,
                    course_id: coursesOverview.some((c) => c.institution_id === nextId && c.id === prev.course_id)
                      ? prev.course_id
                      : '',
                  }));
                }}
                placeholder="Search college to narrow courses..."
              />
            </div>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Select Course <span className="text-error">*</span></label>
              <select
                required
                value={formData.course_id || ''}
                onChange={(e) => {
                  const courseId = parseInt(e.target.value, 10);
                  const course = coursesOverview.find((c) => c.id === courseId);
                  setFormData((prev) => ({
                    ...prev,
                    course_id: courseId,
                    institution_id: course?.institution_id || prev.institution_id,
                  }));
                }}
                className={inputCls}
              >
                <option value="">Select Course...</option>
                {availableCoursesForBranch.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} {c.institution_name ? `(${c.institution_name})` : ''}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Branch Name</label>
              <select
                value={BRANCH_SUGGESTIONS.some((b) => b.value === formData.name) ? formData.name : formData.name ? '__custom__' : ''}
                onChange={(e) => setFormData({ ...formData, name: e.target.value, custom_name: e.target.value === '__custom__' ? '' : e.target.value })}
                className={`${inputCls} mb-2`}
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
              {(formData.name === '__custom__' || (!BRANCH_SUGGESTIONS.some((b) => b.value === formData.name) && formData.name)) && (
                <input
                  type="text"
                  required
                  value={formData.name === '__custom__' ? formData.custom_name || '' : formData.name || ''}
                  onChange={(e) => setFormData({ ...formData, custom_name: e.target.value, name: formData.name === '__custom__' ? '__custom__' : e.target.value })}
                  placeholder="e.g. Computer Science, Mechanical..."
                  className={inputCls}
                />
              )}
            </div>
          </>
        )}

        {/* Academic Year Form */}
        {entityType === 'academicYear' && (
          <>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Select College / Institution</label>
              <InstitutionSelector
                allowClear
                clearLabel="All Colleges / Institutions"
                preferWithCourses
                value={formData.institution_id || ''}
                onChange={(instId, instObj) => {
                  setFormData((prev) => ({
                    ...prev,
                    college_name: instObj?.name || '',
                    institution_id: instId ? parseInt(instId, 10) : '',
                    branch_id: '',
                  }));
                }}
                placeholder="Search college or institution..."
              />
            </div>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Select Branch <span className="text-error">*</span></label>
              <select
                required
                value={formData.branch_id || ''}
                onChange={(e) => {
                  const bId = parseInt(e.target.value, 10);
                  const br = branchesOverview.find((b) => b.id === bId);
                  setFormData((prev) => ({
                    ...prev,
                    branch_id: bId,
                    college_name: prev.college_name || br?.institution_name || '',
                    institution_id: prev.institution_id || br?.institution_id || '',
                  }));
                }}
                className={inputCls}
              >
                <option value="">Select Branch...</option>
                {availableBranchesForYear.map((b) => (
                  <option key={b.id} value={b.id}>
                    {[b.name, b.course_name, !formData.institution_id ? b.institution_name : null].filter(Boolean).join(' • ')}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Academic Year</label>
              <select
                value={formData.session_id || ''}
                onChange={(e) => setFormData({ ...formData, session_id: e.target.value })}
                className={inputCls}
              >
                <option value="">{formData.id ? 'Not set' : 'Current academic year'}</option>
                {sessions.map((s) => <option key={s.id} value={s.id}>{s.label}{s.is_current ? ' (current)' : ''}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Year Label</label>
              <input
                type="text"
                required
                value={formData.year_label || ''}
                onChange={(e) => setFormData({ ...formData, year_label: e.target.value })}
                placeholder="e.g. 1st Year"
                className={inputCls}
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
                  className={inputCls}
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
                  className={inputCls}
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
            className="px-6 py-2.5 rounded-xl bg-primary text-on-primary font-label text-sm font-semibold hover:bg-primary-container transition-colors shadow-sm disabled:opacity-60"
          >
            {loading ? 'Saving...' : 'Save Record'}
          </button>
        </div>
      </form>
    </Modal>
  );
};

export default HierarchyFormModal;
