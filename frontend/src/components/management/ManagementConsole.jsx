import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { hierarchyApi } from '../../api/hierarchyApi';
import { institutionApi } from '../../api/institutionApi';
import { programApi } from '../../api/programApi';
import { syllabusApi } from '../../api/syllabusApi';
import { bulkApi, apiErrorMessage } from '../../api/bulkApi';
import BatchImportMenu from './BatchImportMenu';
import ImportReport from './ImportReport';
import HierarchyFormModal from './HierarchyFormModal';
import ProgramFormModal from './ProgramFormModal';
import SyllabusUploadModal from './SyllabusUploadModal';
import InstitutionsManager from './InstitutionsManager';
import InstitutionSelector from '../common/InstitutionSelector';
import CoursesSection from './catalog/CoursesSection';
import BranchesSection from './catalog/BranchesSection';
import LocationsSection from './catalog/LocationsSection';
import SessionsPanel from './catalog/SessionsPanel';
import UsersSection from '../admin/UsersSection';
import AcademyCoursesSection from './AcademyCoursesSection';
import AcademyCategoriesSection from './AcademyCategoriesSection';
import AcademyEnquiriesSection from './AcademyEnquiriesSection';
import EventsSection from './website/EventsSection';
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

const CASCADE_WARNINGS = {
  states: 'Deleting a State/UT cascades to all its Districts/Cities, Institutions, Programs, Courses, Branches, Academic Years, and Syllabi.',
  cities: 'Deleting a City/District cascades to all Institutions inside it along with their Programs, Courses, Branches, Years, Events, and Syllabi.',
  types: 'Deleting an Institution Type may affect or remove Institutions linked to that type.',
  institutions: 'Deleting an Institution cascades to all its Verified Programs, Courses, Branches, Academic Years, Syllabi, and Events.',
  programs: 'Deleting a Verified Program permanently removes that course/intake record from Analytics, Course Finder, and the Institution Profile.',
  courses: 'Deleting a Course cascades to all its Branches, Academic Years, and uploaded Syllabus files.',
  branches: 'Deleting a Branch cascades to all its Academic Years and uploaded Syllabus files.',
  years: 'Deleting an Academic Year cascades to any uploaded Syllabus files under that year.',
  syllabus: 'Deleting a Syllabus entry permanently removes both the metadata and its stored PDF file.',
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

const fmtDate = (iso) => {
  if (!iso) return null;
  try {
    return new Date(iso).toLocaleDateString('en-IN', { year: 'numeric', month: 'short', day: 'numeric' });
  } catch {
    return null;
  }
};

const ManagementConsole = () => {
  const { user, isAdmin } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const urlTab = searchParams.get('tab');

  const tabs = useMemo(() => [
    { id: 'institutions', label: 'Institutions', icon: 'school' },
    { id: 'cities', label: 'Cities & Districts', icon: 'location_city' },
    { id: 'types', label: 'Institution Types', icon: 'domain' },
    { id: 'courses', label: 'College Courses', icon: 'auto_stories' },
    { id: 'branches', label: 'Branches', icon: 'account_tree' },
    { id: 'years', label: 'Academic Years', icon: 'date_range' },
    { id: 'syllabus', label: 'Syllabus Uploads', icon: 'picture_as_pdf' },
    { id: 'states', label: 'States & UTs', icon: 'map' },
    ...(isAdmin ? [
      { id: 'academy_courses', label: 'Academy Courses', icon: 'workspace_premium' },
      { id: 'academy_categories', label: 'Academy Pillars', icon: 'layers' },
      { id: 'enquiries', label: 'Enquiries', icon: 'mail' },
      { id: 'events', label: 'Events', icon: 'event' },
    ] : []),
    ...(isAdmin ? [{ id: 'users', label: 'Users & Sessions', icon: 'people' }] : []),
  ], [isAdmin]);

  const validTabIds = useMemo(() => new Set(tabs.map((t) => t.id)), [tabs]);
  const [activeTab, setActiveTab] = useState(() => (urlTab && validTabIds.has(urlTab) ? urlTab : 'institutions'));

  useEffect(() => {
    if (urlTab && validTabIds.has(urlTab) && urlTab !== activeTab) {
      setActiveTab(urlTab);
    }
  }, [urlTab, validTabIds, activeTab]);

  // Sub-views of the two tabs that have more than one.
  const [courseViewMode, setCourseViewMode] = useState('institution'); // 'institution' | 'master' | 'programs'
  const [cityViewMode, setCityViewMode] = useState('institutions'); // 'institutions' | 'districts' | 'cities' | 'records'

  // The institution / course picked in one section carries into the next (kept in the URL).
  const institutionId = searchParams.get('institution') || '';
  const linkId = searchParams.get('link') || '';
  const setScope = useCallback((patch) => {
    setSearchParams((prev) => {
      const next = new URLSearchParams(prev);
      Object.entries(patch).forEach(([k, v]) => (v ? next.set(k, v) : next.delete(k)));
      return next;
    }, { replace: true });
    setPage(1);
  }, [setSearchParams]);
  const [filterSession, setFilterSession] = useState('');
  const scopedTabs = ['cities', 'courses', 'branches', 'years', 'syllabus'];
  // Sections that load and render their own data.
  const isCatalogView =
    activeTab === 'branches' ||
    (activeTab === 'courses' && courseViewMode !== 'programs') ||
    (activeTab === 'cities' && cityViewMode !== 'records');
  const notify = useCallback((message, type) => setToast({ message, type }), []);

  // Data state
  const [items, setItems] = useState([]);
  const [totalItems, setTotalItems] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [selectedIds, setSelectedIds] = useState([]);

  // Shared filter & search state
  const [searchQuery, setSearchQuery] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [sortBy, setSortBy] = useState('name_asc');
  const [statesList, setStatesList] = useState([]);
  const [districtsList, setDistrictsList] = useState([]);
  const [filterState, setFilterState] = useState('');
  const [filterDistrict, setFilterDistrict] = useState('');
  const [filterVerification, setFilterVerification] = useState('');
  const [filterLevel, setFilterLevel] = useState('');
  const [filterYear, setFilterYear] = useState('');
  const [programMeta, setProgramMeta] = useState({ years: [], levels: [], streams: [] });

  // Notifications & Reports
  const [toast, setToast] = useState(null);
  const [importReport, setImportReport] = useState(null);
  const [reportTitle, setReportTitle] = useState('');

  // Form modals
  const [modalOpen, setModalOpen] = useState(false);
  const [modalType, setModalType] = useState('institutions');
  const [selectedItem, setSelectedItem] = useState(null);

  const [programModalOpen, setProgramModalOpen] = useState(false);
  const [selectedProgram, setSelectedProgram] = useState(null);

  const [syllabusModalOpen, setSyllabusModalOpen] = useState(false);
  const [selectedSyllabus, setSelectedSyllabus] = useState(null);

  // Safeguard modals (Delete / Delete All / Clean Duplicates)
  const [confirmState, setConfirmState] = useState(null);
  // { mode: 'single' | 'batch' | 'all', entityType, id?, ids?, title, count, deleteAllText }
  const [deleteAllConfirmInput, setDeleteAllConfirmInput] = useState('');
  const [dupModalOpen, setDupModalOpen] = useState(false);
  const [dupPreview, setDupPreview] = useState(null);
  const [dupLoading, setDupLoading] = useState(false);

  const customTabs = useMemo(
    () => new Set(['institutions', 'users', 'academy_courses', 'academy_categories', 'enquiries', 'events']),
    []
  );

  // Load states once for dropdown filters
  useEffect(() => {
    hierarchyApi.getStates().then(setStatesList).catch(() => {});
  }, []);

  // Load districts whenever filterState changes
  useEffect(() => {
    if (filterState) {
      hierarchyApi.getDistricts(filterState).then(setDistrictsList).catch(() => {});
    } else {
      setDistrictsList([]);
      setFilterDistrict('');
    }
  }, [filterState]);

  // Debounce search query
  useEffect(() => {
    const t = setTimeout(() => {
      setDebouncedSearch(searchQuery.trim());
      setPage(1);
    }, 300);
    return () => clearTimeout(t);
  }, [searchQuery]);

  const currentEntityType = useMemo(() => {
    if (activeTab === 'courses') {
      return courseViewMode === 'programs' ? 'programs' : 'courses';
    }

    return activeTab;
  }, [activeTab, courseViewMode]);

  const fetchData = useCallback(async (targetPage = page) => {
    if (customTabs.has(activeTab) || isCatalogView) return;
    setLoading(true);
    setSelectedIds([]);
    try {
      if (activeTab === 'institutions') {
        const res = await institutionApi.searchInstitutionsPaged(
          {
            query: debouncedSearch || undefined,
            state_id: filterState ? parseInt(filterState, 10) : undefined,
            district_id: filterDistrict ? parseInt(filterDistrict, 10) : undefined,
            verification_status: filterVerification || undefined,
            sort: sortBy === 'name_desc' ? 'name_desc' : sortBy === 'newest' ? 'newest' : sortBy === 'oldest' ? 'oldest' : 'name_asc',
          },
          (targetPage - 1) * PAGE_SIZE,
          PAGE_SIZE
        );
        setItems(res.items || []);
        setTotalItems(res.total || 0);
      } else if (activeTab === 'courses' && courseViewMode === 'programs') {
        const res = await programApi.listPrograms({
          search: debouncedSearch || undefined,
          institution_id: institutionId || undefined,
          state_id: filterState ? parseInt(filterState, 10) : undefined,
          district_id: filterDistrict ? parseInt(filterDistrict, 10) : undefined,
          program_level: filterLevel || undefined,
          academic_year: filterYear || undefined,
          verification_status: filterVerification || undefined,
          sort_by: ['intake_desc', 'enrolled_desc', 'year_desc', 'newest', 'name_desc'].includes(sortBy) ? sortBy : 'name_asc',
          skip: (targetPage - 1) * PAGE_SIZE,
          limit: PAGE_SIZE,
        });
        setItems(res.items || []);
        setTotalItems(res.total || 0);
        setProgramMeta({
          years: res.available_academic_years || [],
          levels: res.available_program_levels || [],
          streams: res.available_streams || [],
        });
      } else {
        let data = [];
        if (activeTab === 'states') {
          data = await hierarchyApi.getStates();
        } else if (activeTab === 'cities') {
          data = await hierarchyApi.getDistrictsOverview({
            state_id: filterState ? parseInt(filterState, 10) : undefined,
            search: debouncedSearch || undefined,
          });
        } else if (activeTab === 'types') {
          data = await hierarchyApi.getInstitutionTypes();
        } else if (activeTab === 'years') {
          data = await hierarchyApi.getAcademicYearsOverview({
            search: debouncedSearch || undefined,
            institution_id: institutionId || undefined,
            session_id: filterSession || undefined,
          });
        } else if (activeTab === 'syllabus') {
          data = await syllabusApi.listAll({
            institution_id: institutionId || undefined,
            session_id: filterSession || undefined,
          });
        }
        const rows = Array.isArray(data) ? data : [];
        setItems(rows);
        setTotalItems(rows.length);
      }
    } catch (err) {
      console.error('Error fetching management data:', err);
      setToast({ message: apiErrorMessage(err, 'Failed to fetch data'), type: 'error' });
      setItems([]);
      setTotalItems(0);
    } finally {
      setLoading(false);
    }
  }, [
    activeTab,
    courseViewMode,
    customTabs,
    debouncedSearch,
    filterState,
    filterDistrict,
    filterVerification,
    filterLevel,
    filterYear,
    sortBy,
    page,
    isCatalogView,
    institutionId,
    filterSession,
  ]);

  useEffect(() => {
    fetchData(page);
  }, [fetchData, page]);

  // Client-side filter + sort + pagination for overview tabs (states, cities, types, manual courses, branches, years, syllabus)
  const serverPaged = activeTab === 'institutions' || (activeTab === 'courses' && courseViewMode === 'programs');

  const processedClientRows = useMemo(() => {
    if (serverPaged) return items;
    let rows = [...items];

    if (debouncedSearch) {
      const q = debouncedSearch.toLowerCase();
      rows = rows.filter((r) => {
        const hay = [
          r.name,
          r.title,
          r.year_label,
          r.state_name,
          r.institution_name,
          r.course_name,
          r.branch_name,
          r.category,
          r.code,
          r.pin_code_prefix,
          r.content_text,
        ]
          .filter(Boolean)
          .join(' ')
          .toLowerCase();
        return hay.includes(q);
      });
    }

    rows.sort((a, b) => {
      const aLabel = (a.name || a.title || a.year_label || '').toLowerCase();
      const bLabel = (b.name || b.title || b.year_label || '').toLowerCase();
      if (sortBy === 'name_desc') return bLabel.localeCompare(aLabel);
      if (sortBy === 'count_desc') {
        const ca = a.institution_count ?? a.branch_count ?? a.year_count ?? a.syllabus_count ?? 0;
        const cb = b.institution_count ?? b.branch_count ?? b.year_count ?? b.syllabus_count ?? 0;
        return cb - ca;
      }
      if (sortBy === 'newest') return (b.id || 0) - (a.id || 0);
      if (sortBy === 'oldest') return (a.id || 0) - (b.id || 0);
      return aLabel.localeCompare(bLabel);
    });

    return rows;
  }, [items, serverPaged, debouncedSearch, sortBy]);

  const displayedRows = useMemo(() => {
    if (serverPaged) return items;
    const start = (page - 1) * PAGE_SIZE;
    return processedClientRows.slice(start, start + PAGE_SIZE);
  }, [serverPaged, items, processedClientRows, page]);

  const effectiveTotal = serverPaged ? totalItems : processedClientRows.length;
  const totalPages = Math.max(1, Math.ceil(effectiveTotal / PAGE_SIZE));

  const switchTab = (tabId) => {
    setActiveTab(tabId);
    setPage(1);
    setSelectedIds([]);
    setSearchQuery('');
    setDebouncedSearch('');
    setFilterState('');
    setFilterDistrict('');
    setFilterVerification('');
    setFilterLevel('');
    setFilterYear('');
    setFilterSession('');
    setSortBy('name_asc');
    setSearchParams(institutionId ? { tab: tabId, institution: institutionId } : { tab: tabId }, { replace: true });
  };

  // Add / Edit handlers
  const handleAddNew = () => {
    if (activeTab === 'syllabus') {
      setSelectedSyllabus(null);
      setSyllabusModalOpen(true);
    } else if (activeTab === 'courses' && courseViewMode === 'programs') {
      setSelectedProgram(null);
      setProgramModalOpen(true);
    } else {
      setModalType(activeTab);
      setSelectedItem(null);
      setModalOpen(true);
    }
  };

  const handleEdit = (item) => {
    if (activeTab === 'syllabus') {
      setSelectedSyllabus(item);
      setSyllabusModalOpen(true);
    } else if (activeTab === 'courses' && courseViewMode === 'programs') {
      setSelectedProgram(item);
      setProgramModalOpen(true);
    } else {
      setModalType(activeTab);
      setSelectedItem(item);
      setModalOpen(true);
    }
  };

  // Safe Delete triggers
  const requestSingleDelete = (item) => {
    const label = item.course_name || item.name || item.title || item.year_label || `#${item.id}`;
    setConfirmState({
      mode: 'single',
      entityType: currentEntityType,
      id: item.id,
      title: `Delete "${label}"?`,
      warning: CASCADE_WARNINGS[currentEntityType] || 'This record will be permanently deleted from the database.',
      count: 1,
    });
  };

  const requestBatchDelete = () => {
    if (selectedIds.length === 0) return;
    setConfirmState({
      mode: 'batch',
      entityType: currentEntityType,
      ids: [...selectedIds],
      title: `Delete ${selectedIds.length} selected record(s)?`,
      warning: CASCADE_WARNINGS[currentEntityType] || 'Selected records will be permanently removed.',
      count: selectedIds.length,
    });
  };

  const requestDeleteAll = () => {
    setDeleteAllConfirmInput('');
    const distLabel = activeTab === 'institutions' && filterDistrict ? ' in the selected district' : '';
    setConfirmState({
      mode: 'all',
      entityType: currentEntityType,
      title: `Delete ALL ${currentEntityType}${distLabel}?`,
      warning: `DANGER: This will erase all matching records${distLabel} (${effectiveTotal.toLocaleString()} item(s)). ${CASCADE_WARNINGS[currentEntityType] || ''}`,
      count: effectiveTotal,
    });
  };

  const executeConfirmedDelete = async () => {
    if (!confirmState) return;
    try {
      if (confirmState.mode === 'single') {
        const { entityType, id } = confirmState;
        if (entityType === 'states') await hierarchyApi.deleteState(id);
        else if (entityType === 'cities') await hierarchyApi.deleteDistrict(id);
        else if (entityType === 'types') await hierarchyApi.deleteInstitutionType(id);
        else if (entityType === 'institutions') await institutionApi.deleteInstitution(id);
        else if (entityType === 'programs') await programApi.deleteProgram(id);
        else if (entityType === 'courses') await hierarchyApi.deleteCourse(id);
        else if (entityType === 'branches') await hierarchyApi.deleteBranch(id);
        else if (entityType === 'years') await hierarchyApi.deleteAcademicYear(id);
        else if (entityType === 'syllabus') await syllabusApi.deleteSyllabus(id);
        setToast({ message: 'Record deleted successfully.', type: 'success' });
      } else if (confirmState.mode === 'batch') {
        const res = await bulkApi.deleteBatch(confirmState.entityType, confirmState.ids, false);
        setToast({ message: `Deleted ${res.deleted} selected record(s).`, type: 'success' });
      } else if (confirmState.mode === 'all') {
        const distId = activeTab === 'institutions' && filterDistrict ? parseInt(filterDistrict, 10) : null;
        const res = await bulkApi.deleteBatch(confirmState.entityType, null, true, distId);
        setToast({ message: `Deleted ${res.deleted} record(s).`, type: 'success' });
      }
      setConfirmState(null);
      setDeleteAllConfirmInput('');
      fetchData(page);
    } catch (err) {
      setToast({ message: apiErrorMessage(err, 'Delete operation failed'), type: 'error' });
    }
  };

  // Duplicate Preview & Cleanup
  const openDuplicateReview = async () => {
    setDupModalOpen(true);
    setDupLoading(true);
    try {
      const preview = await bulkApi.previewDuplicates();
      setDupPreview(preview);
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
      fetchData(page);
    } catch (err) {
      setToast({ message: apiErrorMessage(err, 'Deduplication failed'), type: 'error' });
    } finally {
      setDupLoading(false);
    }
  };

  const toggleSelectAll = () => {
    if (displayedRows.length > 0 && selectedIds.length === displayedRows.length) {
      setSelectedIds([]);
    } else {
      setSelectedIds(displayedRows.map((i) => i.id));
    }
  };

  const toggleSelectOne = (id) => {
    setSelectedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  };

  const toggleAllVisible = displayedRows.length > 0 && selectedIds.length === displayedRows.length;

  return (
    <div className="max-w-screen-xl mx-auto px-6 py-8">
      {toast && <Toast message={toast.message} type={toast.type} onClose={() => setToast(null)} />}

      {/* Header */}
      <div className="flex flex-col lg:flex-row justify-between items-start lg:items-center gap-4 mb-6">
        <div>
          <div className="flex flex-wrap items-center gap-2 mb-1.5">
            <span className="bg-primary-container/15 text-primary text-xs font-label font-bold px-2.5 py-0.5 rounded-full uppercase">
              {user?.role?.toUpperCase()} ACCESS
            </span>
            <span className="text-xs font-label text-on-surface-variant">
              OD AI HUB Central Directory • Reference Academic Year <strong>2026–27</strong>
            </span>
          </div>
          <h1 className="font-headline text-3xl font-bold text-on-surface">
            Management Console
          </h1>
          <div className="mt-2 flex flex-wrap items-center gap-2 text-xs font-label">
            <Link
              to="/coaching"
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-surface-container-high hover:bg-surface-container-highest text-on-surface-variant font-semibold transition-colors"
            >
              <span className="material-symbols-outlined text-sm text-primary">cast_for_education</span>
              Coaching Directory
            </Link>
            <Link
              to="/problem-statements"
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-surface-container-high hover:bg-surface-container-highest text-on-surface-variant font-semibold transition-colors"
            >
              <span className="material-symbols-outlined text-sm text-primary">assignment</span>
              Problem Statements CMS
            </Link>
            <Link
              to="/analytics"
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-surface-container-high hover:bg-surface-container-highest text-on-surface-variant font-semibold transition-colors"
            >
              <span className="material-symbols-outlined text-sm text-primary">monitoring</span>
              Analytics Hub
            </Link>
            <Link
              to="/course-matrix"
              className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-surface-container-high hover:bg-surface-container-highest text-on-surface-variant font-semibold transition-colors"
            >
              <span className="material-symbols-outlined text-sm text-primary">grid_view</span>
              College Course Finder
            </Link>
          </div>
        </div>

        {/* Action Buttons */}
        {!customTabs.has(activeTab) && (
          <div className="flex flex-wrap gap-2.5">
            {isAdmin && (
              <button
                type="button"
                onClick={openDuplicateReview}
                className="bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-700 font-label text-sm font-semibold px-4 py-2.5 rounded-xl transition-colors flex items-center gap-2 border border-emerald-500/20"
                title="Scan and merge duplicate records safely"
              >
                <span className="material-symbols-outlined text-lg">auto_fix_high</span>
                Clean Duplicates
              </button>
            )}

            <BatchImportMenu
              onReport={(report, title) => {
                setImportReport(report);
                setReportTitle(title);
              }}
              onDone={() => fetchData(page)}
              setToast={setToast}
              defaultCategory={currentEntityType}
            />

            {!isCatalogView && <button
              type="button"
              onClick={handleAddNew}
              className="bg-primary hover:bg-primary/90 text-on-primary font-label text-sm font-bold px-5 py-2.5 rounded-xl shadow-md transition-all flex items-center gap-2"
            >
              <span className="material-symbols-outlined text-lg">
                {activeTab === 'syllabus' ? 'upload_file' : 'add'}
              </span>
              {activeTab === 'syllabus'
                ? 'Upload Syllabus PDF'
                : currentEntityType === 'programs'
                ? 'Add Program'
                : 'Add New'}
            </button>}
          </div>
        )}
      </div>

      {/* Tabs Nav */}
      <div className="flex overflow-x-auto border-b border-outline-variant/30 mb-6 gap-2 no-scrollbar pb-1">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => switchTab(tab.id)}
            className={`whitespace-nowrap flex items-center gap-2 font-label text-sm font-bold px-4 py-3 border-b-2 transition-all ${
              activeTab === tab.id
                ? 'text-primary border-primary bg-primary/5 rounded-t-xl'
                : 'text-on-surface-variant border-transparent hover:text-on-surface hover:bg-surface-container-low/50 rounded-t-xl'
            }`}
          >
            <span className="material-symbols-outlined text-lg">{tab.icon}</span>
            {tab.label}
          </button>
        ))}
      </div>

      {/* Import / Validation Report */}
      {!customTabs.has(activeTab) && (
        <ImportReport report={importReport} title={reportTitle} onClose={() => setImportReport(null)} />
      )}

      {scopedTabs.includes(activeTab) && (
        <div className="mb-4 flex flex-col md:flex-row md:items-center gap-2 bg-surface-container-low/70 border border-outline-variant/30 rounded-2xl p-3">
          <span className="text-xs font-label font-bold text-on-surface-variant uppercase whitespace-nowrap">Institution</span>
          <div className="flex-grow max-w-xl">
            <InstitutionSelector
              allowClear
              clearLabel="All institutions"
              placeholder="All institutions — search to narrow this section"
              value={institutionId}
              onChange={(id) => setScope({ institution: id ? String(id) : '', link: '' })}
            />
          </div>
        </div>
      )}

      {(activeTab === 'courses' || activeTab === 'cities') && (
        <div className="mb-4 flex flex-wrap gap-1 rounded-xl bg-surface-container-highest/60 p-1 w-fit">
          {(activeTab === 'courses'
            ? [['institution', 'By Institution'], ['master', 'Unique Course List'], ['programs', 'Program Records']]
            : [['institutions', 'By Institution'], ['districts', 'By District'], ['cities', 'City Records'], ['records', 'District Records']]
          ).map(([mode, label]) => {
            const current = activeTab === 'courses' ? courseViewMode : cityViewMode;
            return (
              <button
                key={mode}
                type="button"
                onClick={() => {
                  (activeTab === 'courses' ? setCourseViewMode : setCityViewMode)(mode);
                  setItems([]);
                  setPage(1);
                  setSortBy('name_asc');
                }}
                className={`px-4 py-2 rounded-lg text-xs font-label font-bold ${current === mode ? 'bg-primary text-on-primary shadow-sm' : 'text-on-surface-variant'}`}
              >
                {label}
              </button>
            );
          })}
        </div>
      )}

      {activeTab === 'years' && (
        <SessionsPanel
          selectedId={filterSession}
          onSelect={(id) => { setFilterSession(id); setPage(1); }}
          isAdmin={isAdmin}
          notify={notify}
          onChanged={() => fetchData(page)}
        />
      )}

      {/* Search, Filters & Sort Bar (for all standard tabs) */}
      {!customTabs.has(activeTab) && !isCatalogView && (
        <div className="mb-4 bg-surface-container-lowest border border-outline-variant/30 rounded-2xl p-4 shadow-sm flex flex-col gap-3">
          <div className="flex flex-col lg:flex-row gap-3 items-stretch lg:items-center justify-between">
            {/* Search Input */}
            <div className="relative flex-grow max-w-md">
              <span className="material-symbols-outlined absolute left-3 top-1/2 -translate-y-1/2 text-on-surface-variant text-lg">
                search
              </span>
              <input
                type="text"
                placeholder={
                  activeTab === 'institutions'
                    ? 'Search college name, AISHE/AICTE ID, or city...'
                    : currentEntityType === 'programs'
                    ? 'Search course name, branch, college, or stream...'
                    : `Search ${activeTab}...`
                }
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full bg-surface-container-low border border-outline-variant/40 rounded-xl pl-10 pr-8 py-2 text-sm text-on-surface focus:outline-none focus:ring-2 focus:ring-primary"
              />
              {searchQuery && (
                <button
                  type="button"
                  onClick={() => setSearchQuery('')}
                  className="absolute right-2.5 top-1/2 -translate-y-1/2 text-on-surface-variant hover:text-on-surface"
                  aria-label="Clear search"
                >
                  <span className="material-symbols-outlined text-base">close</span>
                </button>
              )}
            </div>

            {/* Filters */}
            <div className="flex flex-wrap items-center gap-2">
              {(activeTab === 'institutions' || activeTab === 'cities' || currentEntityType === 'programs') && (
                <select
                  value={filterState}
                  onChange={(e) => {
                    setFilterState(e.target.value);
                    setFilterDistrict('');
                    setPage(1);
                  }}
                  className="bg-surface-container-low border border-outline-variant/40 rounded-xl px-3 py-2 text-xs font-label font-semibold text-on-surface max-w-[180px]"
                >
                  <option value="">All States / UTs</option>
                  {statesList.map((st) => (
                    <option key={st.id} value={st.id}>{st.name}</option>
                  ))}
                </select>
              )}

              {(activeTab === 'institutions' || currentEntityType === 'programs') && filterState && (
                <select
                  value={filterDistrict}
                  onChange={(e) => {
                    setFilterDistrict(e.target.value);
                    setPage(1);
                  }}
                  className="bg-surface-container-low border border-outline-variant/40 rounded-xl px-3 py-2 text-xs font-label font-semibold text-on-surface max-w-[180px]"
                >
                  <option value="">All Districts</option>
                  {districtsList.map((d) => (
                    <option key={d.id} value={d.id}>{d.name}</option>
                  ))}
                </select>
              )}

              {(activeTab === 'institutions' || currentEntityType === 'programs') && (
                <select
                  value={filterVerification}
                  onChange={(e) => {
                    setFilterVerification(e.target.value);
                    setPage(1);
                  }}
                  className="bg-surface-container-low border border-outline-variant/40 rounded-xl px-3 py-2 text-xs font-label font-semibold text-on-surface"
                >
                  <option value="">All Verification Status</option>
                  <option value="Verified">Verified</option>
                  <option value="Pending Verification">Pending Verification</option>
                  <option value="Unverified">Unverified</option>
                  <option value="Outdated">Outdated</option>
                </select>
              )}

              {currentEntityType === 'programs' && (
                <>
                  <select
                    value={filterLevel}
                    onChange={(e) => {
                      setFilterLevel(e.target.value);
                      setPage(1);
                    }}
                    className="bg-surface-container-low border border-outline-variant/40 rounded-xl px-3 py-2 text-xs font-label font-semibold text-on-surface"
                  >
                    <option value="">All Levels</option>
                    {programMeta.levels.map((lvl) => (
                      <option key={lvl} value={lvl}>{lvl}</option>
                    ))}
                  </select>
                  <select
                    value={filterYear}
                    onChange={(e) => {
                      setFilterYear(e.target.value);
                      setPage(1);
                    }}
                    className="bg-surface-container-low border border-outline-variant/40 rounded-xl px-3 py-2 text-xs font-label font-semibold text-on-surface"
                  >
                    <option value="">All Academic Years</option>
                    {programMeta.years.map((yr) => (
                      <option key={yr} value={yr}>{yr}</option>
                    ))}
                  </select>
                </>
              )}

              {/* Sort dropdown */}
              <select
                value={sortBy}
                onChange={(e) => {
                  setSortBy(e.target.value);
                  setPage(1);
                }}
                className="bg-surface-container-low border border-outline-variant/40 rounded-xl px-3 py-2 text-xs font-label font-semibold text-on-surface"
              >
                <option value="name_asc">Sort: Name A–Z</option>
                <option value="name_desc">Sort: Name Z–A</option>
                {currentEntityType === 'programs' && (
                  <>
                    <option value="year_desc">Sort: Latest Academic Year</option>
                    <option value="intake_desc">Sort: Highest Intake</option>
                    <option value="enrolled_desc">Sort: Highest Enrolled</option>
                  </>
                )}
                {!serverPaged && activeTab !== 'states' && activeTab !== 'types' && activeTab !== 'syllabus' && (
                  <option value="count_desc">Sort: Most Linked Children</option>
                )}
                <option value="newest">Sort: Newest Added</option>
                <option value="oldest">Sort: Oldest Added</option>
              </select>
            </div>
          </div>

          {/* Count + Batch Actions Row */}
          <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-outline-variant/20 text-xs">
            <span className="font-label text-on-surface-variant font-medium">
              {effectiveTotal === 0
                ? '0 records matching current filters'
                : `Showing ${(page - 1) * PAGE_SIZE + 1}–${Math.min(page * PAGE_SIZE, effectiveTotal)} of ${effectiveTotal.toLocaleString()} records`}
            </span>

            <div className="flex flex-wrap items-center gap-2">
              {selectedIds.length > 0 && isAdmin && (
                <button
                  type="button"
                  onClick={requestBatchDelete}
                  className="bg-error text-on-error font-label text-xs font-bold px-3.5 py-1.5 rounded-lg flex items-center gap-1.5 shadow-sm hover:opacity-90"
                >
                  <span className="material-symbols-outlined text-sm">delete_sweep</span>
                  Delete Selected ({selectedIds.length})
                </button>
              )}

              {effectiveTotal > 0 && isAdmin && (
                <button
                  type="button"
                  onClick={requestDeleteAll}
                  className="bg-error/10 hover:bg-error/20 text-error font-label text-xs font-bold px-3.5 py-1.5 rounded-lg flex items-center gap-1.5 border border-error/25 transition-colors"
                >
                  <span className="material-symbols-outlined text-sm">delete_forever</span>
                  {activeTab === 'institutions' && filterDistrict ? 'Delete All in District' : `Delete All (${effectiveTotal.toLocaleString()})`}
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Custom Section Views */}
      {activeTab === 'institutions' ? (
        <InstitutionsManager embedded />
      ) : activeTab === 'users' ? (
        <UsersSection />
      ) : activeTab === 'academy_courses' ? (
        <AcademyCoursesSection />
      ) : activeTab === 'academy_categories' ? (
        <AcademyCategoriesSection />
      ) : activeTab === 'enquiries' ? (
        <AcademyEnquiriesSection />
      ) : activeTab === 'events' ? (
        <EventsSection />
      ) : activeTab === 'cities' && cityViewMode !== 'records' ? (
        <LocationsSection view={cityViewMode} institutionId={institutionId} isAdmin={isAdmin} notify={notify} />
      ) : activeTab === 'courses' && courseViewMode !== 'programs' ? (
        <CoursesSection
          view={courseViewMode}
          institutionId={institutionId}
          isAdmin={isAdmin}
          notify={notify}
          onShowOfferings={() => setCourseViewMode('institution')}
          onOpenBranches={(l) => {
            setActiveTab('branches');
            setScope({ tab: 'branches', institution: String(l.institution_id), link: String(l.id) });
          }}
        />
      ) : activeTab === 'branches' ? (
        <BranchesSection
          institutionId={institutionId}
          linkId={linkId}
          onSelectLink={(id) => setScope({ link: id })}
          isAdmin={isAdmin}
          notify={notify}
        />
      ) : loading ? (
        <div className="flex justify-center py-20">
          <span className="material-symbols-outlined animate-spin text-primary text-4xl">progress_activity</span>
        </div>
      ) : displayedRows.length === 0 ? (
        <EmptyState
          title={`No ${currentEntityType} found`}
          description="Try clearing your search or filters, or add a new record above."
          icon="folder_open"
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
                      onChange={toggleSelectAll}
                      className="w-4 h-4 rounded text-primary cursor-pointer"
                      aria-label="Select all rows on page"
                    />
                  </th>
                  <th className="p-4 w-12">#</th>
                  {currentEntityType === 'institutions' && (
                    <>
                      <th className="p-4">Institution & Contacts</th>
                      <th className="p-4">Location & Type</th>
                      <th className="p-4">Official IDs & University</th>
                      <th className="p-4">Verification & Year</th>
                    </>
                  )}
                  {currentEntityType === 'programs' && (
                    <>
                      <th className="p-4">Course & Specialization</th>
                      <th className="p-4">Level & Stream</th>
                      <th className="p-4">Institution & Location</th>
                      <th className="p-4">Intake / Enrolled</th>
                      <th className="p-4">Verification & Source</th>
                    </>
                  )}
                  {currentEntityType === 'cities' && (
                    <>
                      <th className="p-4">City / District</th>
                      <th className="p-4">State / UT</th>
                      <th className="p-4">PIN Prefix</th>
                      <th className="p-4">Institutions</th>
                    </>
                  )}
                  {currentEntityType === 'years' && (
                    <>
                      <th className="p-4">Academic Year</th>
                      <th className="p-4">Branch & Course</th>
                      <th className="p-4">Institution</th>
                      <th className="p-4">Seats / Strength</th>
                    </>
                  )}
                  {currentEntityType === 'states' && (
                    <>
                      <th className="p-4">State / UT Name</th>
                      <th className="p-4">Territory Type</th>
                      <th className="p-4">Code</th>
                    </>
                  )}
                  {currentEntityType === 'types' && (
                    <>
                      <th className="p-4">Institution Type</th>
                      <th className="p-4">Category</th>
                    </>
                  )}
                  {currentEntityType === 'syllabus' && (
                    <>
                      <th className="p-4">Syllabus Title</th>
                      <th className="p-4">Academic Mapping</th>
                      <th className="p-4">PDF Document</th>
                    </>
                  )}
                  <th className="p-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant/15">
                {displayedRows.map((item, index) => (
                  <tr key={item.id} className="hover:bg-surface-container-low/40 transition-colors">
                    <td className="p-4">
                      <input
                        type="checkbox"
                        checked={selectedIds.includes(item.id)}
                        onChange={() => toggleSelectOne(item.id)}
                        className="w-4 h-4 rounded text-primary cursor-pointer"
                        aria-label={`Select row ${item.id}`}
                      />
                    </td>
                    <td className="p-4 font-mono text-xs text-on-surface-variant">
                      {(page - 1) * PAGE_SIZE + index + 1}
                    </td>

                    {/* Institutions Row */}
                    {currentEntityType === 'institutions' && (
                      <>
                        <td className="p-4 max-w-xs">
                          <Link
                            to={`/institution/${item.id}`}
                            className="font-bold text-on-surface hover:text-primary transition-colors block"
                          >
                            {item.name}
                          </Link>
                          <div className="text-xs text-on-surface-variant mt-0.5 space-y-0.5">
                            {(item.city || item.pin_code) && (
                              <div>{[item.city, item.pin_code ? `PIN ${item.pin_code}` : null].filter(Boolean).join(' • ')}</div>
                            )}
                            {(item.phone || item.email) && (
                              <div className="truncate">{[item.phone, item.email].filter(Boolean).join(' | ')}</div>
                            )}
                          </div>
                        </td>
                        <td className="p-4 text-xs">
                          <div className="font-semibold text-on-surface">
                            {item.district?.name || '—'}{item.district?.state?.name ? `, ${item.district.state.name}` : ''}
                          </div>
                          <div className="text-primary font-semibold mt-0.5">
                            {item.institution_type?.name || '—'}
                          </div>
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
                          {item.affiliating_university && (
                            <div className="text-on-surface-variant mt-1 truncate max-w-[200px]" title={item.affiliating_university}>
                              {item.affiliating_university}
                            </div>
                          )}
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
                      </>
                    )}

                    {/* Verified Programs Row */}
                    {currentEntityType === 'programs' && (
                      <>
                        <td className="p-4 max-w-xs">
                          <div className="font-bold text-on-surface">{item.course_name}</div>
                          <div className="text-xs text-on-surface-variant mt-0.5">
                            {[item.branch_specialization, item.duration].filter(Boolean).join(' • ') || 'Standard curriculum'}
                          </div>
                        </td>
                        <td className="p-4 text-xs">
                          <span className="inline-block bg-primary/10 text-primary font-bold px-2 py-0.5 rounded-full">
                            {item.program_level}
                          </span>
                          {item.stream && <div className="text-on-surface-variant mt-1">{item.stream}</div>}
                          <div className="text-[11px] text-on-surface-variant">{item.study_mode} • {item.shift}</div>
                        </td>
                        <td className="p-4 text-xs max-w-[230px]">
                          <Link
                            to={`/institution/${item.institution_id}`}
                            className="font-semibold text-on-surface hover:text-primary block truncate"
                            title={item.institution_name}
                          >
                            {item.institution_name || `Institution #${item.institution_id}`}
                          </Link>
                          <div className="text-on-surface-variant">
                            {[item.district_name, item.state_name].filter(Boolean).join(', ') || '—'}
                          </div>
                        </td>
                        <td className="p-4 text-xs">
                          <div className="font-semibold text-on-surface">
                            Intake: {item.approved_intake ?? 'N/A'} <span className="text-on-surface-variant">| Enrolled: {item.enrolled_students ?? 'N/A'}</span>
                          </div>
                          <div className="font-mono text-[11px] text-primary mt-0.5">
                            AY {item.academic_year}
                          </div>
                        </td>
                        <td className="p-4 text-xs">
                          <VerificationBadge status={item.verification_status} />
                          <div className="text-on-surface-variant mt-1 truncate max-w-[160px]" title={item.data_source || ''}>
                            {item.data_source || 'Unattributed'}{fmtDate(item.last_verified_at) ? ` • ${fmtDate(item.last_verified_at)}` : ''}
                          </div>
                        </td>
                      </>
                    )}

                    {/* Cities / Districts Row */}
                    {currentEntityType === 'cities' && (
                      <>
                        <td className="p-4 font-bold text-on-surface">{item.name}</td>
                        <td className="p-4 text-xs text-on-surface-variant font-medium">{item.state_name || '—'}</td>
                        <td className="p-4 text-xs font-mono text-on-surface-variant">{item.pin_code_prefix || '—'}</td>
                        <td className="p-4 text-xs font-semibold text-primary">{item.institution_count ?? 0}</td>
                      </>
                    )}

                    {/* Academic Years Row */}
                    {currentEntityType === 'years' && (
                      <>
                        <td className="p-4 font-bold text-on-surface">
                          {item.year_label}
                          <div className="text-xs font-mono font-normal text-primary">{item.session_label ? `AY ${item.session_label}` : 'Academic year not set'}</div>
                        </td>
                        <td className="p-4 text-xs">
                          <div className="font-semibold text-on-surface">{item.branch_name || '—'}</div>
                          <div className="text-on-surface-variant">{item.course_name || ''}</div>
                        </td>
                        <td className="p-4 text-xs font-semibold text-primary">{item.institution_name || '—'}</td>
                        <td className="p-4 text-xs font-medium text-on-surface">
                          <span className="font-bold">{item.total_seats}</span> seats /{' '}
                          <span className="text-primary font-bold">{item.student_strength}</span> enrolled
                          <span className="text-on-surface-variant ml-2">({item.syllabus_count ?? 0} PDF)</span>
                        </td>
                      </>
                    )}

                    {/* States Row */}
                    {currentEntityType === 'states' && (
                      <>
                        <td className="p-4 font-bold text-on-surface">{item.name}</td>
                        <td className="p-4 text-xs text-on-surface-variant">{item.is_ut ? 'Union Territory' : 'State'}</td>
                        <td className="p-4 text-xs font-mono text-on-surface-variant">{item.code || '—'}</td>
                      </>
                    )}

                    {/* Types Row */}
                    {currentEntityType === 'types' && (
                      <>
                        <td className="p-4 font-bold text-on-surface">{item.name}</td>
                        <td className="p-4 text-xs text-on-surface-variant">{item.category || 'Uncategorized'}</td>
                      </>
                    )}

                    {/* Syllabus Row */}
                    {currentEntityType === 'syllabus' && (
                      <>
                        <td className="p-4">
                          <div className="font-bold text-on-surface">{item.title}</div>
                          {item.content_text && (
                            <div className="text-xs text-on-surface-variant mt-0.5 line-clamp-1">{item.content_text}</div>
                          )}
                        </td>
                        <td className="p-4 text-xs text-on-surface-variant">
                          <div className="font-semibold text-on-surface">{item.institution_name || '—'}</div>
                          <div>{[item.course_name, item.branch_name, item.session_label || item.year_label].filter(Boolean).join(' • ') || '—'}</div>
                        </td>
                        <td className="p-4 text-xs">
                          {item.file_url ? (
                            <div className="flex items-center gap-2">
                              <a href={item.file_url} download className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-surface-container-high font-bold">
                                <span className="material-symbols-outlined text-sm">download</span>
                                Download
                              </a>
                              <a
                                href={item.file_url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-primary/10 text-primary font-bold hover:bg-primary/20 transition-colors"
                              >
                                <span className="material-symbols-outlined text-sm">visibility</span>
                                Preview PDF
                              </a>
                            </div>
                          ) : (
                            <span className="text-on-surface-variant italic">No PDF attached</span>
                          )}
                        </td>
                      </>
                    )}

                    {/* Row Actions */}
                    <td className="p-4 text-right whitespace-nowrap space-x-1">
                      {currentEntityType === 'institutions' && (
                        <Link
                          to={`/institution/${item.id}`}
                          className="text-on-surface-variant hover:text-primary p-1.5 inline-flex items-center justify-center rounded-lg hover:bg-primary/10 transition-colors"
                          title="View Public Profile"
                        >
                          <span className="material-symbols-outlined text-lg">open_in_new</span>
                        </Link>
                      )}
                      <button
                        type="button"
                        onClick={() => handleEdit(item)}
                        className="text-primary hover:bg-primary/10 p-1.5 rounded-lg transition-colors"
                        title="Edit"
                      >
                        <span className="material-symbols-outlined text-lg">edit</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => requestSingleDelete(item)}
                        className="text-error hover:bg-error/10 p-1.5 rounded-lg transition-colors"
                        title="Delete"
                      >
                        <span className="material-symbols-outlined text-lg">delete</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Pagination Footer */}
          {totalPages > 1 && (
            <div className="flex flex-col sm:flex-row justify-between items-center gap-3 px-6 py-4 bg-surface-container-low/40 border-t border-outline-variant/20">
              <span className="text-xs font-label text-on-surface-variant">
                Page <strong>{page}</strong> of <strong>{totalPages.toLocaleString()}</strong> ({effectiveTotal.toLocaleString()} total)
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

      {/* Modals */}
      {modalOpen && <HierarchyFormModal
        isOpen={modalOpen}
        onClose={() => {
          setModalOpen(false);
          setSelectedItem(null);
        }}
        entityType={modalType}
        initialData={selectedItem}
        onSuccess={() => {
          setToast({ message: `${selectedItem ? 'Updated' : 'Created'} successfully!`, type: 'success' });
          fetchData(page);
        }}
      />}

      <ProgramFormModal
        isOpen={programModalOpen}
        onClose={() => {
          setProgramModalOpen(false);
          setSelectedProgram(null);
        }}
        initialData={selectedProgram}
        onSuccess={() => {
          setToast({ message: `Program ${selectedProgram ? 'updated' : 'created'} cleanly!`, type: 'success' });
          fetchData(page);
        }}
      />

      <SyllabusUploadModal
        isOpen={syllabusModalOpen}
        onClose={() => {
          setSyllabusModalOpen(false);
          setSelectedSyllabus(null);
        }}
        initialData={selectedSyllabus}
        defaultInstitutionId={institutionId}
        onSuccess={() => {
          setToast({ message: `Syllabus ${selectedSyllabus ? 'updated' : 'uploaded'} successfully!`, type: 'success' });
          fetchData(page);
        }}
      />

      {/* Delete / Cascade Confirmation Modal */}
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
                <p className="font-semibold text-error mb-1">Cascade & Data Impact Warning</p>
                <p className="text-xs text-on-surface-variant leading-relaxed">{confirmState.warning}</p>
              </div>
            </div>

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
              Found <strong className="text-on-surface">{dupPreview.total_duplicates}</strong> duplicate record(s). Cleaning merges child relationships (districts, institutions, courses, branches, and programs) to the primary record before removing redundant entries.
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

export default ManagementConsole;
