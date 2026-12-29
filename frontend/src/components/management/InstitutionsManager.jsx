import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { hierarchyApi } from '../../api/hierarchyApi';
import { institutionApi } from '../../api/institutionApi';
import { bulkApi, saveBlob, apiErrorMessage } from '../../api/bulkApi';
import BatchImportMenu from './BatchImportMenu';
import ImportReport from './ImportReport';
import HierarchyFormModal from './HierarchyFormModal';
import EmptyState from '../common/EmptyState';
import Toast from '../common/Toast';
import Modal from '../common/Modal';

const PAGE_SIZE = 50;

const VERIFICATION_STYLES = {
  Verified: 'bg-emerald-500/12 text-emerald-700 border border-emerald-500/30',
  'Pending Verification': 'bg-amber-500/12 text-amber-700 border border-amber-500/30',
  Unverified: 'bg-slate-500/12 text-slate-700 border border-slate-400/30',
  Outdated: 'bg-rose-500/12 text-rose-700 border border-rose-500/30',
};

const VerificationBadge = ({ status }) => {
  const label = status || 'Pending Verification';
  const cls = VERIFICATION_STYLES[label] || VERIFICATION_STYLES['Pending Verification'];
  return (
    <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-label font-bold ${cls}`}>
      <span className="material-symbols-outlined text-[12px]">
        {label === 'Verified' ? 'verified' : label === 'Outdated' ? 'history' : 'pending'}
      </span>
      {label}
    </span>
  );
};

const fmtDateTime = (iso) => {
  if (!iso) return 'Unavailable';
  try {
    return new Date(iso).toLocaleString('en-IN', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return 'Unavailable';
  }
};

const fmtDate = (iso) => {
  if (!iso) return null;
  try {
    return new Date(iso).toLocaleDateString('en-IN', { year: 'numeric', month: 'short', day: 'numeric' });
  } catch {
    return null;
  }
};

const inputCls =
  'w-full bg-surface-container-low border border-outline-variant/40 rounded-xl px-3 py-2 text-xs font-label text-on-surface focus:outline-none focus:ring-2 focus:ring-primary';

const InstitutionsManager = ({ embedded = false }) => {
  const { user, isAdmin } = useAuth();

  // Data state
  const [items, setItems] = useState([]);
  const [totalItems, setTotalItems] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [selectedIds, setSelectedIds] = useState([]);

  // Dropdown metadata
  const [statesList, setStatesList] = useState([]);
  const [districtsList, setDistrictsList] = useState([]);
  const [typesList, setTypesList] = useState([]);

  // Complete filter suite
  const [searchQuery, setSearchQuery] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [filterState, setFilterState] = useState('');
  const [filterDistrict, setFilterDistrict] = useState('');
  const [filterCity, setFilterCity] = useState('');
  const [debouncedCity, setDebouncedCity] = useState('');
  const [filterType, setFilterType] = useState('');
  const [filterUniversity, setFilterUniversity] = useState('');
  const [debouncedUniversity, setDebouncedUniversity] = useState('');
  const [filterCourse, setFilterCourse] = useState('');
  const [debouncedCourse, setDebouncedCourse] = useState('');
  const [filterVerification, setFilterVerification] = useState('');
  const [sortBy, setSortBy] = useState('name_asc');

  // Notifications & Import Reports
  const [toast, setToast] = useState(null);
  const [importReport, setImportReport] = useState(null);
  const [reportTitle, setReportTitle] = useState('');
  const [exporting, setExporting] = useState(false);

  // Add/Edit Modal
  const [formOpen, setFormOpen] = useState(false);
  const [editingItem, setEditingItem] = useState(null);

  // Detailed View Modal
  const [detailOpen, setDetailOpen] = useState(false);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailData, setDetailData] = useState(null);
  const [detailLogs, setDetailLogs] = useState([]);

  // Global Audit Logs Modal
  const [auditOpen, setAuditOpen] = useState(false);
  const [auditLoading, setAuditLoading] = useState(false);
  const [auditLogs, setAuditLogs] = useState([]);

  // Duplicate Preview Modal
  const [dupModalOpen, setDupModalOpen] = useState(false);
  const [dupLoading, setDupLoading] = useState(false);
  const [dupPreview, setDupPreview] = useState(null);

  // Delete / Cascade Impact Modal
  const [confirmState, setConfirmState] = useState(null);
  const [depsLoading, setDepsLoading] = useState(false);
  const [deleteAllConfirmInput, setDeleteAllConfirmInput] = useState('');

  // Load states & types once
  useEffect(() => {
    hierarchyApi.getStates().then(setStatesList).catch(() => {});
    hierarchyApi.getInstitutionTypes().then(setTypesList).catch(() => {});
  }, []);

  // Load districts whenever state changes
  useEffect(() => {
    if (filterState) {
      hierarchyApi.getDistricts(filterState).then(setDistrictsList).catch(() => {});
    } else {
      setDistrictsList([]);
      setFilterDistrict('');
    }
  }, [filterState]);

  // Debounce text filters
  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(searchQuery.trim());
      setDebouncedCity(filterCity.trim());
      setDebouncedUniversity(filterUniversity.trim());
      setDebouncedCourse(filterCourse.trim());
      setPage(1);
    }, 300);
    return () => clearTimeout(t);
  }, [searchQuery, filterCity, filterUniversity, filterCourse]);

  const currentSearchPayload = useMemo(() => ({
    query: debouncedSearch || undefined,
    state_id: filterState ? parseInt(filterState, 10) : undefined,
    district_id: filterDistrict ? parseInt(filterDistrict, 10) : undefined,
    city: debouncedCity || undefined,
    type_id: filterType ? parseInt(filterType, 10) : undefined,
    affiliating_university: debouncedUniversity || undefined,
    course: debouncedCourse || undefined,
    verification_status: filterVerification || undefined,
    sort: sortBy,
  }), [
    debouncedSearch,
    filterState,
    filterDistrict,
    debouncedCity,
    filterType,
    debouncedUniversity,
    debouncedCourse,
    filterVerification,
    sortBy,
  ]);

  const hasActiveFilters = Boolean(
    searchQuery || filterState || filterDistrict || filterCity || filterType || filterUniversity || filterCourse || filterVerification || sortBy !== 'name_asc'
  );

  const fetchInstitutions = useCallback(async (targetPage = page) => {
    setLoading(true);
    setSelectedIds([]);
    try {
      const res = await institutionApi.searchInstitutionsPaged(
        currentSearchPayload,
        (targetPage - 1) * PAGE_SIZE,
        PAGE_SIZE
      );
      setItems(res.items || []);
      setTotalItems(res.total || 0);
    } catch (err) {
      setToast({ message: apiErrorMessage(err, 'Failed to load institutions'), type: 'error' });
      setItems([]);
      setTotalItems(0);
    } finally {
      setLoading(false);
    }
  }, [currentSearchPayload, page]);

  useEffect(() => {
    fetchInstitutions(page);
  }, [fetchInstitutions, page]);

  const clearAllFilters = () => {
    setSearchQuery('');
    setDebouncedSearch('');
    setFilterState('');
    setFilterDistrict('');
    setFilterCity('');
    setDebouncedCity('');
    setFilterType('');
    setFilterUniversity('');
    setDebouncedUniversity('');
    setFilterCourse('');
    setDebouncedCourse('');
    setFilterVerification('');
    setSortBy('name_asc');
    setPage(1);
  };

  const openDetailModal = async (inst) => {
    setDetailOpen(true);
    setDetailLoading(true);
    setDetailData(null);
    setDetailLogs([]);
    try {
      const [tree, audit] = await Promise.all([
        institutionApi.getInstitutionDetail(inst.id),
        isAdmin ? institutionApi.getAuditLogs({ institution_id: inst.id, limit: 20 }) : Promise.resolve({ items: [] }),
      ]);
      setDetailData(tree);
      setDetailLogs(audit?.items || []);
    } catch (err) {
      setToast({ message: apiErrorMessage(err, 'Failed to load institution details'), type: 'error' });
      setDetailOpen(false);
    } finally {
      setDetailLoading(false);
    }
  };

  const openGlobalAuditModal = async () => {
    setAuditOpen(true);
    setAuditLoading(true);
    try {
      const res = await institutionApi.getAuditLogs({ limit: 50 });
      setAuditLogs(res.items || []);
    } catch (err) {
      setToast({ message: apiErrorMessage(err, 'Could not load audit history'), type: 'error' });
      setAuditOpen(false);
    } finally {
      setAuditLoading(false);
    }
  };

  const handleExportFiltered = async () => {
    setExporting(true);
    try {
      const blob = await bulkApi.exportFilteredInstitutions(currentSearchPayload, 10000);
      saveBlob(new Blob([blob], { type: 'text/csv' }), 'odaihub_institutions_export.csv');
      setToast({ message: `Exported up to ${Math.min(totalItems, 10000).toLocaleString()} matching institution(s).`, type: 'success' });
    } catch (err) {
      setToast({ message: apiErrorMessage(err, 'Export failed'), type: 'error' });
    } finally {
      setExporting(false);
    }
  };

  const requestSingleDelete = async (inst) => {
    setDeleteAllConfirmInput('');
    setConfirmState({
      mode: 'single',
      id: inst.id,
      title: `Delete "${inst.name}"?`,
      warning: 'Checking linked courses, branches, programs, syllabi, and events...',
      deps: null,
    });
    setDepsLoading(true);
    try {
      const deps = await institutionApi.getInstitutionDependencies(inst.id);
      setConfirmState((prev) =>
        prev && prev.id === inst.id
          ? {
              ...prev,
              deps,
              warning:
                deps.total_linked > 0
                  ? `This institution currently has ${deps.total_linked} linked dependent record(s). Deleting it will permanently cascade-remove all associated data.`
                  : 'No linked courses, programs, syllabi, or events found. This institution record will be permanently deleted.',
            }
          : prev
      );
    } catch {
      // Fallback warning already shown
    } finally {
      setDepsLoading(false);
    }
  };

  const requestBatchDelete = () => {
    if (selectedIds.length === 0) return;
    setConfirmState({
      mode: 'batch',
      ids: [...selectedIds],
      title: `Delete ${selectedIds.length} Selected Institution(s)?`,
      warning: 'Deleting these institutions will permanently cascade-remove their Verified Programs, Courses, Branches, Academic Years, Syllabi, and Events.',
    });
  };

  const requestDeleteAll = () => {
    setDeleteAllConfirmInput('');
    const distLabel = filterDistrict ? ' in the selected district' : '';
    setConfirmState({
      mode: 'all',
      title: `Delete ALL Institutions${distLabel}?`,
      warning: `DANGER: This will erase ${filterDistrict ? 'all institutions in the selected district' : `all ${totalItems.toLocaleString()} institutions`} along with all linked courses, programs, branches, years, syllabi, and events.`,
    });
  };

  const executeConfirmedDelete = async () => {
    if (!confirmState) return;
    try {
      if (confirmState.mode === 'single') {
        await institutionApi.deleteInstitution(confirmState.id);
        setToast({ message: 'Institution deleted and logged cleanly.', type: 'success' });
      } else if (confirmState.mode === 'batch') {
        const res = await bulkApi.deleteBatch('institutions', confirmState.ids, false);
        setToast({ message: `Deleted ${res.deleted} selected institution(s).`, type: 'success' });
      } else if (confirmState.mode === 'all') {
        const distId = filterDistrict ? parseInt(filterDistrict, 10) : null;
        const res = await bulkApi.deleteBatch('institutions', null, true, distId);
        setToast({ message: `Deleted ${res.deleted} institution(s).`, type: 'success' });
      }
      setConfirmState(null);
      setDeleteAllConfirmInput('');
      fetchInstitutions(page);
    } catch (err) {
      setToast({ message: apiErrorMessage(err, 'Delete operation failed'), type: 'error' });
    }
  };

  const openDuplicateReview = async () => {
    setDupModalOpen(true);
    setDupLoading(true);
    try {
      setDupPreview(await bulkApi.previewDuplicates());
    } catch (err) {
      setToast({ message: apiErrorMessage(err, 'Failed to scan duplicates'), type: 'error' });
      setDupModalOpen(false);
    } finally {
      setDupLoading(false);
    }
  };

  const confirmDeduplicate = async () => {
    setDupLoading(true);
    try {
      const res = await bulkApi.deduplicate();
      setToast({ message: res.message, type: 'success' });
      setDupModalOpen(false);
      setDupPreview(null);
      fetchInstitutions(page);
    } catch (err) {
      setToast({ message: apiErrorMessage(err, 'Deduplication failed'), type: 'error' });
    } finally {
      setDupLoading(false);
    }
  };

  const totalPages = Math.max(1, Math.ceil(totalItems / PAGE_SIZE));
  const toggleAllVisible = items.length > 0 && selectedIds.length === items.length;

  const { indianStates, unionTerritories } = useMemo(() => {
    const st = [];
    const uts = [];
    statesList.forEach((s) => (s.is_union_territory ? uts.push(s) : st.push(s)));
    return { indianStates: st, unionTerritories: uts };
  }, [statesList]);

  if (!isAdmin) {
    return (
      <div className="max-w-lg mx-auto my-12 p-8 bg-surface-container-lowest border border-outline-variant/30 rounded-2xl text-center shadow-sm">
        <span className="material-symbols-outlined text-4xl text-amber-500 mb-2">admin_panel_settings</span>
        <h2 className="font-headline text-2xl font-bold text-on-surface mb-2">Administrator Access Only</h2>
        <p className="text-sm text-on-surface-variant mb-6">
          Only administrators can add, edit, import, export, or delete institutions. Regular users can browse the public directory instead.
        </p>
        <Link to="/search" className="px-5 py-2.5 rounded-xl bg-primary text-on-primary text-sm font-semibold">
          Browse Public Institutions Directory
        </Link>
      </div>
    );
  }

  return (
    <div className={embedded ? '' : 'max-w-screen-xl mx-auto px-6 py-8'}>
      {toast && <Toast message={toast.message} type={toast.type} onClose={() => setToast(null)} />}

      {/* Standalone Page Header (when opened at /admin/institutions) */}
      {!embedded && (
        <div className="flex flex-col lg:flex-row justify-between items-start lg:items-center gap-4 mb-6">
          <div>
            <div className="flex flex-wrap items-center gap-2 mb-1.5">
              <span className="bg-primary-container/15 text-primary text-xs font-label font-bold px-2.5 py-0.5 rounded-full uppercase">
                {user?.role?.toUpperCase()} MASTER REGISTRY
              </span>
              <span className="text-xs font-label text-on-surface-variant">
                OD AI HUB • Reference Academic Year <strong>2026–27</strong>
              </span>
            </div>
            <h1 className="font-headline text-3xl font-bold text-on-surface">
              Institutions Management System
            </h1>
            <p className="text-sm text-on-surface-variant mt-1">
              Central administrator workspace for all Indian institutions — synchronized live with Course Matrix, Analytics Hub, and Public Directory.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link
              to="/management?tab=institutions"
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-surface-container-high hover:bg-surface-container-highest text-on-surface-variant text-xs font-label font-bold"
            >
              <span className="material-symbols-outlined text-base">tune</span>
              Full Management Console
            </Link>
            <Link
              to="/search"
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-surface-container-high hover:bg-surface-container-highest text-on-surface-variant text-xs font-label font-bold"
            >
              <span className="material-symbols-outlined text-base">public</span>
              Public Institutions View
            </Link>
          </div>
        </div>
      )}

      {/* Action Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => {
              setEditingItem(null);
              setFormOpen(true);
            }}
            className="bg-primary hover:bg-primary/90 text-on-primary font-label text-sm font-bold px-5 py-2.5 rounded-xl shadow-md transition-all flex items-center gap-2"
          >
            <span className="material-symbols-outlined text-lg">add_business</span>
            Add Institution
          </button>

          <button
            type="button"
            disabled={exporting || totalItems === 0}
            onClick={handleExportFiltered}
            className="bg-surface-container-high hover:bg-surface-container-highest text-on-surface font-label text-sm font-semibold px-4 py-2.5 rounded-xl transition-colors flex items-center gap-2 disabled:opacity-50"
            title="Export currently filtered institutions to CSV"
          >
            <span className={`material-symbols-outlined text-lg ${exporting ? 'animate-spin' : ''}`}>
              {exporting ? 'progress_activity' : 'download'}
            </span>
            Export Filtered CSV
          </button>

          <BatchImportMenu
            onReport={(report, title) => {
              setImportReport(report);
              setReportTitle(title);
            }}
            onDone={() => fetchInstitutions(page)}
            setToast={setToast}
            defaultCategory="institutions"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={openDuplicateReview}
            className="bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-700 font-label text-xs font-bold px-3.5 py-2 rounded-xl transition-colors flex items-center gap-1.5 border border-emerald-500/25"
          >
            <span className="material-symbols-outlined text-base">auto_fix_high</span>
            Clean Duplicates
          </button>
          <button
            type="button"
            onClick={openGlobalAuditModal}
            className="bg-surface-container-high hover:bg-surface-container-highest text-on-surface-variant font-label text-xs font-bold px-3.5 py-2 rounded-xl transition-colors flex items-center gap-1.5"
          >
            <span className="material-symbols-outlined text-base">history</span>
            Audit History
          </button>
        </div>
      </div>

      <ImportReport report={importReport} title={reportTitle} onClose={() => setImportReport(null)} />

      {/* Search & Multi-Filter Grid */}
      <div className="mb-5 bg-surface-container-lowest border border-outline-variant/30 rounded-2xl p-4 shadow-sm space-y-3">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
          {/* Primary Search */}
          <div className="lg:col-span-2 relative">
            <span className="material-symbols-outlined absolute left-3 top-1/2 -translate-y-1/2 text-on-surface-variant text-base">
              search
            </span>
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search institution name, AISHE/AICTE ID, address, course, or university..."
              className="w-full bg-surface-container-low border border-outline-variant/40 rounded-xl pl-9 pr-8 py-2 text-xs font-label text-on-surface focus:outline-none focus:ring-2 focus:ring-primary"
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => setSearchQuery('')}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-on-surface-variant hover:text-on-surface"
              >
                <span className="material-symbols-outlined text-sm">close</span>
              </button>
            )}
          </div>

          {/* State / UT */}
          <select
            value={filterState}
            onChange={(e) => {
              setFilterState(e.target.value);
              setFilterDistrict('');
              setPage(1);
            }}
            className={inputCls}
            aria-label="Filter by State or UT"
          >
            <option value="">All States & UTs ({statesList.length})</option>
            {indianStates.length > 0 && (
              <optgroup label="States (28)">
                {indianStates.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </optgroup>
            )}
            {unionTerritories.length > 0 && (
              <optgroup label="Union Territories (8)">
                {unionTerritories.map((u) => (
                  <option key={u.id} value={u.id}>{u.name} (UT)</option>
                ))}
              </optgroup>
            )}
          </select>

          {/* District */}
          <select
            disabled={!filterState}
            value={filterDistrict}
            onChange={(e) => {
              setFilterDistrict(e.target.value);
              setPage(1);
            }}
            className={`${inputCls} disabled:opacity-55`}
            aria-label="Filter by District"
          >
            <option value="">{filterState ? `All Districts (${districtsList.length})` : 'Select State first'}</option>
            {districtsList.map((d) => (
              <option key={d.id} value={d.id}>{d.name}</option>
            ))}
          </select>

          {/* City / Town */}
          <input
            type="text"
            value={filterCity}
            onChange={(e) => setFilterCity(e.target.value)}
            placeholder="Filter by City / Town (e.g. Berhampur)"
            className={inputCls}
          />

          {/* Institution Type */}
          <select
            value={filterType}
            onChange={(e) => {
              setFilterType(e.target.value);
              setPage(1);
            }}
            className={inputCls}
            aria-label="Filter by Institution Type"
          >
            <option value="">All Institution Types ({typesList.length})</option>
            {typesList.map((t) => (
              <option key={t.id} value={t.id}>{t.name}</option>
            ))}
          </select>

          {/* Affiliated University */}
          <input
            type="text"
            value={filterUniversity}
            onChange={(e) => setFilterUniversity(e.target.value)}
            placeholder="Filter by Affiliated University..."
            className={inputCls}
          />

          {/* Course or Department */}
          <input
            type="text"
            value={filterCourse}
            onChange={(e) => setFilterCourse(e.target.value)}
            placeholder="Filter by Course or Department..."
            className={inputCls}
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-outline-variant/20">
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={filterVerification}
              onChange={(e) => {
                setFilterVerification(e.target.value);
                setPage(1);
              }}
              className="bg-surface-container-low border border-outline-variant/40 rounded-xl px-3 py-1.5 text-xs font-label font-semibold text-on-surface"
            >
              <option value="">All Verification Status</option>
              <option value="Verified">Verified</option>
              <option value="Pending Verification">Pending Verification</option>
              <option value="Unverified">Unverified</option>
              <option value="Outdated">Outdated</option>
            </select>

            <select
              value={sortBy}
              onChange={(e) => {
                setSortBy(e.target.value);
                setPage(1);
              }}
              className="bg-surface-container-low border border-outline-variant/40 rounded-xl px-3 py-1.5 text-xs font-label font-semibold text-on-surface"
            >
              <option value="name_asc">Sort: Name A–Z</option>
              <option value="name_desc">Sort: Name Z–A</option>
              <option value="newest">Sort: Newest Added</option>
              <option value="oldest">Sort: Oldest Added</option>
            </select>

            {hasActiveFilters && (
              <button
                type="button"
                onClick={clearAllFilters}
                className="text-xs font-label font-bold text-primary hover:underline px-2 py-1"
              >
                Clear All Filters
              </button>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="font-label text-on-surface-variant font-medium">
              {totalItems === 0
                ? '0 institutions matching filters'
                : `Showing ${(page - 1) * PAGE_SIZE + 1}–${Math.min(page * PAGE_SIZE, totalItems)} of ${totalItems.toLocaleString()} institutions`}
            </span>

            {selectedIds.length > 0 && (
              <button
                type="button"
                onClick={requestBatchDelete}
                className="bg-error text-on-error font-label text-xs font-bold px-3 py-1.5 rounded-lg flex items-center gap-1 shadow-sm hover:opacity-90"
              >
                <span className="material-symbols-outlined text-sm">delete_sweep</span>
                Delete Selected ({selectedIds.length})
              </button>
            )}

            {totalItems > 0 && (
              <button
                type="button"
                onClick={requestDeleteAll}
                className="bg-error/10 hover:bg-error/20 text-error font-label text-xs font-bold px-3 py-1.5 rounded-lg flex items-center gap-1 border border-error/25"
              >
                <span className="material-symbols-outlined text-sm">delete_forever</span>
                {filterDistrict ? 'Delete All in District' : `Delete All (${totalItems.toLocaleString()})`}
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Results Table */}
      {loading ? (
        <div className="flex justify-center py-20">
          <span className="material-symbols-outlined animate-spin text-primary text-4xl">progress_activity</span>
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          title="No Matching Institutions Found"
          description="Try adjusting or clearing your filters, or click Add Institution to create a new verified record."
          icon="domain_disabled"
        />
      ) : (
        <div className="bg-surface-container-lowest border border-outline-variant/30 rounded-2xl shadow-sm overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left font-body text-sm">
              <thead className="bg-surface-container-low/80 border-b border-outline-variant/30 font-label text-xs uppercase text-on-surface-variant">
                <tr>
                  <th className="p-4 w-10">
                    <input
                      type="checkbox"
                      checked={toggleAllVisible}
                      onChange={() =>
                        setSelectedIds(toggleAllVisible ? [] : items.map((i) => i.id))
                      }
                      className="w-4 h-4 rounded text-primary cursor-pointer"
                      aria-label="Select all rows on page"
                    />
                  </th>
                  <th className="p-4 w-12">#</th>
                  <th className="p-4">Institution & Contacts</th>
                  <th className="p-4">Location & Type</th>
                  <th className="p-4">IDs & Affiliated University</th>
                  <th className="p-4">Verification & Year</th>
                  <th className="p-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant/15">
                {items.map((item, idx) => (
                  <tr key={item.id} className="hover:bg-surface-container-low/40 transition-colors">
                    <td className="p-4">
                      <input
                        type="checkbox"
                        checked={selectedIds.includes(item.id)}
                        onChange={() =>
                          setSelectedIds((prev) =>
                            prev.includes(item.id) ? prev.filter((x) => x !== item.id) : [...prev, item.id]
                          )
                        }
                        className="w-4 h-4 rounded text-primary cursor-pointer"
                        aria-label={`Select institution ${item.id}`}
                      />
                    </td>
                    <td className="p-4 font-mono text-xs text-on-surface-variant">
                      {(page - 1) * PAGE_SIZE + idx + 1}
                    </td>
                    <td className="p-4 max-w-xs">
                      <button
                        type="button"
                        onClick={() => openDetailModal(item)}
                        className="font-bold text-left text-on-surface hover:text-primary transition-colors block"
                      >
                        {item.name}
                      </button>
                      <div className="text-xs text-on-surface-variant mt-0.5 space-y-0.5">
                        {(item.city || item.pin_code) && (
                          <div>{[item.city, item.pin_code ? `PIN ${item.pin_code}` : null].filter(Boolean).join(' • ')}</div>
                        )}
                        {(item.phone || item.email) && (
                          <div className="truncate">{[item.phone, item.email].filter(Boolean).join(' | ')}</div>
                        )}
                        {item.website && (
                          <a
                            href={item.website}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-0.5 text-primary hover:underline font-medium"
                          >
                            Website
                            <span className="material-symbols-outlined text-[12px]">open_in_new</span>
                          </a>
                        )}
                      </div>
                    </td>
                    <td className="p-4 text-xs">
                      <div className="font-semibold text-on-surface">
                        {item.district?.name || 'Unavailable'}{item.district?.state?.name ? `, ${item.district.state.name}` : ''}
                      </div>
                      <div className="text-primary font-semibold mt-0.5">
                        {item.institution_type?.name || 'Unavailable'}
                      </div>
                      {item.management_type && (
                        <div className="text-[11px] text-on-surface-variant">{item.management_type}</div>
                      )}
                    </td>
                    <td className="p-4 text-xs">
                      <div className="flex flex-wrap gap-1">
                        {item.aishe_code && (
                          <span className="bg-emerald-500/10 text-emerald-700 px-1.5 py-0.5 rounded font-mono">
                            AISHE: {item.aishe_code}
                          </span>
                        )}
                        {item.aicte_id && (
                          <span className="bg-sky-500/10 text-sky-700 px-1.5 py-0.5 rounded font-mono">
                            AICTE: {item.aicte_id}
                          </span>
                        )}
                      </div>
                      <div className="text-on-surface-variant mt-1 truncate max-w-[210px]" title={item.affiliating_university || 'Unavailable'}>
                        {item.affiliating_university || <span className="italic opacity-70">University unavailable</span>}
                      </div>
                    </td>
                    <td className="p-4 text-xs">
                      <div className="flex items-center gap-1.5 mb-1">
                        <VerificationBadge status={item.verification_status} />
                        {item.academic_year && (
                          <span className="font-mono font-semibold text-on-surface bg-surface-container-high px-1.5 py-0.5 rounded">
                            {item.academic_year}
                          </span>
                        )}
                      </div>
                      <div className="text-on-surface-variant">
                        {item.data_source || 'No source'}{fmtDate(item.last_verified_at) ? ` • ${fmtDate(item.last_verified_at)}` : ''}
                      </div>
                    </td>
                    <td className="p-4 text-right whitespace-nowrap space-x-1">
                      <button
                        type="button"
                        onClick={() => openDetailModal(item)}
                        className="text-on-surface-variant hover:text-primary p-1.5 rounded-lg hover:bg-primary/10 transition-colors"
                        title="View Full Institution Details"
                      >
                        <span className="material-symbols-outlined text-lg">visibility</span>
                      </button>
                      <Link
                        to={`/institution/${item.id}`}
                        className="text-on-surface-variant hover:text-primary p-1.5 inline-flex items-center justify-center rounded-lg hover:bg-primary/10 transition-colors"
                        title="Open Public Institution Profile"
                      >
                        <span className="material-symbols-outlined text-lg">open_in_new</span>
                      </Link>
                      <Link
                        to={`/management?tab=courses&institution=${item.id}`}
                        className="text-on-surface-variant hover:text-primary p-1.5 inline-flex rounded-lg hover:bg-primary/10"
                        title="Manage this institution's courses"
                      >
                        <span className="material-symbols-outlined text-lg">auto_stories</span>
                      </Link>
                      <button
                        type="button"
                        onClick={() => {
                          setEditingItem(item);
                          setFormOpen(true);
                        }}
                        className="text-primary hover:bg-primary/10 p-1.5 rounded-lg transition-colors"
                        title="Edit Institution"
                      >
                        <span className="material-symbols-outlined text-lg">edit</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => requestSingleDelete(item)}
                        className="text-error hover:bg-error/10 p-1.5 rounded-lg transition-colors"
                        title="Delete Institution"
                      >
                        <span className="material-symbols-outlined text-lg">delete</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {totalPages > 1 && (
            <div className="flex flex-col sm:flex-row justify-between items-center gap-3 px-6 py-4 bg-surface-container-low/40 border-t border-outline-variant/20">
              <span className="text-xs font-label text-on-surface-variant">
                Page <strong>{page}</strong> of <strong>{totalPages.toLocaleString()}</strong> ({totalItems.toLocaleString()} total)
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage(1)}
                  className="px-3 py-1.5 rounded-lg text-xs font-label font-semibold bg-surface-container-high hover:bg-surface-container-highest disabled:opacity-40"
                >
                  First
                </button>
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="px-3.5 py-1.5 rounded-lg text-xs font-label font-semibold bg-surface-container-high hover:bg-surface-container-highest disabled:opacity-40"
                >
                  Previous
                </button>
                <button
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  className="px-3.5 py-1.5 rounded-lg text-xs font-label font-semibold bg-surface-container-high hover:bg-surface-container-highest disabled:opacity-40"
                >
                  Next
                </button>
                <button
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() => setPage(totalPages)}
                  className="px-3 py-1.5 rounded-lg text-xs font-label font-semibold bg-surface-container-high hover:bg-surface-container-highest disabled:opacity-40"
                >
                  Last
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Add / Edit Institution Modal */}
      <HierarchyFormModal
        isOpen={formOpen}
        onClose={() => {
          setFormOpen(false);
          setEditingItem(null);
        }}
        entityType="institution"
        initialData={editingItem}
        onSuccess={() => {
          setToast({
            message: `Institution ${editingItem ? 'updated' : 'created'} and synchronized across connected modules.`,
            type: 'success',
          });
          fetchInstitutions(page);
        }}
      />

      {/* Detailed View Institution Modal */}
      <Modal
        isOpen={detailOpen}
        onClose={() => setDetailOpen(false)}
        title={detailData ? detailData.name : 'Institution Details'}
        maxWidth="max-w-4xl"
      >
        {detailLoading ? (
          <div className="flex justify-center py-12">
            <span className="material-symbols-outlined animate-spin text-primary text-3xl">progress_activity</span>
          </div>
        ) : detailData ? (
          <div className="space-y-5 text-sm">
            {/* Summary Badges & Actions */}
            <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-outline-variant/25">
              <div className="flex flex-wrap items-center gap-2">
                <VerificationBadge status={detailData.verification_status} />
                <span className="px-2.5 py-0.5 rounded-full text-xs font-label font-bold bg-primary/10 text-primary">
                  {detailData.institution_type_name || 'Institution'}
                </span>
                {detailData.academic_year && (
                  <span className="px-2.5 py-0.5 rounded-full text-xs font-mono font-bold bg-surface-container-high text-on-surface">
                    AY {detailData.academic_year}
                  </span>
                )}
              </div>
              <div className="flex items-center gap-2">
                <Link
                  to={`/institution/${detailData.id}`}
                  className="px-3 py-1.5 rounded-lg bg-surface-container-high hover:bg-surface-container-highest text-xs font-label font-semibold text-on-surface inline-flex items-center gap-1"
                >
                  <span className="material-symbols-outlined text-sm">open_in_new</span>
                  Public Profile
                </Link>
                <button
                  type="button"
                  onClick={() => {
                    const current = detailData;
                    setDetailOpen(false);
                    setEditingItem({
                      ...current,
                      district: { id: current.district_id, name: current.district_name, state_id: current.state_id },
                    });
                    setFormOpen(true);
                  }}
                  className="px-3 py-1.5 rounded-lg bg-primary text-on-primary text-xs font-label font-bold inline-flex items-center gap-1"
                >
                  <span className="material-symbols-outlined text-sm">edit</span>
                  Edit Institution
                </button>
              </div>
            </div>

            {/* Complete Metadata Grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs bg-surface-container-low/50 rounded-2xl p-4 border border-outline-variant/25">
              <div><strong className="text-on-surface-variant">State / UT:</strong> <span className="text-on-surface">{detailData.state_name || 'Unavailable'}</span></div>
              <div><strong className="text-on-surface-variant">District:</strong> <span className="text-on-surface">{detailData.district_name || 'Unavailable'}</span></div>
              <div><strong className="text-on-surface-variant">City / Town:</strong> <span className="text-on-surface">{detailData.city || 'Unavailable'}</span></div>
              <div><strong className="text-on-surface-variant">PIN Code:</strong> <span className="text-on-surface font-mono">{detailData.pin_code || 'Unavailable'}</span></div>
              <div className="md:col-span-2"><strong className="text-on-surface-variant">Address:</strong> <span className="text-on-surface">{detailData.address || 'Unavailable'}</span></div>
              <div><strong className="text-on-surface-variant">Affiliating University:</strong> <span className="text-on-surface">{detailData.affiliating_university || 'Unavailable'}</span></div>
              <div><strong className="text-on-surface-variant">Management Type:</strong> <span className="text-on-surface">{detailData.management_type || 'Unavailable'}</span></div>
              <div><strong className="text-on-surface-variant">AISHE Code:</strong> <span className="text-on-surface font-mono">{detailData.aishe_code || 'Unavailable'}</span></div>
              <div><strong className="text-on-surface-variant">AICTE ID:</strong> <span className="text-on-surface font-mono">{detailData.aicte_id || 'Unavailable'}</span></div>
              <div><strong className="text-on-surface-variant">Phone:</strong> <span className="text-on-surface">{detailData.phone || 'Unavailable'}</span></div>
              <div><strong className="text-on-surface-variant">Email:</strong> <span className="text-on-surface">{detailData.email || 'Unavailable'}</span></div>
              <div>
                <strong className="text-on-surface-variant">Official Website:</strong>{' '}
                {detailData.website ? (
                  <a href={detailData.website} target="_blank" rel="noopener noreferrer" className="text-primary hover:underline">
                    {detailData.website}
                  </a>
                ) : (
                  <span className="text-on-surface">Unavailable</span>
                )}
              </div>
              <div><strong className="text-on-surface-variant">Data Source:</strong> <span className="text-on-surface">{detailData.data_source || 'Unavailable'}</span></div>
              <div><strong className="text-on-surface-variant">Last Verified:</strong> <span className="text-on-surface">{fmtDateTime(detailData.last_verified_at)}</span></div>
              <div><strong className="text-on-surface-variant">Updated At:</strong> <span className="text-on-surface">{fmtDateTime(detailData.updated_at)}</span></div>
            </div>

            {/* Associated Verified Programs */}
            <div>
              <h4 className="font-headline text-base font-bold text-on-surface mb-2">
                Associated Verified Programs ({detailData.programs?.length || 0})
              </h4>
              {!detailData.programs || detailData.programs.length === 0 ? (
                <p className="text-xs text-on-surface-variant italic">No verified programs recorded yet. Click Edit Institution to add courses & branches.</p>
              ) : (
                <div className="overflow-x-auto max-h-60 border border-outline-variant/25 rounded-xl">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-surface-container-low font-label uppercase text-on-surface-variant sticky top-0">
                      <tr>
                        <th className="p-2.5">Course</th>
                        <th className="p-2.5">Level</th>
                        <th className="p-2.5">Branch / Stream</th>
                        <th className="p-2.5">Intake / Enrolled</th>
                        <th className="p-2.5">Year</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-outline-variant/15">
                      {detailData.programs.map((p) => (
                        <tr key={p.id}>
                          <td className="p-2.5 font-semibold text-on-surface">{p.course_name}</td>
                          <td className="p-2.5">{p.program_level}</td>
                          <td className="p-2.5 text-on-surface-variant">{[p.branch_specialization, p.stream].filter(Boolean).join(' • ') || '—'}</td>
                          <td className="p-2.5">{p.approved_intake ?? 'N/A'} / {p.enrolled_students ?? 'N/A'}</td>
                          <td className="p-2.5 font-mono">{p.academic_year}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            {/* Associated Course Hierarchy (Branches / Academic Years / Syllabi) */}
            {detailData.courses && detailData.courses.length > 0 && (
              <div>
                <h4 className="font-headline text-base font-bold text-on-surface mb-2">
                  Manual Course Hierarchy & Syllabi ({detailData.courses.length})
                </h4>
                <div className="space-y-2">
                  {detailData.courses.map((c) => (
                    <div key={c.id} className="p-3 rounded-xl bg-surface-container-low/40 border border-outline-variant/25 text-xs">
                      <span className="font-bold text-on-surface">{c.name}</span>
                      <span className="text-on-surface-variant ml-2">
                        ({(c.branches || []).length} branch(es))
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Institution Audit History */}
            <div>
              <h4 className="font-headline text-base font-bold text-on-surface mb-2">
                Audit History ({detailLogs.length})
              </h4>
              {detailLogs.length === 0 ? (
                <p className="text-xs text-on-surface-variant italic">No administrative changes recorded for this institution yet.</p>
              ) : (
                <div className="space-y-1.5 max-h-40 overflow-y-auto">
                  {detailLogs.map((log) => (
                    <div key={log.id} className="flex items-center justify-between gap-2 p-2.5 rounded-xl bg-surface-container-low/50 text-xs">
                      <div>
                        <span className="font-bold text-primary mr-2">{log.action}</span>
                        <span className="text-on-surface">by <strong>{log.performed_by_username}</strong></span>
                      </div>
                      <span className="text-on-surface-variant font-mono text-[11px]">{fmtDateTime(log.created_at)}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        ) : null}
      </Modal>

      {/* Global Audit Log Modal */}
      <Modal
        isOpen={auditOpen}
        onClose={() => setAuditOpen(false)}
        title="Institution Management Audit History"
        maxWidth="max-w-3xl"
      >
        {auditLoading ? (
          <div className="flex justify-center py-10">
            <span className="material-symbols-outlined animate-spin text-primary text-3xl">progress_activity</span>
          </div>
        ) : auditLogs.length === 0 ? (
          <p className="text-sm text-on-surface-variant py-6 text-center">No administrative actions recorded yet.</p>
        ) : (
          <div className="overflow-x-auto max-h-[65vh]">
            <table className="w-full text-left text-xs">
              <thead className="bg-surface-container-low font-label uppercase text-on-surface-variant sticky top-0">
                <tr>
                  <th className="p-3">Timestamp</th>
                  <th className="p-3">Action</th>
                  <th className="p-3">Institution / Target</th>
                  <th className="p-3">Performed By</th>
                  <th className="p-3">Summary</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant/15">
                {auditLogs.map((log) => (
                  <tr key={log.id}>
                    <td className="p-3 font-mono whitespace-nowrap text-on-surface-variant">{fmtDateTime(log.created_at)}</td>
                    <td className="p-3">
                      <span className="px-2 py-0.5 rounded-full bg-primary/10 text-primary font-bold">{log.action}</span>
                    </td>
                    <td className="p-3 font-semibold text-on-surface">{log.entity_name || (log.entity_id ? `#${log.entity_id}` : 'Multiple / Filtered')}</td>
                    <td className="p-3 font-semibold">{log.performed_by_username}</td>
                    <td className="p-3 text-on-surface-variant max-w-xs truncate" title={log.details ? JSON.stringify(log.details) : ''}>
                      {log.details ? JSON.stringify(log.details) : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Modal>

      {/* Dependency-Aware Delete Confirmation Modal */}
      <Modal
        isOpen={Boolean(confirmState)}
        onClose={() => {
          setConfirmState(null);
          setDeleteAllConfirmInput('');
        }}
        title={confirmState?.title || 'Confirm Deletion'}
        maxWidth="max-w-lg"
      >
        {confirmState && (
          <div className="space-y-4">
            <div className="p-4 rounded-xl bg-error/10 border border-error/25 text-sm text-on-surface flex items-start gap-3">
              <span className="material-symbols-outlined text-error text-xl mt-0.5">warning</span>
              <div>
                <p className="font-semibold text-error mb-1">Dependency & Cascade Impact</p>
                <p className="text-xs text-on-surface-variant leading-relaxed">{confirmState.warning}</p>
              </div>
            </div>

            {depsLoading && (
              <div className="text-xs text-on-surface-variant flex items-center gap-2">
                <span className="material-symbols-outlined animate-spin text-sm">progress_activity</span>
                Checking linked courses, branches, and syllabus records...
              </div>
            )}

            {confirmState.deps && (
              <div className="grid grid-cols-3 gap-2 text-xs">
                <div className="p-2.5 rounded-lg bg-surface-container-low border border-outline-variant/25">
                  <span className="text-on-surface-variant block">Programs</span>
                  <strong className="text-sm text-on-surface">{confirmState.deps.programs}</strong>
                </div>
                <div className="p-2.5 rounded-lg bg-surface-container-low border border-outline-variant/25">
                  <span className="text-on-surface-variant block">Courses</span>
                  <strong className="text-sm text-on-surface">{confirmState.deps.courses}</strong>
                </div>
                <div className="p-2.5 rounded-lg bg-surface-container-low border border-outline-variant/25">
                  <span className="text-on-surface-variant block">Branches / Years</span>
                  <strong className="text-sm text-on-surface">{confirmState.deps.branches} / {confirmState.deps.academic_years}</strong>
                </div>
                <div className="p-2.5 rounded-lg bg-surface-container-low border border-outline-variant/25">
                  <span className="text-on-surface-variant block">Syllabi PDFs</span>
                  <strong className="text-sm text-on-surface">{confirmState.deps.syllabi}</strong>
                </div>
                <div className="p-2.5 rounded-lg bg-surface-container-low border border-outline-variant/25">
                  <span className="text-on-surface-variant block">Events</span>
                  <strong className="text-sm text-on-surface">{confirmState.deps.events}</strong>
                </div>
              </div>
            )}

            {confirmState.mode === 'all' && (
              <div>
                <label className="block text-xs font-label font-semibold text-on-surface mb-1">
                  Type <code className="px-1.5 py-0.5 rounded bg-error/10 text-error font-bold">DELETE ALL</code> to confirm permanent removal:
                </label>
                <input
                  type="text"
                  value={deleteAllConfirmInput}
                  onChange={(e) => setDeleteAllConfirmInput(e.target.value)}
                  placeholder="DELETE ALL"
                  className="w-full bg-surface-container-lowest border border-outline-variant/50 rounded-xl px-3.5 py-2 text-sm text-on-surface focus:outline-none focus:ring-2 focus:ring-error"
                />
              </div>
            )}

            <div className="flex justify-end gap-3 pt-2">
              <button
                type="button"
                onClick={() => {
                  setConfirmState(null);
                  setDeleteAllConfirmInput('');
                }}
                className="px-4 py-2 rounded-xl bg-surface-container-high hover:bg-surface-container-highest text-on-surface font-label text-sm font-semibold"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={confirmState.mode === 'all' && deleteAllConfirmInput.trim() !== 'DELETE ALL'}
                onClick={executeConfirmedDelete}
                className="px-5 py-2 rounded-xl bg-error hover:bg-error/90 text-on-error font-label text-sm font-bold disabled:opacity-40 transition-all"
              >
                Confirm Delete
              </button>
            </div>
          </div>
        )}
      </Modal>

      {/* Duplicate Review & Cleanup Modal */}
      <Modal
        isOpen={dupModalOpen}
        onClose={() => {
          if (!dupLoading) {
            setDupModalOpen(false);
            setDupPreview(null);
          }
        }}
        title="Duplicate Scan & Cleanup Review"
        maxWidth="max-w-lg"
      >
        {dupLoading && !dupPreview ? (
          <div className="flex flex-col items-center justify-center py-8 gap-3">
            <span className="material-symbols-outlined animate-spin text-primary text-3xl">progress_activity</span>
            <p className="text-sm text-on-surface-variant">Scanning hierarchy tables for duplicate records...</p>
          </div>
        ) : dupPreview ? (
          <div className="space-y-4">
            <p className="text-sm text-on-surface-variant">
              Found <strong className="text-on-surface">{dupPreview.total_duplicates}</strong> duplicate record(s). Merging preserves child courses, branches, and programs before removing redundant entries.
            </p>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="p-3 rounded-xl bg-surface-container-low border border-outline-variant/25">
                <span className="text-on-surface-variant block">Duplicate States/UTs</span>
                <span className="text-lg font-bold text-on-surface">{dupPreview.details?.states ?? 0}</span>
              </div>
              <div className="p-3 rounded-xl bg-surface-container-low border border-outline-variant/25">
                <span className="text-on-surface-variant block">Duplicate Districts/Cities</span>
                <span className="text-lg font-bold text-on-surface">{dupPreview.details?.districts ?? 0}</span>
              </div>
              <div className="p-3 rounded-xl bg-surface-container-low border border-outline-variant/25">
                <span className="text-on-surface-variant block">Duplicate Institution Types</span>
                <span className="text-lg font-bold text-on-surface">{dupPreview.details?.types ?? 0}</span>
              </div>
              <div className="p-3 rounded-xl bg-surface-container-low border border-outline-variant/25">
                <span className="text-on-surface-variant block">Duplicate Institutions</span>
                <span className="text-lg font-bold text-on-surface">{dupPreview.details?.institutions ?? 0}</span>
              </div>
            </div>
            <div className="flex justify-end gap-3 pt-2">
              <button
                type="button"
                disabled={dupLoading}
                onClick={() => {
                  setDupModalOpen(false);
                  setDupPreview(null);
                }}
                className="px-4 py-2 rounded-xl bg-surface-container-high text-on-surface font-label text-sm font-semibold"
              >
                Close
              </button>
              <button
                type="button"
                disabled={dupLoading}
                onClick={confirmDeduplicate}
                className="px-5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-label text-sm font-bold disabled:opacity-50"
              >
                {dupLoading ? 'Cleaning...' : dupPreview.total_duplicates > 0 ? 'Merge & Clean Duplicates' : 'Run Trim Check Anyway'}
              </button>
            </div>
          </div>
        ) : null}
      </Modal>
    </div>
  );
};

export default InstitutionsManager;
