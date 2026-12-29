import React, { useState, useEffect } from 'react';
import Modal from '../common/Modal';
import { syllabusApi } from '../../api/syllabusApi';
import { hierarchyApi } from '../../api/hierarchyApi';
import CollegePicker from '../common/CollegePicker';
import { collegeLabel } from '../../utils/collegeLabel';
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

/**
 * Pick College -> Course -> Branch -> Year, then upload the syllabus PDF.
 * Each dropdown only offers what belongs to the previous choice.
 */
const SyllabusUploadModal = ({ isOpen, onClose, onSuccess }) => {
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
    setCourseId(''); setBranchId(''); setYearId('');
    setCourses([]); setBranches([]); setYears([]);
    if (institutionId) loadInto(() => hierarchyApi.getCourses(institutionId), setCourses);
  }, [institutionId]);

  useEffect(() => {
    setBranchId(''); setYearId('');
    setBranches([]); setYears([]);
    if (courseId) loadInto(() => hierarchyApi.getBranches(courseId), setBranches);
  }, [courseId]);

  useEffect(() => {
    setYearId('');
    setYears([]);
    if (branchId) loadInto(() => hierarchyApi.getAcademicYears(branchId), setYears);
  }, [branchId]);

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
    if (!yearId) {
      setError('Please choose the college, course, branch and academic year first.');
      return;
    }
    if (!file && !contentText.trim()) {
      setError('Attach the syllabus PDF (or enter some syllabus text).');
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const formData = new FormData();
      formData.append('academic_year_id', yearId);
      formData.append('title', title.trim());
      formData.append('content_text', contentText || '');
      if (file) formData.append('file', file);
      await syllabusApi.uploadSyllabus(formData);
      onSuccess();
      onClose();
    } catch (err) {
      console.error(err);
      setError(apiErrorMessage(err, 'Upload failed'));
    } finally {
      setLoading(false);
    }
  };

  const noCourses = institutionId && courses.length === 0;
  const noBranches = courseId && branches.length === 0;
  const noYears = branchId && years.length === 0;

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="Upload Syllabus (PDF)">
      <form onSubmit={handleSubmit} className="space-y-4">
        {error && <div className="p-3 rounded-xl bg-error/10 text-error text-sm font-body">{error}</div>}

        <Step n="1" label="College / Institution">
          <CollegePicker required value={institutionId} placeholder="Select college..." onChange={(c) => setInstitutionId(c ? String(c.id) : '')} />
        </Step>

        <Step n="2" label="Course">
          <select required disabled={!institutionId} value={courseId} onChange={(e) => setCourseId(e.target.value)} className={selectCls}>
            <option value="">Select course...</option>
            {courses.map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
          {noCourses && <p className="text-xs text-amber-700 mt-1">This college has no courses yet. Add them under College Courses.</p>}
        </Step>

        <Step n="3" label="Branch">
          <select required disabled={!courseId} value={branchId} onChange={(e) => setBranchId(e.target.value)} className={selectCls}>
            <option value="">Select branch...</option>
            {branches.map((b) => (
              <option key={b.id} value={b.id}>{b.name}</option>
            ))}
          </select>
          {noBranches && <p className="text-xs text-amber-700 mt-1">This course has no branches yet. Add them under Branches.</p>}
        </Step>

        <Step n="4" label="Academic Year">
          <select required disabled={!branchId} value={yearId} onChange={(e) => setYearId(e.target.value)} className={selectCls}>
            <option value="">Select year...</option>
            {years.map((y) => (
              <option key={y.id} value={y.id}>{y.year_label}</option>
            ))}
          </select>
          {noYears && <p className="text-xs text-amber-700 mt-1">This branch has no academic years yet. Add them under Academic Years.</p>}
        </Step>

        <Step n="5" label={`Syllabus PDF (max ${MAX_MB} MB)`}>
          <input
            type="file"
            accept=".pdf,application/pdf"
            disabled={!yearId}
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
            {loading ? 'Uploading...' : 'Upload Syllabus'}
          </button>
        </div>
      </form>
    </Modal>
  );
};

export default SyllabusUploadModal;
