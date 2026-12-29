import React, { useState, useEffect, useMemo, useRef } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  Search,
  FileText,
  UploadCloud,
  Plus,
  Building2,
  Calendar,
  Download,
  ChevronRight,
  Filter,
  Loader2,
  AlertCircle,
  Lightbulb,
  FileCheck,
  MapPin,
  Edit3,
  Trash2,
  Share2,
  Eye,
  Layers,
  Check,
  AlertTriangle,
} from 'lucide-react';
import Modal from '../components/common/Modal';
import { useAuth } from '../context/AuthContext';
import {
  fetchProblemStatements,
  fetchCategories,
  fetchProblemStatementStates,
  deleteProblemStatement,
  uploadProblemStatementAttachments,
  getAttachmentDownloadUrl,
} from '../api/problemStatementApi';
import AddProblemStatementModal from '../components/problemStatements/AddProblemStatementModal';
import ProblemStatementDetailModal from '../components/problemStatements/ProblemStatementDetailModal';

const ProblemStatementsPage = () => {
  const { isEditor } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();

  const [statements, setStatements] = useState([]);
  const [categories, setCategories] = useState([]);
  const [statesList, setStatesList] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // Filters
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('');
  const [selectedDifficulty, setSelectedDifficulty] = useState('');
  const [selectedState, setSelectedState] = useState('');
  const [formatFilter, setFormatFilter] = useState('all'); // all, pdf, text

  // Modals & Selection
  const [addModalOpen, setAddModalOpen] = useState(false);
  const [editingStatement, setEditingStatement] = useState(null);
  const [selectedStatement, setSelectedStatement] = useState(null);
  const [detailModalOpen, setDetailModalOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  // Quick Upload PDF state
  const [uploadTargetId, setUploadTargetId] = useState(null);
  const [uploadingId, setUploadingId] = useState(null);
  const [copiedShareId, setCopiedShareId] = useState(null);
  const cardPdfInputRef = useRef(null);

  const loadData = async () => {
    try {
      setLoading(true);
      const [listRes, catRes, stRes] = await Promise.all([
        fetchProblemStatements(),
        fetchCategories(),
        fetchProblemStatementStates(),
      ]);
      const rows = listRes.problem_statements || [];
      setStatements(rows);
      setCategories(catRes || []);
      setStatesList(stRes || []);
      setSelectedStatement((prev) => {
        if (!prev) return null;
        return rows.find((r) => r.id === prev.id) || null;
      });
      setError(null);

      // Open directly if ?statement=<id> share link is visited
      const sharedId = Number(searchParams.get('statement'));
      if (sharedId) {
        const hit = rows.find((r) => r.id === sharedId);
        if (hit) {
          setSelectedStatement(hit);
          setDetailModalOpen(true);
        }
      }
    } catch (err) {
      console.error('Failed to load problem statements:', err);
      setError('Failed to load problem statements. Please ensure the backend is running.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const filteredStatements = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return statements.filter((item) => {
      const attMatch = (item.attachments || []).some((a) =>
        a.filename?.toLowerCase().includes(q)
      );
      const matchesSearch =
        !q ||
        item.title?.toLowerCase().includes(q) ||
        item.description?.toLowerCase().includes(q) ||
        item.organization?.toLowerCase().includes(q) ||
        item.department?.toLowerCase().includes(q) ||
        item.state_name?.toLowerCase().includes(q) ||
        item.district_name?.toLowerCase().includes(q) ||
        item.city?.toLowerCase().includes(q) ||
        item.additional_info?.toLowerCase().includes(q) ||
        attMatch;

      const matchesCategory =
        !selectedCategory ||
        (item.category && item.category.toLowerCase() === selectedCategory.toLowerCase());

      const matchesDifficulty =
        !selectedDifficulty ||
        (item.difficulty && item.difficulty.toLowerCase() === selectedDifficulty.toLowerCase());

      const matchesState =
        !selectedState ||
        (item.state_name && item.state_name.toLowerCase() === selectedState.toLowerCase());

      const hasPdf = (item.attachments?.length || 0) > 0 || Boolean(item.file_url);
      const matchesFormat =
        formatFilter === 'all' ||
        (formatFilter === 'pdf' && hasPdf) ||
        (formatFilter === 'text' && Boolean(item.description));

      return matchesSearch && matchesCategory && matchesDifficulty && matchesState && matchesFormat;
    });
  }, [statements, searchQuery, selectedCategory, selectedDifficulty, selectedState, formatFilter]);

  const handleOpenAddModal = () => {
    setEditingStatement(null);
    setAddModalOpen(true);
  };

  const handleEdit = (statement) => {
    setEditingStatement(statement);
    setAddModalOpen(true);
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await deleteProblemStatement(deleteTarget.id);
      setStatements((prev) => prev.filter((s) => s.id !== deleteTarget.id));
      if (selectedStatement?.id === deleteTarget.id) {
        setSelectedStatement(null);
        setDetailModalOpen(false);
      }
      setDeleteTarget(null);
    } catch (err) {
      console.error('Failed to delete problem statement:', err);
      alert(err.response?.data?.detail || 'Failed to delete problem statement. Please check your permissions.');
    } finally {
      setDeleting(false);
    }
  };

  const handleCardClick = (statement) => {
    setSelectedStatement(statement);
    setDetailModalOpen(true);
  };

  const handleTriggerUploadPdf = (e, statementId) => {
    e.stopPropagation();
    setUploadTargetId(statementId);
    cardPdfInputRef.current?.click();
  };

  const handleCardPdfSelected = async (e) => {
    const files = Array.from(e.target.files || []);
    e.target.value = '';
    const targetId = uploadTargetId;
    setUploadTargetId(null);
    if (!targetId || files.length === 0) return;

    for (const f of files) {
      if (!f.name.toLowerCase().endsWith('.pdf')) {
        alert(`"${f.name}" is not a valid PDF file (.pdf).`);
        return;
      }
      if (f.size > 10 * 1024 * 1024) {
        alert(`"${f.name}" exceeds the 10MB file size limit.`);
        return;
      }
    }

    setUploadingId(targetId);
    try {
      const fd = new FormData();
      for (const f of files) fd.append('files', f);
      const updated = await uploadProblemStatementAttachments(targetId, fd);
      setStatements((prev) => prev.map((s) => (s.id === targetId ? updated : s)));
      if (selectedStatement?.id === targetId) setSelectedStatement(updated);
    } catch (err) {
      alert(err.response?.data?.detail || 'Failed to upload PDF attachment.');
    } finally {
      setUploadingId(null);
    }
  };

  const handleShareCard = (e, statement) => {
    e.stopPropagation();
    const url = `${window.location.origin}/problem-statements?statement=${statement.id}`;
    navigator.clipboard?.writeText(url);
    setCopiedShareId(statement.id);
    setTimeout(() => setCopiedShareId(null), 2000);
  };

  const handleStatementUpdated = (updated) => {
    setStatements((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
    setSelectedStatement(updated);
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

  const hasActiveFilters = Boolean(
    searchQuery || selectedCategory || selectedDifficulty || selectedState || formatFilter !== 'all'
  );

  return (
    <div className="min-h-screen bg-surface p-6 md:p-12">
      {/* Hidden input for quick card Upload PDF */}
      <input
        ref={cardPdfInputRef}
        type="file"
        accept="application/pdf"
        multiple
        onChange={handleCardPdfSelected}
        className="hidden"
      />

      <div className="max-w-7xl mx-auto space-y-8">
        {/* Banner Section */}
        <div className="bg-gradient-to-r from-primary to-primary-container p-8 rounded-3xl shadow-md text-on-primary">
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-6">
            <div>
              <div className="flex items-center gap-3 mb-2">
                <span className="p-2.5 rounded-2xl bg-on-primary/10 backdrop-blur-md">
                  <Lightbulb className="w-8 h-8" />
                </span>
                <h1 className="font-headline text-3xl md:text-4xl font-bold tracking-tight">
                  Problem Statements
                </h1>
              </div>
              <p className="text-on-primary/90 text-base md:text-lg max-w-2xl font-body">
                Browse, preview, download, and share public challenge statements across sectors and locations. Authorized coordinators can publish, update, attach multiple PDFs, and manage records.
              </p>
            </div>

            {isEditor && (
              <button
                onClick={handleOpenAddModal}
                className="bg-on-primary text-primary px-6 py-3.5 rounded-2xl font-label font-bold flex items-center gap-2.5 hover:bg-on-primary/95 transition-all shadow-md active:scale-95 flex-shrink-0"
              >
                <Plus className="w-5 h-5" />
                <span>Add Problem Statement</span>
              </button>
            )}
          </div>
        </div>

        {loading ? (
          <div className="flex flex-col items-center justify-center py-24 space-y-4">
            <Loader2 className="w-12 h-12 text-primary animate-spin" />
            <p className="text-on-surface-variant font-label text-lg">Loading problem statements...</p>
          </div>
        ) : error ? (
          <div className="bg-error-container text-on-error-container p-6 rounded-2xl flex items-center gap-4">
            <AlertCircle className="w-8 h-8 flex-shrink-0" />
            <div>
              <h3 className="font-bold font-headline text-lg">Error</h3>
              <p>{error}</p>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-4 gap-8">
            {/* Sidebar Filters */}
            <div className="lg:col-span-1">
              <div className="bg-surface-container-low p-6 rounded-2xl shadow-sm border border-outline-variant/30 sticky top-24 space-y-5">
                <div className="flex items-center justify-between pb-3 border-b border-outline-variant/20">
                  <h2 className="font-headline text-xl font-bold text-on-surface flex items-center gap-2">
                    <Filter className="w-5 h-5 text-primary" />
                    Filters
                  </h2>
                  {hasActiveFilters && (
                    <button
                      onClick={() => {
                        setSearchQuery('');
                        setSelectedCategory('');
                        setSelectedDifficulty('');
                        setSelectedState('');
                        setFormatFilter('all');
                      }}
                      className="text-xs font-label font-bold text-primary hover:underline"
                    >
                      Reset All
                    </button>
                  )}
                </div>

                {/* Search Input */}
                <div>
                  <label className="block text-sm font-label font-bold text-on-surface mb-2">
                    Search Keywords
                  </label>
                  <div className="relative">
                    <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-on-surface-variant" />
                    <input
                      type="text"
                      placeholder="Title, sector, city, PDF name..."
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      className="w-full bg-surface text-on-surface border border-outline rounded-xl pl-10 pr-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary"
                    />
                  </div>
                </div>

                {/* Category Filter */}
                <div>
                  <label className="block text-sm font-label font-bold text-on-surface mb-2">
                    Category / Domain
                  </label>
                  <select
                    value={selectedCategory}
                    onChange={(e) => setSelectedCategory(e.target.value)}
                    className="w-full bg-surface text-on-surface border border-outline rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary"
                  >
                    <option value="">All Categories ({categories.length})</option>
                    {categories.map((cat) => (
                      <option key={cat} value={cat}>{cat}</option>
                    ))}
                  </select>
                </div>

                {/* Location State Filter */}
                {statesList.length > 0 && (
                  <div>
                    <label className="block text-sm font-label font-bold text-on-surface mb-2">
                      Location (State / UT)
                    </label>
                    <select
                      value={selectedState}
                      onChange={(e) => setSelectedState(e.target.value)}
                      className="w-full bg-surface text-on-surface border border-outline rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary"
                    >
                      <option value="">All Locations</option>
                      {statesList.map((st) => (
                        <option key={st} value={st}>{st}</option>
                      ))}
                    </select>
                  </div>
                )}

                {/* Difficulty Filter */}
                <div>
                  <label className="block text-sm font-label font-bold text-on-surface mb-2">
                    Difficulty Level
                  </label>
                  <select
                    value={selectedDifficulty}
                    onChange={(e) => setSelectedDifficulty(e.target.value)}
                    className="w-full bg-surface text-on-surface border border-outline rounded-xl px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary"
                  >
                    <option value="">All Levels</option>
                    <option value="Beginner">Beginner</option>
                    <option value="Intermediate">Intermediate</option>
                    <option value="Advanced">Advanced</option>
                  </select>
                </div>

                {/* Format Filter */}
                <div>
                  <label className="block text-sm font-label font-bold text-on-surface mb-2">
                    Content Format
                  </label>
                  <div className="grid grid-cols-3 gap-1.5 p-1 bg-surface rounded-xl border border-outline">
                    {['all', 'pdf', 'text'].map((fmt) => (
                      <button
                        key={fmt}
                        type="button"
                        onClick={() => setFormatFilter(fmt)}
                        className={`py-1.5 px-2 rounded-lg text-xs font-label font-bold transition-all text-center uppercase ${
                          formatFilter === fmt
                            ? 'bg-primary text-on-primary shadow-sm'
                            : 'text-on-surface-variant hover:text-on-surface'
                        }`}
                      >
                        {fmt}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Results Count */}
                <div className="pt-4 border-t border-outline-variant/20">
                  <div className="text-xs font-label text-on-surface-variant uppercase tracking-wider font-semibold">
                    Matching Results
                  </div>
                  <div className="text-2xl font-headline font-bold text-on-surface mt-1">
                    {filteredStatements.length}
                    <span className="text-sm font-normal text-on-surface-variant ml-1.5">
                      statement{filteredStatements.length !== 1 ? 's' : ''}
                    </span>
                  </div>
                </div>
              </div>
            </div>

            {/* Results Grid Area */}
            <div className="lg:col-span-3 space-y-6">
              {filteredStatements.length === 0 ? (
                <div className="text-center p-12 md:p-16 bg-surface-container-lowest rounded-3xl border-2 border-dashed border-outline-variant/60 shadow-sm space-y-4">
                  <div className="w-16 h-16 rounded-2xl bg-primary/10 text-primary flex items-center justify-center mx-auto">
                    <Lightbulb className="w-8 h-8" />
                  </div>
                  <h3 className="font-headline text-2xl font-bold text-on-surface">
                    No Problem Statements Found
                  </h3>
                  <p className="text-on-surface-variant font-body max-w-md mx-auto text-sm leading-relaxed">
                    {statements.length === 0
                      ? 'No problem statements have been published yet.'
                      : 'No statements match your current search or filter criteria.'}
                  </p>
                  {isEditor && (
                    <button
                      onClick={handleOpenAddModal}
                      className="inline-flex items-center gap-2 bg-primary text-on-primary px-6 py-3 rounded-xl font-label font-semibold text-sm hover:bg-primary/90 transition-all shadow-md"
                    >
                      <Plus className="w-4 h-4" />
                      Add Problem Statement
                    </button>
                  )}
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                  {filteredStatements.map((statement, idx) => {
                    const attachments = statement.attachments || [];
                    const primaryAtt = attachments[0];
                    const hasPdf = attachments.length > 0 || Boolean(statement.file_url);
                    const locationStr = [statement.city, statement.district_name, statement.state_name]
                      .filter(Boolean)
                      .join(', ');
                    const pubDate = statement.published_date || statement.created_at;

                    return (
                      <div
                        key={statement.id}
                        onClick={() => handleCardClick(statement)}
                        style={{ animationDelay: `${Math.min(idx, 8) * 45}ms` }}
                        className="stagger-item curator-card bg-surface-container-lowest hover:bg-surface-container-low/60 p-6 rounded-3xl shadow-sm border border-outline-variant/35 cursor-pointer flex flex-col justify-between group"
                      >
                        <div>
                          {/* Top Meta Row */}
                          <div className="flex items-center justify-between gap-2 mb-3">
                            <div className="w-8 h-8 rounded-xl bg-secondary-container text-on-secondary-container flex items-center justify-center font-bold text-xs flex-shrink-0">
                              #{idx + 1}
                            </div>

                            <div className="flex flex-wrap items-center gap-1.5 justify-end">
                              {statement.difficulty && (
                                <span className={`px-2.5 py-0.5 text-[11px] font-label font-bold rounded-full border ${getDifficultyColor(statement.difficulty)}`}>
                                  {statement.difficulty}
                                </span>
                              )}
                              {statement.category && (
                                <span className="px-2.5 py-0.5 bg-primary-container/60 text-primary text-[11px] font-label font-bold rounded-full truncate max-w-[140px]">
                                  {statement.category}
                                </span>
                              )}
                            </div>
                          </div>

                          {/* Title */}
                          <h3 className="font-headline font-bold text-on-surface text-lg mb-2 leading-snug group-hover:text-primary transition-colors line-clamp-2">
                            {statement.title}
                          </h3>

                          {/* Meta details */}
                          <div className="space-y-1 mb-3 text-xs font-label text-on-surface-variant">
                            {(statement.department || statement.organization) && (
                              <div className="flex items-center gap-1.5 truncate">
                                {statement.department ? (
                                  <Layers className="w-3.5 h-3.5 flex-shrink-0 text-primary" />
                                ) : (
                                  <Building2 className="w-3.5 h-3.5 flex-shrink-0 text-primary" />
                                )}
                                <span className="truncate">
                                  {[statement.department, statement.organization].filter(Boolean).join(' • ')}
                                </span>
                              </div>
                            )}
                            {locationStr && (
                              <div className="flex items-center gap-1.5 truncate">
                                <MapPin className="w-3.5 h-3.5 flex-shrink-0 text-primary" />
                                <span className="truncate">{locationStr}</span>
                              </div>
                            )}
                            {pubDate && (
                              <div className="flex items-center gap-1.5">
                                <Calendar className="w-3.5 h-3.5 flex-shrink-0" />
                                <span>{new Date(pubDate).toLocaleDateString(undefined, { dateStyle: 'medium' })}</span>
                              </div>
                            )}
                          </div>

                          {/* Description snippet */}
                          {statement.description && (
                            <p className="text-on-surface-variant font-body text-sm line-clamp-3 mb-3 leading-relaxed">
                              {statement.description}
                            </p>
                          )}

                          {/* Attachments summary */}
                          {attachments.length > 0 && (
                            <div className="mb-3 space-y-1">
                              {attachments.slice(0, 2).map((att) => (
                                <div
                                  key={att.id}
                                  className="flex items-center justify-between text-[11px] px-2.5 py-1.5 rounded-lg bg-surface-container-low border border-outline-variant/30"
                                >
                                  <span className="flex items-center gap-1.5 font-label font-semibold text-on-surface truncate">
                                    <FileCheck className="w-3.5 h-3.5 text-red-600 flex-shrink-0" />
                                    <span className="truncate">{att.filename}</span>
                                  </span>
                                  <span className="text-on-surface-variant flex-shrink-0 ml-2">
                                    {new Date(att.uploaded_at).toLocaleDateString()}
                                  </span>
                                </div>
                              ))}
                              {attachments.length > 2 && (
                                <p className="text-[11px] font-label font-bold text-primary pl-1">
                                  +{attachments.length - 2} more PDF attachment{attachments.length - 2 !== 1 ? 's' : ''}
                                </p>
                              )}
                            </div>
                          )}
                        </div>

                        {/* Action Bar */}
                        <div className="pt-3 border-t border-outline-variant/20 space-y-2.5 mt-1">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <div className="flex flex-wrap items-center gap-1.5">
                              {hasPdf && (
                                <>
                                  <button
                                    type="button"
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      handleCardClick(statement);
                                    }}
                                    className="inline-flex items-center gap-1 px-2.5 py-1 bg-primary/10 text-primary hover:bg-primary hover:text-on-primary text-[11px] font-label font-bold rounded-lg transition-colors"
                                  >
                                    <Eye className="w-3.5 h-3.5" />
                                    View PDF
                                  </button>
                                  <a
                                    href={
                                      primaryAtt
                                        ? getAttachmentDownloadUrl(statement.id, primaryAtt.id)
                                        : statement.file_url
                                    }
                                    download={!primaryAtt ? true : undefined}
                                    onClick={(e) => e.stopPropagation()}
                                    className="inline-flex items-center gap-1 px-2.5 py-1 bg-surface-container-high text-on-surface hover:bg-surface-container-highest text-[11px] font-label font-bold rounded-lg transition-colors"
                                  >
                                    <Download className="w-3.5 h-3.5" />
                                    Download PDF
                                  </a>
                                </>
                              )}

                              <button
                                type="button"
                                onClick={(e) => handleShareCard(e, statement)}
                                className="inline-flex items-center gap-1 px-2.5 py-1 bg-surface-container-high text-on-surface hover:bg-surface-container-highest text-[11px] font-label font-semibold rounded-lg transition-colors"
                                title="Share direct link"
                              >
                                {copiedShareId === statement.id ? (
                                  <Check className="w-3 h-3 text-emerald-600" />
                                ) : (
                                  <Share2 className="w-3 h-3" />
                                )}
                                {copiedShareId === statement.id ? 'Copied' : 'Share'}
                              </button>
                            </div>

                            <div className="flex items-center gap-1 text-primary text-xs font-label font-bold group-hover:translate-x-0.5 transition-transform">
                              <span>Details</span>
                              <ChevronRight className="w-4 h-4" />
                            </div>
                          </div>

                          {/* Authorized Editor / Admin Action Row */}
                          {isEditor && (
                            <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-outline-variant/15">
                              <button
                                type="button"
                                onClick={(e) => handleTriggerUploadPdf(e, statement.id)}
                                disabled={uploadingId === statement.id}
                                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-secondary-container text-on-secondary-container hover:opacity-90 text-[11px] font-label font-bold transition-opacity disabled:opacity-50"
                              >
                                {uploadingId === statement.id ? (
                                  <Loader2 className="w-3 h-3 animate-spin" />
                                ) : (
                                  <UploadCloud className="w-3 h-3" />
                                )}
                                Upload PDF
                              </button>
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handleEdit(statement);
                                }}
                                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-surface-container-high text-on-surface hover:bg-surface-container-highest text-[11px] font-label font-semibold"
                              >
                                <Edit3 className="w-3 h-3" />
                                Edit
                              </button>
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  setDeleteTarget(statement);
                                }}
                                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-error-container/30 text-error hover:bg-error-container text-[11px] font-label font-semibold ml-auto"
                              >
                                <Trash2 className="w-3 h-3" />
                                Delete
                              </button>
                            </div>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        )}

        {/* Add / Edit Modal */}
        <AddProblemStatementModal
          isOpen={addModalOpen}
          onClose={() => {
            setAddModalOpen(false);
            setEditingStatement(null);
          }}
          onSuccess={loadData}
          initialData={editingStatement}
        />

        {/* Details & Inline PDF Preview Modal */}
        <ProblemStatementDetailModal
          isOpen={detailModalOpen}
          onClose={() => {
            setDetailModalOpen(false);
            setSelectedStatement(null);
            if (searchParams.has('statement')) {
              searchParams.delete('statement');
              setSearchParams(searchParams, { replace: true });
            }
          }}
          statement={selectedStatement}
          onEdit={handleEdit}
          onRequestDelete={(stmt) => setDeleteTarget(stmt)}
          onStatementUpdated={handleStatementUpdated}
        />

        {/* Delete Confirmation Popup */}
        <Modal
          isOpen={Boolean(deleteTarget)}
          onClose={() => !deleting && setDeleteTarget(null)}
          title="Confirm Permanent Deletion"
          maxWidth="max-w-md"
        >
          {deleteTarget && (
            <div className="space-y-4">
              <div className="p-4 rounded-2xl bg-error-container/25 border border-error/30 flex items-start gap-3">
                <AlertTriangle className="w-5 h-5 text-error flex-shrink-0 mt-0.5" />
                <div className="text-sm font-body text-on-surface">
                  <p className="font-bold text-error mb-1">
                    Are you sure you want to delete this problem statement?
                  </p>
                  <p className="text-xs text-on-surface-variant">
                    <strong>{deleteTarget.title}</strong> and{' '}
                    {(deleteTarget.attachments?.length || 0) > 0
                      ? `${deleteTarget.attachments.length} attached PDF file(s)`
                      : deleteTarget.file_url
                      ? 'its attached PDF file'
                      : 'all associated details'}{' '}
                    will be permanently deleted from the public directory and server storage.
                  </p>
                </div>
              </div>
              <div className="flex justify-end gap-3 pt-2">
                <button
                  type="button"
                  disabled={deleting}
                  onClick={() => setDeleteTarget(null)}
                  className="px-4 py-2 rounded-xl text-sm font-label font-semibold bg-surface-container-high text-on-surface hover:bg-surface-container-highest"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  disabled={deleting}
                  onClick={confirmDelete}
                  className="px-5 py-2 rounded-xl text-sm font-label font-bold bg-error text-on-error hover:opacity-90 flex items-center gap-2 disabled:opacity-50"
                >
                  {deleting && <Loader2 className="w-4 h-4 animate-spin" />}
                  Delete Permanently
                </button>
              </div>
            </div>
          )}
        </Modal>
      </div>
    </div>
  );
};

export default ProblemStatementsPage;
