import React, { useState, useEffect, useRef } from 'react';
import Modal from '../common/Modal';
import {
  UploadCloud,
  FileText,
  X,
  AlertCircle,
  Loader2,
  FileUp,
  Trash2,
  Download,
  ExternalLink,
  Calendar,
  MapPin,
} from 'lucide-react';
import {
  createProblemStatement,
  updateProblemStatement,
  deleteProblemStatementAttachment,
  getAttachmentDownloadUrl,
} from '../../api/problemStatementApi';
import { hierarchyApi } from '../../api/hierarchyApi';

const DEFAULT_CATEGORIES = [
  'Artificial Intelligence / ML',
  'Smart Cities & IoT',
  'Healthcare & Medicine',
  'Agriculture & Rural Tech',
  'Cybersecurity & Blockchain',
  'Education & EdTech',
  'Clean Energy & Environment',
  'Robotics & Automation',
  'Web & Mobile Applications',
  'Disaster Management',
  'Open Innovation',
];

const todayIso = () => new Date().toISOString().slice(0, 10);

const AddProblemStatementModal = ({ isOpen, onClose, onSuccess, initialData }) => {
  const [title, setTitle] = useState('');
  const [category, setCategory] = useState('');
  const [customCategory, setCustomCategory] = useState('');
  const [department, setDepartment] = useState('');
  const [organization, setOrganization] = useState('');
  const [difficulty, setDifficulty] = useState('Intermediate');

  // Location & Date
  const [states, setStates] = useState([]);
  const [districts, setDistricts] = useState([]);
  const [stateName, setStateName] = useState('');
  const [districtName, setDistrictName] = useState('');
  const [city, setCity] = useState('');
  const [publishedDate, setPublishedDate] = useState(todayIso());

  const [description, setDescription] = useState('');
  const [additionalInfo, setAdditionalInfo] = useState('');

  // Multi-PDF handling
  const [selectedFiles, setSelectedFiles] = useState([]);
  const [existingAttachments, setExistingAttachments] = useState([]);
  const [legacyFileUrl, setLegacyFileUrl] = useState(null);
  const [removeAllFiles, setRemoveAllFiles] = useState(false);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [isDragOver, setIsDragOver] = useState(false);

  const fileInputRef = useRef(null);

  useEffect(() => {
    if (!isOpen) return;
    hierarchyApi
      .getStates()
      .then((res) => setStates(res || []))
      .catch(() => {});
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen || !stateName) {
      setDistricts([]);
      return;
    }
    const matched = states.find((s) => s.name?.toLowerCase() === stateName.toLowerCase());
    if (!matched) {
      setDistricts([]);
      return;
    }
    hierarchyApi
      .getDistricts(matched.id)
      .then((res) => setDistricts(res || []))
      .catch(() => setDistricts([]));
  }, [isOpen, stateName, states]);

  useEffect(() => {
    if (isOpen) {
      if (initialData) {
        setTitle(initialData.title || '');
        if (DEFAULT_CATEGORIES.includes(initialData.category)) {
          setCategory(initialData.category);
          setCustomCategory('');
        } else if (initialData.category) {
          setCategory('__CUSTOM__');
          setCustomCategory(initialData.category);
        } else {
          setCategory(DEFAULT_CATEGORIES[0]);
          setCustomCategory('');
        }
        setDepartment(initialData.department || '');
        setOrganization(initialData.organization || '');
        setDifficulty(initialData.difficulty || 'Intermediate');
        setStateName(initialData.state_name || '');
        setDistrictName(initialData.district_name || '');
        setCity(initialData.city || '');
        setPublishedDate(
          initialData.published_date
            ? String(initialData.published_date).slice(0, 10)
            : initialData.created_at
            ? String(initialData.created_at).slice(0, 10)
            : todayIso()
        );
        setDescription(initialData.description || '');
        setAdditionalInfo(initialData.additional_info || '');
        setExistingAttachments(initialData.attachments || []);
        setLegacyFileUrl(
          (!initialData.attachments || initialData.attachments.length === 0) && initialData.file_url
            ? initialData.file_url
            : null
        );
        setSelectedFiles([]);
        setRemoveAllFiles(false);
      } else {
        setTitle('');
        setCategory(DEFAULT_CATEGORIES[0]);
        setCustomCategory('');
        setDepartment('');
        setOrganization('');
        setDifficulty('Intermediate');
        setStateName('');
        setDistrictName('');
        setCity('');
        setPublishedDate(todayIso());
        setDescription('');
        setAdditionalInfo('');
        setExistingAttachments([]);
        setLegacyFileUrl(null);
        setSelectedFiles([]);
        setRemoveAllFiles(false);
      }
      setError('');
    }
  }, [isOpen, initialData]);

  const appendValidFiles = (fileList) => {
    const incoming = Array.from(fileList || []);
    if (incoming.length === 0) return;

    const accepted = [];
    for (const file of incoming) {
      if (!file.name.toLowerCase().endsWith('.pdf')) {
        setError(`"${file.name}" is not a PDF file (.pdf).`);
        return;
      }
      if (file.size > 10 * 1024 * 1024) {
        setError(`"${file.name}" exceeds the 10MB file size limit.`);
        return;
      }
      accepted.push(file);
    }
    setSelectedFiles((prev) => {
      const existingNames = new Set(prev.map((f) => `${f.name}-${f.size}`));
      const unique = accepted.filter((f) => !existingNames.has(`${f.name}-${f.size}`));
      return [...prev, ...unique];
    });
    setRemoveAllFiles(false);
    setError('');
  };

  const handleFileChange = (e) => {
    appendValidFiles(e.target.files);
    e.target.value = '';
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragOver(false);
    appendValidFiles(e.dataTransfer.files);
  };

  const handleRemoveQueuedFile = (idx) => {
    setSelectedFiles((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleDeleteExistingAttachment = async (attId) => {
    if (!initialData?.id) return;
    try {
      const updated = await deleteProblemStatementAttachment(initialData.id, attId);
      setExistingAttachments(updated.attachments || []);
      onSuccess?.();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to remove attachment.');
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!title.trim()) {
      setError('Please provide a title for the problem statement.');
      return;
    }

    const finalCategory = category === '__CUSTOM__' ? customCategory.trim() : category;
    const hasExistingPdf =
      !removeAllFiles && (existingAttachments.length > 0 || Boolean(legacyFileUrl));

    if (!description.trim() && selectedFiles.length === 0 && !hasExistingPdf) {
      setError('Please provide at least a detailed text description or attach at least one PDF document.');
      return;
    }

    setLoading(true);
    setError('');

    try {
      const formData = new FormData();
      formData.append('title', title.trim());
      formData.append('category', finalCategory || '');
      formData.append('department', department.trim());
      formData.append('organization', organization.trim());
      formData.append('difficulty', difficulty);
      formData.append('state_name', stateName.trim());
      formData.append('district_name', districtName.trim());
      formData.append('city', city.trim());
      if (publishedDate) formData.append('published_date', publishedDate);
      formData.append('description', description.trim());
      formData.append('additional_info', additionalInfo.trim());

      for (const f of selectedFiles) {
        formData.append('files', f);
      }
      if (removeAllFiles) {
        formData.append('remove_file', 'true');
      }

      if (initialData) {
        await updateProblemStatement(initialData.id, formData);
      } else {
        await createProblemStatement(formData);
      }

      onSuccess();
      onClose();
    } catch (err) {
      console.error('Save failed:', err);
      setError(err.response?.data?.detail || 'Failed to save problem statement. Please check your inputs.');
    } finally {
      setLoading(false);
    }
  };

  if (!isOpen) return null;

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={initialData ? 'Edit Problem Statement' : 'Add Problem Statement'}
      maxWidth="max-w-3xl"
    >
      <form onSubmit={handleSubmit} className="space-y-5">
        {error && (
          <div className="bg-error-container text-on-error-container p-4 rounded-xl text-sm font-label flex items-start gap-2.5">
            <AlertCircle className="w-5 h-5 flex-shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        <div className="bg-primary-container/20 border border-primary/20 p-3.5 rounded-2xl flex items-start gap-3">
          <div className="p-2 rounded-xl bg-primary/10 text-primary">
            <FileUp className="w-5 h-5" />
          </div>
          <div className="text-xs sm:text-sm font-body text-on-surface-variant">
            <span className="font-bold text-on-surface">Text + Multi-PDF Support:</span> Provide structured challenge metadata, a detailed brief, and attach one or multiple PDF briefs (.pdf, max 10MB each).
          </div>
        </div>

        {/* Title */}
        <div>
          <label className="block text-sm font-label font-bold text-on-surface mb-1.5">
            Problem Statement Title <span className="text-error">*</span>
          </label>
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g. Smart AI Waste Segregation & Collection System"
            className="w-full bg-surface text-on-surface border border-outline rounded-xl px-4 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary text-sm"
            required
          />
        </div>

        {/* Category, Difficulty & Publication Date */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1.5">
              Category / Domain
            </label>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              className="w-full bg-surface text-on-surface border border-outline rounded-xl px-3 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary text-sm"
            >
              {DEFAULT_CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>{cat}</option>
              ))}
              <option value="__CUSTOM__">+ Custom Category...</option>
            </select>
            {category === '__CUSTOM__' && (
              <input
                type="text"
                value={customCategory}
                onChange={(e) => setCustomCategory(e.target.value)}
                placeholder="Enter custom category"
                className="mt-2 w-full bg-surface text-on-surface border border-outline rounded-xl px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-primary"
                required
              />
            )}
          </div>

          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1.5">
              Difficulty Level
            </label>
            <select
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value)}
              className="w-full bg-surface text-on-surface border border-outline rounded-xl px-3 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary text-sm"
            >
              <option value="Beginner">Beginner</option>
              <option value="Intermediate">Intermediate</option>
              <option value="Advanced">Advanced</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1.5 flex items-center gap-1">
              <Calendar className="w-3.5 h-3.5 text-primary" />
              Date of Publication
            </label>
            <input
              type="date"
              value={publishedDate}
              onChange={(e) => setPublishedDate(e.target.value)}
              className="w-full bg-surface text-on-surface border border-outline rounded-xl px-3 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary text-sm"
            />
          </div>
        </div>

        {/* Related Department / Sector & Organization */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1.5">
              Related Department / Sector
            </label>
            <input
              type="text"
              value={department}
              onChange={(e) => setDepartment(e.target.value)}
              placeholder="e.g. Urban Development / Higher Education / Health"
              className="w-full bg-surface text-on-surface border border-outline rounded-xl px-3.5 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-label font-bold text-on-surface mb-1.5">
              Organization / Agency
            </label>
            <input
              type="text"
              value={organization}
              onChange={(e) => setOrganization(e.target.value)}
              placeholder="e.g. Odisha Innovation Mission / Smart India Hackathon"
              className="w-full bg-surface text-on-surface border border-outline rounded-xl px-3.5 py-2.5 focus:outline-none focus:ring-2 focus:ring-primary text-sm"
            />
          </div>
        </div>

        {/* Location: State, District, City */}
        <div className="p-4 rounded-2xl bg-surface-container-low/60 border border-outline-variant/30 space-y-3">
          <div className="flex items-center gap-2 text-xs font-label font-bold text-on-surface">
            <MapPin className="w-4 h-4 text-primary" />
            Location (Optional)
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <div>
              <label className="block text-[11px] font-label font-semibold text-on-surface-variant mb-1">
                State / UT
              </label>
              <select
                value={stateName}
                onChange={(e) => {
                  setStateName(e.target.value);
                  setDistrictName('');
                }}
                className="w-full bg-surface text-on-surface border border-outline rounded-xl px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary"
              >
                <option value="">All India / Select State</option>
                {states.map((st) => (
                  <option key={st.id} value={st.name}>{st.name}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-[11px] font-label font-semibold text-on-surface-variant mb-1">
                District
              </label>
              {districts.length > 0 ? (
                <select
                  value={districtName}
                  onChange={(e) => setDistrictName(e.target.value)}
                  className="w-full bg-surface text-on-surface border border-outline rounded-xl px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary"
                >
                  <option value="">Select District</option>
                  {districts.map((d) => (
                    <option key={d.id} value={d.name}>{d.name}</option>
                  ))}
                </select>
              ) : (
                <input
                  type="text"
                  value={districtName}
                  onChange={(e) => setDistrictName(e.target.value)}
                  placeholder="Enter district"
                  className="w-full bg-surface text-on-surface border border-outline rounded-xl px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary"
                />
              )}
            </div>
            <div>
              <label className="block text-[11px] font-label font-semibold text-on-surface-variant mb-1">
                City / Town
              </label>
              <input
                type="text"
                value={city}
                onChange={(e) => setCity(e.target.value)}
                placeholder="e.g. Berhampur"
                className="w-full bg-surface text-on-surface border border-outline rounded-xl px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary"
              />
            </div>
          </div>
        </div>

        {/* Detailed Problem Description */}
        <div className="border border-outline-variant/40 rounded-2xl p-4 bg-surface-container-lowest space-y-2">
          <div className="flex items-center justify-between">
            <label className="text-sm font-label font-bold text-on-surface flex items-center gap-2">
              <FileText className="w-4 h-4 text-primary" />
              Detailed Problem Description
            </label>
            <span className="text-[11px] font-label text-on-surface-variant bg-surface-container-high px-2.5 py-0.5 rounded-full">
              Text / Guidelines
            </span>
          </div>
          <textarea
            rows={4}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Describe the background context, problem scope, target beneficiaries, and expected outcomes..."
            className="w-full bg-surface text-on-surface border border-outline rounded-xl p-3.5 focus:outline-none focus:ring-2 focus:ring-primary text-sm font-body leading-relaxed"
          />
        </div>

        {/* Additional Relevant Information */}
        <div>
          <label className="block text-xs font-label font-bold text-on-surface mb-1.5">
            Additional Relevant Information (Evaluation Criteria, Constraints, Contact / References)
          </label>
          <textarea
            rows={2}
            value={additionalInfo}
            onChange={(e) => setAdditionalInfo(e.target.value)}
            placeholder="Optional notes, dataset links, submission guidelines, or coordinator contact details..."
            className="w-full bg-surface text-on-surface border border-outline rounded-xl p-3 focus:outline-none focus:ring-2 focus:ring-primary text-sm font-body"
          />
        </div>

        {/* PDF Document Attachments (Multiple) */}
        <div className="border border-outline-variant/40 rounded-2xl p-4 bg-surface-container-lowest space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <UploadCloud className="w-5 h-5 text-primary" />
              <label className="text-sm font-label font-bold text-on-surface">
                PDF Document Attachments (Multiple Allowed)
              </label>
            </div>
            <span className="text-[11px] font-label text-on-surface-variant bg-surface-container-high px-2.5 py-0.5 rounded-full">
              Max 10MB per PDF
            </span>
          </div>

          {/* Existing attachments when editing */}
          {existingAttachments.length > 0 && !removeAllFiles && (
            <div className="space-y-2">
              {existingAttachments.map((att) => (
                <div
                  key={att.id}
                  className="p-2.5 bg-surface-container-low border border-outline-variant/40 rounded-xl flex items-center justify-between gap-2"
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <FileText className="w-4 h-4 text-primary flex-shrink-0" />
                    <div className="min-w-0">
                      <p className="text-xs font-bold text-on-surface truncate">{att.filename}</p>
                      <p className="text-[11px] text-on-surface-variant">
                        Uploaded {new Date(att.uploaded_at).toLocaleDateString()}
                        {att.file_size ? ` • ${(att.file_size / 1024).toFixed(0)} KB` : ''}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-1.5 flex-shrink-0">
                    <a
                      href={att.file_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="p-1.5 text-primary hover:bg-primary/10 rounded-lg"
                      title="View PDF"
                    >
                      <ExternalLink className="w-4 h-4" />
                    </a>
                    <a
                      href={getAttachmentDownloadUrl(initialData.id, att.id)}
                      className="p-1.5 text-on-surface-variant hover:bg-surface-container-high rounded-lg"
                      title="Download PDF"
                    >
                      <Download className="w-4 h-4" />
                    </a>
                    <button
                      type="button"
                      onClick={() => handleDeleteExistingAttachment(att.id)}
                      className="p-1.5 text-error hover:bg-error-container/30 rounded-lg"
                      title="Delete attachment"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}

          {legacyFileUrl && !removeAllFiles && (
            <div className="p-3 bg-secondary-container/20 border border-secondary-container/40 rounded-xl flex items-center justify-between">
              <div className="flex items-center gap-2 text-xs text-on-surface">
                <FileText className="w-4 h-4 text-primary" />
                <span>Existing attached PDF is preserved</span>
              </div>
              <button
                type="button"
                onClick={() => setRemoveAllFiles(true)}
                className="text-xs text-error font-bold px-2 py-1 hover:bg-error-container/20 rounded"
              >
                Remove
              </button>
            </div>
          )}

          {/* Newly queued PDFs */}
          {selectedFiles.length > 0 && (
            <div className="space-y-2">
              {selectedFiles.map((file, idx) => (
                <div
                  key={`${file.name}-${idx}`}
                  className="p-2.5 bg-primary-container/15 border border-primary/30 rounded-xl flex items-center justify-between"
                >
                  <div className="flex items-center gap-2.5 min-w-0">
                    <div className="px-2 py-1 rounded-md bg-primary/20 text-primary text-[10px] font-bold">
                      PDF
                    </div>
                    <div className="min-w-0">
                      <p className="text-xs font-bold text-on-surface truncate">{file.name}</p>
                      <p className="text-[11px] text-on-surface-variant">
                        {(file.size / (1024 * 1024)).toFixed(2)} MB
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleRemoveQueuedFile(idx)}
                    className="p-1 text-on-surface-variant hover:text-error transition-colors"
                    title="Remove queued file"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>
              ))}
            </div>
          )}

          <div
            onDragOver={(e) => {
              e.preventDefault();
              setIsDragOver(true);
            }}
            onDragLeave={() => setIsDragOver(false)}
            onDrop={handleDrop}
            onClick={() => fileInputRef.current?.click()}
            className={`border-2 border-dashed rounded-2xl p-5 text-center cursor-pointer transition-all ${
              isDragOver
                ? 'border-primary bg-primary-container/20'
                : 'border-outline-variant/60 hover:border-primary/60 bg-surface/50'
            }`}
          >
            <input
              type="file"
              ref={fileInputRef}
              onChange={handleFileChange}
              accept="application/pdf"
              multiple
              className="hidden"
            />
            <UploadCloud className="w-8 h-8 text-primary/70 mx-auto mb-1.5" />
            <p className="font-label font-semibold text-sm text-on-surface">
              Click to Upload PDF(s) or drag and drop
            </p>
            <p className="text-xs text-on-surface-variant mt-0.5">
              Select one or multiple PDF files (.pdf, max 10MB each)
            </p>
          </div>
        </div>

        {/* Action Buttons */}
        <div className="flex justify-end items-center gap-3 pt-3 border-t border-outline-variant/20">
          <button
            type="button"
            onClick={onClose}
            disabled={loading}
            className="px-5 py-2.5 rounded-xl font-label font-semibold text-sm text-on-surface-variant hover:bg-surface-container-high transition-colors"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={loading}
            className="bg-primary text-on-primary px-6 py-2.5 rounded-xl font-label font-semibold text-sm flex items-center gap-2 hover:bg-primary/90 transition-all shadow-md disabled:opacity-50"
          >
            {loading && <Loader2 className="w-4 h-4 animate-spin" />}
            {initialData ? 'Save Changes' : 'Publish Problem Statement'}
          </button>
        </div>
      </form>
    </Modal>
  );
};

export default AddProblemStatementModal;
