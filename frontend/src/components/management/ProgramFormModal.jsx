import React, { useState, useEffect } from 'react';
import Modal from '../common/Modal';
import InstitutionSelector from '../common/InstitutionSelector';
import { programApi } from '../../api/programApi';
import { apiErrorMessage } from '../../api/bulkApi';

const LEVEL_OPTIONS = ['UG', 'PG', 'Diploma', 'Doctoral', 'Integrated / Dual Degree', 'Post Diploma', 'Certificate', 'Other'];
const VERIFICATION_OPTIONS = ['Verified', 'Pending Verification', 'Unverified', 'Outdated'];

const inputCls =
  'w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-3.5 py-2.5 text-sm text-on-surface focus:outline-none focus:ring-2 focus:ring-primary';

const ProgramFormModal = ({ isOpen, onClose, initialData, onSuccess }) => {
  const [form, setForm] = useState({
    institution_id: '',
    course_name: '',
    program_level: 'UG',
    stream: '',
    branch_specialization: '',
    duration: '',
    affiliating_university: '',
    shift: '1st Shift',
    study_mode: 'FULL TIME',
    academic_year: '2026-27',
    approved_intake: '',
    enrolled_students: '',
    verification_status: 'Pending Verification',
    data_source: 'Manual Entry',
    source_url: '',
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!isOpen) return;
    if (initialData) {
      setForm({
        institution_id: initialData.institution_id || '',
        course_name: initialData.course_name || '',
        program_level: initialData.program_level || 'UG',
        stream: initialData.stream || '',
        branch_specialization: initialData.branch_specialization || '',
        duration: initialData.duration || '',
        affiliating_university: initialData.affiliating_university || '',
        shift: initialData.shift || '1st Shift',
        study_mode: initialData.study_mode || 'FULL TIME',
        academic_year: initialData.academic_year || '2026-27',
        approved_intake: initialData.approved_intake ?? '',
        enrolled_students: initialData.enrolled_students ?? '',
        verification_status: initialData.verification_status || 'Verified',
        data_source: initialData.data_source || '',
        source_url: initialData.source_url || '',
      });
    } else {
      setForm({
        institution_id: '',
        course_name: '',
        program_level: 'UG',
        stream: '',
        branch_specialization: '',
        duration: '',
        affiliating_university: '',
        shift: '1st Shift',
        study_mode: 'FULL TIME',
        academic_year: '2026-27',
        approved_intake: '',
        enrolled_students: '',
        verification_status: 'Pending Verification',
        data_source: 'Manual Entry',
        source_url: '',
      });
    }
    setError('');
  }, [isOpen, initialData]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.institution_id || !form.course_name.trim()) {
      setError('Institution and Course Name are required.');
      return;
    }
    setSaving(true);
    setError('');
    try {
      const payload = {
        institution_id: parseInt(form.institution_id, 10),
        course_name: form.course_name.trim(),
        program_level: form.program_level || 'UG',
        stream: form.stream.trim() || 'General',
        branch_specialization: form.branch_specialization.trim() || null,
        duration: form.duration.trim() || null,
        affiliating_university: form.affiliating_university.trim() || null,
        shift: form.shift || '1st Shift',
        study_mode: form.study_mode || 'FULL TIME',
        academic_year: form.academic_year.trim() || '2026-27',
        approved_intake: form.approved_intake !== '' ? parseInt(form.approved_intake, 10) : null,
        enrolled_students: form.enrolled_students !== '' ? parseInt(form.enrolled_students, 10) : null,
        verification_status: form.verification_status,
        data_source: form.data_source.trim() || 'Manual Entry',
        source_url: form.source_url.trim() || null,
      };
      if (initialData?.id) await programApi.updateProgram(initialData.id, payload);
      else await programApi.createProgram(payload);
      onSuccess();
      onClose();
    } catch (err) {
      setError(apiErrorMessage(err, 'Failed to save program record'));
    } finally {
      setSaving(false);
    }
  };

  if (!isOpen) return null;

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={initialData ? 'Edit College Program' : 'Add College Course / Program'}
      maxWidth="max-w-2xl"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && <div className="p-3 rounded-xl bg-error/10 text-error text-sm font-body">{error}</div>}

        <div>
          <label className="block text-xs font-label font-bold text-on-surface mb-1">
            College / Institution <span className="text-error">*</span>
          </label>
          <InstitutionSelector
            required
            value={form.institution_id}
            onChange={(id, obj) =>
              setForm((prev) => ({
                ...prev,
                institution_id: id ? parseInt(id, 10) : '',
                affiliating_university: prev.affiliating_university || obj?.affiliating_university || '',
              }))
            }
            placeholder="Search any Indian college / university..."
          />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div className="md:col-span-2">
            <label className="block text-xs font-label font-bold text-on-surface mb-1">
              Course / Program Name <span className="text-error">*</span>
            </label>
            <input
              type="text"
              required
              value={form.course_name}
              onChange={(e) => setForm({ ...form, course_name: e.target.value })}
              placeholder="e.g. COMPUTER SCIENCE AND ENGINEERING, MBA, MCA"
              className={inputCls}
            />
          </div>
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1">Program Level</label>
            <select
              value={form.program_level}
              onChange={(e) => setForm({ ...form, program_level: e.target.value })}
              className={inputCls}
            >
              {LEVEL_OPTIONS.map((lvl) => (
                <option key={lvl} value={lvl}>{lvl}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1">Department / Stream</label>
            <input
              type="text"
              value={form.stream}
              onChange={(e) => setForm({ ...form, stream: e.target.value })}
              placeholder="e.g. ENGINEERING AND TECHNOLOGY"
              className={inputCls}
            />
          </div>
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1">Branch / Specialization</label>
            <input
              type="text"
              value={form.branch_specialization}
              onChange={(e) => setForm({ ...form, branch_specialization: e.target.value })}
              placeholder="Optional specialization"
              className={inputCls}
            />
          </div>
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1">Duration</label>
            <input
              type="text"
              value={form.duration}
              onChange={(e) => setForm({ ...form, duration: e.target.value })}
              placeholder="e.g. 4 Years / 2 Years"
              className={inputCls}
            />
          </div>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1">Academic Year</label>
            <input
              type="text"
              required
              value={form.academic_year}
              onChange={(e) => setForm({ ...form, academic_year: e.target.value })}
              placeholder="2026-27"
              className={inputCls}
            />
          </div>
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1">Approved Intake</label>
            <input
              type="number"
              min="0"
              value={form.approved_intake}
              onChange={(e) => setForm({ ...form, approved_intake: e.target.value })}
              placeholder="Leave blank if N/A"
              className={inputCls}
            />
          </div>
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1">Enrolled Students</label>
            <input
              type="number"
              min="0"
              value={form.enrolled_students}
              onChange={(e) => setForm({ ...form, enrolled_students: e.target.value })}
              placeholder="Blank if unreported"
              className={inputCls}
            />
          </div>
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1">Study Mode</label>
            <input
              type="text"
              value={form.study_mode}
              onChange={(e) => setForm({ ...form, study_mode: e.target.value })}
              placeholder="FULL TIME"
              className={inputCls}
            />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 p-3 rounded-xl bg-surface-container-low/60 border border-outline-variant/25">
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1">Affiliating University</label>
            <input
              type="text"
              value={form.affiliating_university}
              onChange={(e) => setForm({ ...form, affiliating_university: e.target.value })}
              placeholder="e.g. BPUT Odisha"
              className={inputCls}
            />
          </div>
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1">Verification Status</label>
            <select
              value={form.verification_status}
              onChange={(e) => setForm({ ...form, verification_status: e.target.value })}
              className={inputCls}
            >
              {VERIFICATION_OPTIONS.map((v) => (
                <option key={v} value={v}>{v}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1">Data Source</label>
            <input
              type="text"
              value={form.data_source}
              onChange={(e) => setForm({ ...form, data_source: e.target.value })}
              placeholder="AICTE / Official Website"
              className={inputCls}
            />
          </div>
        </div>

        <div className="pt-3 flex justify-end gap-3">
          <button
            type="button"
            onClick={onClose}
            className="px-5 py-2.5 rounded-xl border border-outline-variant/40 text-on-surface-variant font-label text-sm font-semibold hover:bg-surface-container-low"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={saving}
            className="px-6 py-2.5 rounded-xl bg-primary text-on-primary font-label text-sm font-semibold hover:bg-primary-container transition-colors shadow-sm disabled:opacity-60"
          >
            {saving ? 'Saving...' : 'Save Program'}
          </button>
        </div>
      </form>
    </Modal>
  );
};

export default ProgramFormModal;
