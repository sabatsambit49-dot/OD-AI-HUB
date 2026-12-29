import React, { useState, useEffect } from 'react';
import Modal from '../common/Modal';
import InstitutionSelector from '../common/InstitutionSelector';
import { syllabusApi } from '../../api/syllabusApi';
import { catalogApi } from '../../api/catalogApi';
import { apiErrorMessage } from '../../api/bulkApi';

const MAX_MB = 10;
const selectCls =
  'w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm disabled:opacity-50';

const Step = ({ n, label, children }) => (
  <div>
    <label className="block text-sm font-label font-semibold text-on-surface mb-1">
      <span className="inline-flex items-center justify-center w-5 h-5 rounded-full bg-primary/15 text-primary text-xs font-bold mr-2">{n}</span>
      {label}
    </label>
    {children}
  </div>
);

const SyllabusUploadModal = ({ isOpen, onClose, initialData, onSuccess, defaultInstitutionId }) => {
  const [courses, setCourses] = useState([]);
  const [branches, setBranches] = useState([]);
  const [years, setYears] = useState([]);

  const [institutionId, setInstitutionId] = useState('');
  const [courseId, setCourseId] = useState('');
  const [branchId, setBranchId] = useState('');
  const [yearId, setYearId] = useState('');

  const [title, setTitle] = useState('');
  const [contentText, setContentText] = useState('');
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const loadInto = (loader, setter) =>
    loader().then(setter).catch((err) => {
      console.error(err);
      setError(apiErrorMessage(err, 'Could not load options'));
      setter([]);
    });

  useEffect(() => {
    if (!isOpen) return;
    if (initialData) {
      setInstitutionId(initialData.institution_id ? String(initialData.institution_id) : '');
      setCourseId(initialData.institution_course_id ? String(initialData.institution_course_id) : '');
      setBranchId(initialData.branch_id ? String(initialData.branch_id) : '');
      setYearId(initialData.session_id ? String(initialData.session_id) : '');
      setTitle(initialData.title || '');
      setContentText(initialData.content_text || '');
      setFile(null);
    } else {
      setInstitutionId(defaultInstitutionId || '');
      setCourseId('');
      setBranchId('');
      setYearId('');
      setTitle('');
      setContentText('');
      setFile(null);
    }
    setError(null);
  }, [isOpen, initialData]);

  useEffect(() => {
    if (!institutionId) {
      setCourses([]); setBranches([]);
      return;
    }
    loadInto(() => catalogApi.links({ institution_id: institutionId, limit: 200 }).then((r) => r.items), setCourses);
  }, [institutionId]);

  useEffect(() => {
    if (!courseId) {
      setBranches([]);
      return;
    }
    loadInto(() => catalogApi.branches(courseId), setBranches);
  }, [courseId]);

  useEffect(() => {
    if (!isOpen) return;
    loadInto(catalogApi.sessions, (list) => {
      setYears(list);
      if (!initialData) setYearId(String(list.find((s) => s.is_current)?.id || ''));
    });
  }, [isOpen, initialData]);

  const handleFile = (e) => {
    const f = e.target.files[0] || null;
    setError(null);
    if (f) {
      if (!f.name.toLowerCase().endsWith('.pdf')) {
        setError('Please choose a PDF file.');
        e.target.value = '';
        return;
      }
      if (f.size > MAX_MB * 1024 * 1024) {
        setError(`That file is ${(f.size / 1048576).toFixed(1)} MB. The limit is ${MAX_MB} MB.`);
        e.target.value = '';
        return;
      }
      if (!title.trim()) setTitle(f.name.replace(/\.pdf$/i, '').replace(/[_-]+/g, ' ').trim());
    }
    setFile(f);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    // An older intake record may have no academic year: keep it unless the target changes.
    const unchanged = initialData && String(initialData.branch_id) === branchId && String(initialData.session_id || '') === yearId;
    if (!branchId || (!yearId && !unchanged)) {
      setError('Please choose the college, course, branch and academic year first.');
      return;
    }
    if (!initialData && !file && !contentText.trim()) {
      setError('Attach the syllabus PDF (or enter some syllabus text).');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const formData = new FormData();
      if (unchanged) {
        formData.append('academic_year_id', initialData.academic_year_id);
      } else {
        formData.append('branch_id', branchId);
        formData.append('session_id', yearId);
      }
      formData.append('title', title.trim());
      formData.append('content_text', contentText || '');
      if (file) formData.append('file', file);

      if (initialData?.id) {
        await syllabusApi.updateSyllabusWithFile(initialData.id, formData);
      } else {
        await syllabusApi.uploadSyllabus(formData);
      }
      onSuccess();
      onClose();
    } catch (err) {
      console.error(err);
      setError(apiErrorMessage(err, initialData ? 'Update failed' : 'Upload failed'));
    } finally {
      setLoading(false);
    }
  };

  const noCourses = institutionId && courses.length === 0;
  const noBranches = courseId && branches.length === 0;

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={initialData ? 'Edit Syllabus Entry' : 'Upload Syllabus (PDF)'}
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && <div className="p-3 rounded-xl bg-error/10 text-error text-sm font-body">{error}</div>}

        <Step n="1" label="College / Institution">
          <InstitutionSelector
            required
            preferWithCourses
            value={institutionId}
            onChange={(id) => {
              setInstitutionId(id ? String(id) : '');
              setCourseId('');
              setBranchId('');
            }}
            placeholder="Search college / institution..."
          />
        </Step>

        <Step n="2" label="Course">
          <select
            required
            disabled={!institutionId}
            value={courseId}
            onChange={(e) => {
              setCourseId(e.target.value);
              setBranchId('');
            }}
            className={selectCls}
          >
            <option value="">Select course...</option>
            {courses.map((c) => (
              <option key={c.id} value={c.id}>{c.course_name}</option>
            ))}
          </select>
          {noCourses && <p className="text-xs text-amber-700 mt-1">This college has no courses yet. Add them under College Courses.</p>}
        </Step>

        <Step n="3" label="Branch">
          <select
            required
            disabled={!courseId}
            value={branchId}
            onChange={(e) => setBranchId(e.target.value)}
            className={selectCls}
          >
            <option value="">Select branch...</option>
            {branches.map((b) => (
              <option key={b.id} value={b.id}>{b.name}</option>
            ))}
          </select>
          {noBranches && <p className="text-xs text-amber-700 mt-1">This course has no branches yet. Add them under Branches.</p>}
        </Step>

        <Step n="4" label="Academic Year">
          <select required={!initialData} disabled={!branchId} value={yearId} onChange={(e) => setYearId(e.target.value)} className={selectCls}>
            <option value="">Select year...</option>
            {years.map((y) => (
              <option key={y.id} value={y.id}>{y.label}{y.is_current ? ' (current)' : ''}</option>
            ))}
          </select>
        </Step>

        <Step n="5" label={initialData ? `Replace Syllabus PDF (optional, max ${MAX_MB} MB)` : `Syllabus PDF (max ${MAX_MB} MB)`}>
          {initialData?.file_url && !file && (
            <p className="text-xs text-on-surface-variant mb-1.5">
              Current PDF kept unless replaced:{' '}
              <a href={initialData.file_url} target="_blank" rel="noreferrer" className="text-primary underline font-semibold">
                View existing PDF
              </a>
            </p>
          )}
          <input
            type="file"
            accept=".pdf,application/pdf"
            disabled={!branchId}
            onChange={handleFile}
            className="w-full text-sm text-on-surface-variant file:mr-4 file:py-2 file:px-4 file:rounded-xl file:border-0 file:text-sm file:font-semibold file:bg-primary-container/20 file:text-primary hover:file:bg-primary-container/30 cursor-pointer disabled:opacity-50"
          />
          {file && <p className="text-xs text-on-surface-variant mt-1">{file.name} &middot; {(file.size / 1048576).toFixed(2)} MB</p>}
        </Step>

        <div>
          <label className="block text-sm font-label font-semibold text-on-surface mb-1">Syllabus Title</label>
          <input
            type="text"
            required
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g. Semester 1 Syllabus 2026"
            className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
          />
        </div>

        <div>
          <label className="block text-sm font-label font-semibold text-on-surface mb-1">
            Overview <span className="font-normal text-on-surface-variant">(optional)</span>
          </label>
          <textarea
            value={contentText}
            onChange={(e) => setContentText(e.target.value)}
            placeholder="Key topic summary or module outline..."
            className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
            rows="2"
          />
        </div>

        <div className="pt-2 flex justify-end gap-3">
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
            {loading ? 'Saving...' : initialData ? 'Save Changes' : 'Upload Syllabus'}
          </button>
        </div>
      </form>
    </Modal>
  );
};

export default SyllabusUploadModal;
