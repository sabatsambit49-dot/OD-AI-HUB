import React, { useState, useEffect, useRef } from 'react';
import Modal from '../common/Modal';
import {
  FileText,
  UploadCloud,
  ExternalLink,
  Download,
  Calendar,
  Building2,
  Tag,
  Award,
  Edit3,
  Trash2,
  Copy,
  Check,
  FileCheck,
  MapPin,
  Share2,
  Eye,
  EyeOff,
  Info,
  Layers,
  Loader2,
  AlertCircle,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import {
  uploadProblemStatementAttachments,
  deleteProblemStatementAttachment,
  getAttachmentDownloadUrl,
} from '../../api/problemStatementApi';

const ProblemStatementDetailModal = ({
  isOpen,
  onClose,
  statement,
  onEdit,
  onRequestDelete,
  onStatementUpdated,
}) => {
  const { isEditor } = useAuth();
  const [copiedText, setCopiedText] = useState(false);
  const [copiedLink, setCopiedLink] = useState(false);
  const [previewPdfUrl, setPreviewPdfUrl] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState('');
  const quickFileInputRef = useRef(null);

  const attachments = statement?.attachments || [];
  const legacyUrl = attachments.length === 0 ? statement?.file_url : null;

  useEffect(() => {
    if (isOpen && statement) {
      if (attachments.length > 0) {
        setPreviewPdfUrl(attachments[0].file_url);
      } else if (statement.file_url) {
        setPreviewPdfUrl(statement.file_url);
      } else {
        setPreviewPdfUrl(null);
      }
      setUploadError('');
    }
  }, [isOpen, statement?.id]);

  if (!isOpen || !statement) return null;

  const handleCopyText = () => {
    if (statement.description) {
      navigator.clipboard.writeText(statement.description);
      setCopiedText(true);
      setTimeout(() => setCopiedText(false), 2000);
    }
  };

  const handleShareLink = () => {
    const shareUrl = `${window.location.origin}/problem-statements?statement=${statement.id}`;
    if (navigator.share) {
      navigator
        .share({
          title: statement.title,
          text: `Problem Statement: ${statement.title}`,
          url: shareUrl,
        })
        .catch(() => {});
    }
    navigator.clipboard?.writeText(shareUrl);
    setCopiedLink(true);
    setTimeout(() => setCopiedLink(false), 2500);
  };

  const handleQuickPdfUpload = async (e) => {
    const files = Array.from(e.target.files || []);
    e.target.value = '';
    if (files.length === 0) return;

    for (const f of files) {
      if (!f.name.toLowerCase().endsWith('.pdf')) {
        setUploadError(`"${f.name}" is not a valid PDF file (.pdf).`);
        return;
      }
      if (f.size > 10 * 1024 * 1024) {
        setUploadError(`"${f.name}" exceeds the 10MB file size limit.`);
        return;
      }
    }

    setUploading(true);
    setUploadError('');
    try {
      const fd = new FormData();
      for (const f of files) fd.append('files', f);
      const updated = await uploadProblemStatementAttachments(statement.id, fd);
      if (updated.attachments?.length > 0) {
        setPreviewPdfUrl(updated.attachments[updated.attachments.length - 1].file_url);
      }
      onStatementUpdated?.(updated);
    } catch (err) {
      setUploadError(err.response?.data?.detail || 'Failed to upload PDF document.');
    } finally {
      setUploading(false);
    }
  };

  const handleDeleteAttachment = async (att) => {
    try {
      const updated = await deleteProblemStatementAttachment(statement.id, att.id);
      if (previewPdfUrl === att.file_url) {
        setPreviewPdfUrl(updated.attachments?.[0]?.file_url || null);
      }
      onStatementUpdated?.(updated);
    } catch (err) {
      setUploadError(err.response?.data?.detail || 'Failed to remove PDF attachment.');
    }
  };

  const getDifficultyColor = (difficulty) => {
    switch (difficulty?.toLowerCase()) {
      case 'beginner':
        return 'bg-emerald-500/10 text-emerald-700 dark:text-emerald-300 border-emerald-500/20';
      case 'advanced':
        return 'bg-amber-500/10 text-amber-700 dark:text-amber-300 border-amber-500/20';
      case 'intermediate':
      default:
        return 'bg-terracotta/10 text-terracotta border-terracotta/20';
    }
  };

  const locationStr = [statement.city, statement.district_name, statement.state_name]
    .filter(Boolean)
    .join(', ');
  const pubDate = statement.published_date || statement.created_at;

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title="Problem Statement Details"
      maxWidth="max-w-4xl"
    >
      <div className="space-y-6">
        {/* Header Block */}
        <div className="border-b border-outline-variant/20 pb-5">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
            <div className="flex flex-wrap items-center gap-2">
              {statement.category && (
                <span className="px-3 py-1 bg-primary-container text-on-primary-container text-xs font-label font-bold rounded-full flex items-center gap-1.5">
                  <Tag className="w-3.5 h-3.5" />
                  {statement.category}
                </span>
              )}
              {statement.difficulty && (
                <span className={`px-3 py-1 text-xs font-label font-bold rounded-full border ${getDifficultyColor(statement.difficulty)} flex items-center gap-1.5`}>
                  <Award className="w-3.5 h-3.5" />
                  {statement.difficulty}
                </span>
              )}
              {statement.department && (
                <span className="px-3 py-1 bg-secondary-container text-on-secondary-container text-xs font-label font-semibold rounded-full flex items-center gap-1.5">
                  <Layers className="w-3.5 h-3.5" />
                  {statement.department}
                </span>
              )}
              {statement.organization && (
                <span className="px-3 py-1 bg-surface-container-high text-on-surface-variant text-xs font-label font-medium rounded-full flex items-center gap-1.5">
                  <Building2 className="w-3.5 h-3.5" />
                  {statement.organization}
                </span>
              )}
            </div>

            <button
              onClick={handleShareLink}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-surface-container-high hover:bg-primary hover:text-on-primary text-xs font-label font-bold text-on-surface transition-colors"
              title="Copy shareable link to this problem statement"
            >
              {copiedLink ? <Check className="w-3.5 h-3.5" /> : <Share2 className="w-3.5 h-3.5" />}
              {copiedLink ? 'Link Copied!' : 'Share'}
            </button>
          </div>

          <h2 className="font-headline text-2xl font-bold text-on-surface leading-snug">
            {statement.title}
          </h2>

          <div className="flex flex-wrap items-center gap-4 text-xs text-on-surface-variant font-label mt-2.5">
            {pubDate && (
              <span className="flex items-center gap-1.5">
                <Calendar className="w-3.5 h-3.5 text-primary" />
                Published: {new Date(pubDate).toLocaleDateString(undefined, { dateStyle: 'medium' })}
              </span>
            )}
            {locationStr && (
              <span className="flex items-center gap-1.5">
                <MapPin className="w-3.5 h-3.5 text-primary" />
                {locationStr}
              </span>
            )}
          </div>
        </div>

        {/* Content Section: Text Description */}
        {statement.description && (
          <div className="bg-surface-container-lowest border border-outline-variant/30 rounded-2xl p-6 shadow-sm space-y-3">
            <div className="flex items-center justify-between border-b border-outline-variant/20 pb-3">
              <h3 className="font-headline text-lg font-bold text-on-surface flex items-center gap-2">
                <FileText className="w-5 h-5 text-primary" />
                Problem Description & Requirements
              </h3>
              <button
                onClick={handleCopyText}
                className="flex items-center gap-1.5 text-xs font-label font-semibold text-on-surface-variant hover:text-primary transition-colors px-2.5 py-1.5 rounded-lg hover:bg-surface-container-high"
                title="Copy text description"
              >
                {copiedText ? <Check className="w-4 h-4 text-emerald-600" /> : <Copy className="w-4 h-4" />}
                <span>{copiedText ? 'Copied!' : 'Copy Text'}</span>
              </button>
            </div>
            <div className="prose max-w-none text-on-surface font-body text-base whitespace-pre-wrap leading-relaxed">
              {statement.description}
            </div>
          </div>
        )}

        {/* Additional Relevant Info */}
        {statement.additional_info && (
          <div className="bg-surface-container-low/60 border border-outline-variant/30 rounded-2xl p-5 space-y-2">
            <h3 className="font-headline text-sm font-bold text-on-surface flex items-center gap-2">
              <Info className="w-4 h-4 text-primary" />
              Additional Relevant Information
            </h3>
            <p className="text-sm font-body text-on-surface-variant whitespace-pre-wrap leading-relaxed">
              {statement.additional_info}
            </p>
          </div>
        )}

        {/* Content Section: Attached PDF Documents */}
        <div className="bg-surface-container-lowest border border-outline-variant/30 rounded-2xl p-6 shadow-sm space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-outline-variant/20 pb-3">
            <div>
              <h3 className="font-headline text-lg font-bold text-on-surface flex items-center gap-2">
                <FileCheck className="w-5 h-5 text-primary" />
                Attached PDF Documents ({attachments.length || (legacyUrl ? 1 : 0)})
              </h3>
              <p className="text-xs text-on-surface-variant mt-0.5">
                Preview documents inline on this page or download them directly.
              </p>
            </div>
            {isEditor && (
              <div>
                <input
                  ref={quickFileInputRef}
                  type="file"
                  accept="application/pdf"
                  multiple
                  onChange={handleQuickPdfUpload}
                  className="hidden"
                />
                <button
                  type="button"
                  disabled={uploading}
                  onClick={() => quickFileInputRef.current?.click()}
                  className="bg-primary text-on-primary px-4 py-2 rounded-xl text-xs font-label font-semibold flex items-center gap-1.5 hover:bg-primary/90 transition-colors shadow-sm disabled:opacity-50"
                >
                  {uploading ? <Loader2 className="w-4 h-4 animate-spin" /> : <UploadCloud className="w-4 h-4" />}
                  {uploading ? 'Uploading...' : 'Upload PDF'}
                </button>
              </div>
            )}
          </div>

          {uploadError && (
            <div className="bg-error-container text-on-error-container p-3 rounded-xl text-xs font-label flex items-center gap-2">
              <AlertCircle className="w-4 h-4 flex-shrink-0" />
              <span>{uploadError}</span>
            </div>
          )}

          {attachments.length > 0 ? (
            <div className="space-y-2.5">
              {attachments.map((att) => {
                const isPreviewing = previewPdfUrl === att.file_url;
                return (
                  <div
                    key={att.id}
                    className={`p-3.5 rounded-xl border transition-colors flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${
                      isPreviewing
                        ? 'bg-primary-container/15 border-primary/40'
                        : 'bg-surface-container-low/50 border-outline-variant/30'
                    }`}
                  >
                    <div className="flex items-start gap-3 min-w-0">
                      <div className="p-2 rounded-lg bg-red-500/10 text-red-600 flex-shrink-0">
                        <FileText className="w-4 h-4" />
                      </div>
                      <div className="min-w-0">
                        <p className="text-sm font-label font-bold text-on-surface truncate">
                          {att.filename}
                        </p>
                        <p className="text-xs text-on-surface-variant font-body">
                          Uploaded on {new Date(att.uploaded_at).toLocaleDateString(undefined, { dateStyle: 'medium' })}
                          {att.file_size ? ` • ${(att.file_size / 1024).toFixed(0)} KB` : ''}
                        </p>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2 flex-shrink-0">
                      <button
                        type="button"
                        onClick={() => setPreviewPdfUrl(isPreviewing ? null : att.file_url)}
                        className="px-3 py-1.5 rounded-lg text-xs font-label font-semibold bg-primary text-on-primary hover:bg-primary/90 flex items-center gap-1.5"
                      >
                        {isPreviewing ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                        {isPreviewing ? 'Hide Preview' : 'View PDF'}
                      </button>
                      <a
                        href={getAttachmentDownloadUrl(statement.id, att.id)}
                        className="px-3 py-1.5 rounded-lg text-xs font-label font-semibold bg-surface-container-high text-on-surface hover:bg-surface-container-highest flex items-center gap-1.5"
                      >
                        <Download className="w-3.5 h-3.5" />
                        Download PDF
                      </a>
                      <a
                        href={att.file_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="p-1.5 rounded-lg text-on-surface-variant hover:text-primary hover:bg-surface-container-high"
                        title="Open in new tab"
                      >
                        <ExternalLink className="w-4 h-4" />
                      </a>
                      {isEditor && (
                        <button
                          type="button"
                          onClick={() => handleDeleteAttachment(att)}
                          className="p-1.5 rounded-lg text-error hover:bg-error-container/30"
                          title="Delete PDF attachment"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          ) : legacyUrl ? (
            <div className="p-3.5 rounded-xl bg-surface-container-low/50 border border-outline-variant/30 flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <FileText className="w-4 h-4 text-primary" />
                <div>
                  <p className="text-sm font-label font-bold text-on-surface">Attached Document.pdf</p>
                  <p className="text-xs text-on-surface-variant">
                    Uploaded on {new Date(statement.created_at).toLocaleDateString()}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setPreviewPdfUrl(previewPdfUrl === legacyUrl ? null : legacyUrl)}
                  className="px-3 py-1.5 rounded-lg text-xs font-label font-semibold bg-primary text-on-primary flex items-center gap-1.5"
                >
                  <Eye className="w-3.5 h-3.5" />
                  View PDF
                </button>
                <a
                  href={legacyUrl}
                  download
                  className="px-3 py-1.5 rounded-lg text-xs font-label font-semibold bg-surface-container-high text-on-surface flex items-center gap-1.5"
                >
                  <Download className="w-3.5 h-3.5" />
                  Download PDF
                </a>
              </div>
            </div>
          ) : (
            <p className="text-xs text-on-surface-variant italic">
              No PDF documents attached to this problem statement yet.
            </p>
          )}

          {/* Embedded PDF preview */}
          {previewPdfUrl && (
            <div className="w-full h-[460px] rounded-xl overflow-hidden border border-outline-variant/30 bg-surface-container-low">
              <iframe
                src={previewPdfUrl}
                title="Problem Statement PDF Preview"
                className="w-full h-full"
              />
            </div>
          )}
        </div>

        {/* Bottom Bar with Actions */}
        <div className="flex flex-wrap justify-between items-center gap-3 pt-4 border-t border-outline-variant/20">
          <div className="flex items-center gap-2">
            {isEditor && (
              <>
                <button
                  onClick={() => {
                    onClose();
                    onEdit(statement);
                  }}
                  className="bg-surface-container-high hover:bg-surface-container-highest text-on-surface px-4 py-2.5 rounded-xl font-label font-semibold text-xs flex items-center gap-1.5 transition-colors"
                >
                  <Edit3 className="w-4 h-4" />
                  Edit
                </button>
                <button
                  onClick={() => {
                    onClose();
                    onRequestDelete(statement);
                  }}
                  className="bg-error-container/30 hover:bg-error-container text-error px-4 py-2.5 rounded-xl font-label font-semibold text-xs flex items-center gap-1.5 transition-colors"
                >
                  <Trash2 className="w-4 h-4" />
                  Delete
                </button>
              </>
            )}
          </div>

          <button
            onClick={onClose}
            className="px-5 py-2 rounded-xl font-label font-semibold text-sm bg-surface-container-high text-on-surface hover:bg-surface-container-highest transition-colors"
          >
            Close
          </button>
        </div>
      </div>
    </Modal>
  );
};

export default ProblemStatementDetailModal;
