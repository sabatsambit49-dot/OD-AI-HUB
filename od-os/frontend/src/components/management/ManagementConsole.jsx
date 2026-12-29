import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { hierarchyApi } from '../../api/hierarchyApi';
import { institutionApi } from '../../api/institutionApi';
import { syllabusApi } from '../../api/syllabusApi';
import { bulkApi, apiErrorMessage } from '../../api/bulkApi';
import BatchImportMenu from './BatchImportMenu';
import ImportReport from './ImportReport';
import HierarchyFormModal from './HierarchyFormModal';
import SyllabusUploadModal from './SyllabusUploadModal';
import UsersSection from '../admin/UsersSection';
import EmptyState from '../common/EmptyState';
import Toast from '../common/Toast';
import { getPage } from '../../api/paging';

const FORM_TYPE = {
  states: 'state',
  cities: 'district',
  types: 'institutionType',
  institutions: 'institution',
  courses: 'course',
  branches: 'branch',
  years: 'academicYear',
};

// these tabs can hold many thousands of records, so they are shown a page at a time
const PAGE_SIZE = 100;
const PAGED = { institutions: '/institutions', courses: '/courses', branches: '/branches', years: '/academic-years' };

const ManagementConsole = () => {
  const { isAdmin, isEditor: isSiteEditor, canEnterData } = useAuth();
  // Staff with the Data Entry role add and edit college data here, like an editor.
  const isEditor = isSiteEditor || canEnterData;
  const [searchParams, setSearchParams] = useSearchParams();

  const allTabs = [
    { id: 'institutions', label: 'Institutions', icon: 'school' },
    { id: 'cities', label: 'Cities', icon: 'location_city' },
    { id: 'courses', label: 'College Courses', icon: 'auto_stories' },
    { id: 'branches', label: 'Branches', icon: 'account_tree' },
    { id: 'years', label: 'Academic Years', icon: 'date_range' },
    { id: 'states', label: 'States', icon: 'map' },
    { id: 'types', label: 'Institution Types', icon: 'domain' },
    { id: 'syllabus', label: 'Syllabus Uploads', icon: 'picture_as_pdf' },
    ...(isAdmin ? [{ id: 'users', label: 'Users & Sessions', icon: 'people' }] : []),
  ];
  const validTabIds = allTabs.map((t) => t.id);

  const requested = searchParams.get('tab');
  const initialTab = validTabIds.includes(requested) ? requested : 'institutions';
  const [activeTab, setActiveTab] = useState(initialTab);
  const [selectedCity, setSelectedCity] = useState('');
  const [cities, setCities] = useState([]);

  const [dataList, setDataList] = useState([]);
  const [page, setPage] = useState(0);
  const [total, setTotal] = useState(0);
  const [searchText, setSearchText] = useState('');
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [selectedIds, setSelectedIds] = useState([]);
  const [deduping, setDeduping] = useState(false);

  const [modalOpen, setModalOpen] = useState(false);
  const [modalType, setModalType] = useState('institution');
  const [selectedItem, setSelectedItem] = useState(null);
  const [syllabusModalOpen, setSyllabusModalOpen] = useState(false);

  const [importReport, setImportReport] = useState(null); // { report, title }

  const [toast, setToast] = useState(null);

  // Keep the tab in sync with the URL (and fall back to Institutions for removed tabs)
  useEffect(() => {
    const tabParam = searchParams.get('tab');
    if (tabParam && validTabIds.includes(tabParam) && tabParam !== activeTab) {
      setActiveTab(tabParam);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams]);

  const handleTabChange = (tabId) => {
    setActiveTab(tabId);
    setSearchParams({ tab: tabId });
    setImportReport(null);
    setSelectedIds([]);
  };

  useEffect(() => {
    const timer = setTimeout(() => { setSearch(searchText.trim()); setPage(0); }, 350);
    return () => clearTimeout(timer);
  }, [searchText]);

  useEffect(() => { setPage(0); }, [activeTab, selectedCity]);

  useEffect(() => {
    hierarchyApi.getDistricts().then((data) => setCities(data)).catch(console.error);
  }, []);

  const fetchData = async () => {
    if (activeTab === 'users') {
      setDataList([]);
      setSelectedIds([]);
      setLoading(false);
      return;
    }
    setLoading(true);
    setSelectedIds([]);
    try {
      let data = [];
      const params = selectedCity ? { district_id: selectedCity } : {};
      if (activeTab === 'states') data = await hierarchyApi.getStates();
      else if (activeTab === 'cities') data = await hierarchyApi.getDistricts();
      else if (activeTab === 'types') data = await hierarchyApi.getInstitutionTypes();
      else if (PAGED[activeTab]) {
        const found = await getPage(PAGED[activeTab], {
          ...params,
          skip: page * PAGE_SIZE,
          limit: PAGE_SIZE,
          q: activeTab === 'institutions' && search ? search : undefined,
        });
        // deleting the last record of the last page: step back one page
        if (!found.items.length && page > 0) setPage(page - 1);
        data = found.items;
        setTotal(found.total);
      }
      else if (activeTab === 'syllabus') data = await syllabusApi.listAll(params);
      setDataList(data);
    } catch (err) {
      console.error(err);
      setDataList([]);
      setToast({ message: apiErrorMessage(err, 'Failed to fetch console data'), type: 'error' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeTab, selectedCity, page, search]);

  const recordCount = PAGED[activeTab] ? total : dataList.length;
  const firstNumber = PAGED[activeTab] ? page * PAGE_SIZE : 0;
  const pageCount = Math.max(1, Math.ceil(total / PAGE_SIZE));

  const handleCreateNew = () => {
    if (activeTab === 'syllabus') {
      setSyllabusModalOpen(true);
    } else {
      setModalType(FORM_TYPE[activeTab] || 'institution');
      setSelectedItem(null);
      setModalOpen(true);
    }
  };

  const handleEdit = (item) => {
    setModalType(FORM_TYPE[activeTab] || 'institution');
    setSelectedItem(item);
    setModalOpen(true);
  };

  const handleDelete = async (id) => {
    if (!window.confirm('Are you sure you want to delete this record? This action is permanent.')) return;
    try {
      if (activeTab === 'states') await hierarchyApi.deleteState(id);
      else if (activeTab === 'cities') await hierarchyApi.deleteDistrict(id);
      else if (activeTab === 'types') await hierarchyApi.deleteInstitutionType(id);
      else if (activeTab === 'institutions') await institutionApi.deleteInstitution(id);
      else if (activeTab === 'courses') await hierarchyApi.deleteCourse(id);
      else if (activeTab === 'branches') await hierarchyApi.deleteBranch(id);
      else if (activeTab === 'years') await hierarchyApi.deleteAcademicYear(id);
      else if (activeTab === 'syllabus') await syllabusApi.deleteSyllabus(id);

      setDataList((prev) => prev.filter((item) => item.id !== id));
      setSelectedIds((prev) => prev.filter((item) => item !== id));
      setToast({ message: 'Record deleted successfully', type: 'success' });
      fetchData();
    } catch (err) {
      console.error(err);
      setToast({ message: apiErrorMessage(err, 'Delete operation failed'), type: 'error' });
    }
  };

  const toggleSelectItem = (id) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const toggleSelectAll = () => {
    if (selectedIds.length === dataList.length) {
      setSelectedIds([]);
    } else {
      setSelectedIds(dataList.map((item) => item.id));
    }
  };

  const handleBatchDelete = async () => {
    if (selectedIds.length === 0) return;
    if (!window.confirm(`Are you sure you want to delete the ${selectedIds.length} selected record(s)? This action is permanent.`)) return;

    try {
      const res = await bulkApi.deleteBatch(activeTab, selectedIds);
      setDataList((prev) => prev.filter((item) => !selectedIds.includes(item.id)));
      setSelectedIds([]);
      setToast({ message: `Successfully deleted ${res.deleted || selectedIds.length} record(s)`, type: 'success' });
      fetchData();
    } catch (err) {
      console.error(err);
      setToast({ message: apiErrorMessage(err, 'Batch delete failed'), type: 'error' });
    }
  };

  // Parent columns, so that records with the same name can be told apart.
  const college = ['College', (x) => x.institution_name || x.college_name];
  const city = ['City', (x) => x.city_name];
  const columns = {
    cities: [['State', (x) => x.state?.name]],
    institutions: [['City', (x) => x.district?.name], ['Type', (x) => x.institution_type?.name], ['Address', (x) => x.address]],
    courses: [college, city],
    branches: [['Course', (x) => x.course_name], college, city],
    years: [['Branch', (x) => x.branch_name], ['Course', (x) => x.course_name], college, city],
  }[activeTab] || [];

  const handleDeleteAll = async () => {
    if (dataList.length === 0) return;
    const tabName = allTabs.find((t) => t.id === activeTab)?.label || activeTab;
    // States, cities and types are not filtered by city, so say that the filter is ignored there.
    const scope = !selectedCity ? '' : ['states', 'cities', 'types'].includes(activeTab)
      ? ' The city filter does NOT apply to this tab.'
      : ' Only the selected city is affected.';
    // the server ignores the search box, so say so rather than let a search look like a selection
    const ignored = search && activeTab === 'institutions' ? ' The search box does NOT limit this.' : '';
    const count = ignored ? 'every record' : `ALL (${recordCount}) records`;
    if (!window.confirm(`⚠️ WARNING: Are you sure you want to delete ${count} in ${tabName}?${scope}${ignored} This cannot be undone.`)) return;

    try {
      const res = await bulkApi.deleteBatch(activeTab, null, true, selectedCity || null);
      setDataList([]);
      setSelectedIds([]);
      setToast({ message: `Successfully deleted all ${res.deleted || recordCount} records in ${tabName}`, type: 'success' });
      fetchData();
    } catch (err) {
      console.error(err);
      setToast({ message: apiErrorMessage(err, 'Delete all failed'), type: 'error' });
    }
  };

  const handleDeduplicate = async () => {
    setDeduping(true);
    try {
      const res = await bulkApi.deduplicate();
      setToast({
        message: res.message || `Deduplication complete. ${res.total_cleaned} duplicates merged and removed.`,
        type: res.total_cleaned > 0 ? 'success' : 'info'
      });
      fetchData();
    } catch (err) {
      console.error(err);
      setToast({ message: apiErrorMessage(err, 'Deduplication failed'), type: 'error' });
    } finally {
      setDeduping(false);
    }
  };

  const handleReport = (report, title) => setImportReport({ report, title });

  const isDataTab = activeTab !== 'users';
  const canImport = isEditor && isDataTab;

  return (
    <div className="max-w-screen-2xl mx-auto px-6 py-8">
      {/* Header Banner */}
      <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4 mb-8 bg-surface-container-lowest p-6 rounded-2xl border border-outline-variant/30 shadow-sm">
        <div>
          <h1 className="font-headline text-3xl font-bold text-on-surface flex items-center gap-3">
            <img src="/logo.jpg" alt="ODAIHUB Logo" className="w-9 h-9 rounded-full object-cover shadow-sm border border-outline-variant/30" />
            ODAIHUB Management Console
          </h1>
          <p className="font-body text-sm text-on-surface-variant mt-1">
            Manual data entry & management hierarchy (State → District → Type → Institution → Course → Branch → Year).
          </p>
        </div>

        {/* Role Gated Actions */}
        {isDataTab && (
          <div className="action-grid flex items-center gap-3 flex-wrap">
            {canImport && (
              <BatchImportMenu
                onReport={handleReport}
                onDone={fetchData}
                setToast={setToast}
                defaultCategory={activeTab === 'cities' ? 'cities' : activeTab === 'types' ? 'types' : ['states', 'institutions', 'courses', 'branches', 'years', 'syllabus'].includes(activeTab) ? activeTab : 'institutions'}
              />
            )}

            {isSiteEditor && (
              <button
                type="button"
                disabled={deduping}
                onClick={handleDeduplicate}
                title="Scan and merge duplicate records in one click"
                className="bg-surface-container-high hover:bg-surface-container-highest text-on-surface-variant font-label text-sm font-semibold px-4 py-2.5 rounded-xl transition-colors flex items-center gap-2 disabled:opacity-60"
              >
                <span className={`material-symbols-outlined text-lg ${deduping ? 'animate-spin' : 'text-primary'}`}>
                  {deduping ? 'progress_activity' : 'auto_fix_high'}
                </span>
                {deduping ? 'Cleaning...' : 'Clean Duplicates'}
              </button>
            )}

            {isAdmin && dataList.length > 0 && (
              <button
                type="button"
                onClick={handleDeleteAll}
                title={`Delete all records in ${activeTab}`}
                className="border border-error/40 hover:bg-error/10 text-error font-label text-sm font-semibold px-4 py-2.5 rounded-xl transition-colors flex items-center gap-1.5"
              >
                <span className="material-symbols-outlined text-lg">delete_forever</span>
                Delete All
              </button>
            )}

            {isEditor ? (
              <button
                onClick={handleCreateNew}
                className="bg-primary hover:bg-primary-container text-on-primary font-label text-sm font-semibold px-5 py-2.5 rounded-xl transition-all shadow-sm flex items-center gap-2"
              >
                <span className="material-symbols-outlined text-lg">add</span>
                Add New Record
              </button>
            ) : (
              <div className="bg-amber-500/15 text-amber-700 font-label text-xs font-semibold px-4 py-2 rounded-xl border border-amber-500/30">
                Read-Only Viewer Mode (Login as Admin/Editor to mutate)
              </div>
            )}
          </div>
        )}
      </div>

      {/* City Filter Dropdown */}
      {['institutions'].includes(activeTab) && cities.length > 0 && (
        <div className="mb-6">
          <label className="block text-sm font-label font-bold text-on-surface mb-2">Filter by City</label>
          <select
            value={selectedCity}
            onChange={(e) => setSelectedCity(e.target.value)}
            className="w-full max-w-xs bg-surface text-on-surface border border-outline rounded-xl px-4 py-3 focus:outline-none focus:ring-2 focus:ring-primary focus:border-transparent transition-all"
          >
            <option value="">All Cities</option>
            {cities.map((city) => (
              <option key={city.id} value={city.id}>{city.name}</option>
            ))}
          </select>
        </div>
      )}

      {activeTab === 'institutions' && (
        <div className="mb-6">
          <label htmlFor="college-search" className="block text-sm font-label font-bold text-on-surface mb-2">Find a college</label>
          <input
            id="college-search"
            type="search"
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            placeholder="Name or #number..."
            className="w-full max-w-md bg-surface text-on-surface border border-outline rounded-xl px-4 py-3 focus:outline-none focus:ring-2 focus:ring-primary"
          />
        </div>
      )}

      {/* Tabs */}
      <div className="swipe-row flex overflow-x-auto border-b border-outline-variant/30 mb-6 gap-2 pb-2">
        {allTabs.map((tab) => (
          <button
            key={tab.id}
            onClick={() => handleTabChange(tab.id)}
            className={`font-label text-sm font-bold px-4 py-2.5 rounded-xl transition-all flex items-center gap-2 whitespace-nowrap ${
              activeTab === tab.id
                ? 'bg-primary text-on-primary shadow-sm'
                : 'text-on-surface-variant hover:bg-surface-container-high'
            }`}
          >
            <span className="material-symbols-outlined text-lg">{tab.icon}</span>
            {tab.label}
          </button>
        ))}
      </div>

      {/* CSV import / validation result */}
      {importReport && (
        <ImportReport report={importReport.report} title={importReport.title} onClose={() => setImportReport(null)} />
      )}

      {/* Full One-Click Batch Actions Bar */}
      {isDataTab && selectedIds.length > 0 && (
        <div className="bg-primary/10 border border-primary/30 rounded-2xl p-4 mb-6 flex flex-col sm:flex-row items-center justify-between gap-3 shadow-sm animate-in fade-in">
          <div className="flex items-center gap-2.5">
            <span className="material-symbols-outlined text-primary text-2xl">check_box</span>
            <div>
              <span className="font-label font-bold text-on-surface text-sm">
                {selectedIds.length} of {dataList.length} records on this page selected
              </span>
              <p className="font-body text-xs text-on-surface-variant">
                Perform one-click batch removal on all selected items.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 w-full sm:w-auto justify-end">
            <button
              type="button"
              onClick={() => setSelectedIds([])}
              className="px-3.5 py-2 text-xs font-semibold rounded-xl text-on-surface-variant hover:bg-surface-container-high transition-colors"
            >
              Deselect All
            </button>
            <button
              type="button"
              onClick={handleBatchDelete}
              className="bg-error hover:bg-error/90 text-on-error font-label text-xs font-bold px-4 py-2 rounded-xl transition-all shadow-sm flex items-center gap-1.5"
            >
              <span className="material-symbols-outlined text-base">delete_sweep</span>
              Delete Selected ({selectedIds.length})
            </button>
          </div>
        </div>
      )}

      {activeTab === 'users' ? (
        <UsersSection />
      ) : activeTab === 'syllabus' ? (
        <div className="bg-surface-container-lowest border border-outline-variant/30 rounded-2xl overflow-hidden shadow-sm">
          {loading ? (
            <div className="p-12 text-center text-primary">
              <span className="material-symbols-outlined animate-spin text-3xl">progress_activity</span>
            </div>
          ) : dataList.length === 0 ? (
            <EmptyState
              title="No syllabus uploaded yet"
              description="Choose the college, course, branch and academic year, then upload the syllabus PDF."
              actionText={isEditor ? 'Upload first syllabus' : null}
              onAction={handleCreateNew}
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="bg-surface-container-low/60 border-b border-outline-variant/30 text-on-surface-variant font-label text-xs uppercase tracking-wider">
                    {isAdmin && (
                      <th className="p-4 w-12 text-center">
                        <input
                          type="checkbox"
                          aria-label="Select all syllabus records"
                          checked={dataList.length > 0 && selectedIds.length === dataList.length}
                          onChange={toggleSelectAll}
                          className="w-4 h-4 rounded text-primary focus:ring-primary cursor-pointer align-middle"
                        />
                      </th>
                    )}
                    <th className="p-4">College</th>
                    <th className="p-4">Course</th>
                    <th className="p-4">Branch</th>
                    <th className="p-4">Year</th>
                    <th className="p-4">Syllabus</th>
                    <th className="p-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-outline-variant/20 font-body text-sm">
                  {dataList.map((s) => (
                    <tr
                      key={s.id}
                      className={`hover:bg-surface-container-low/50 transition-colors ${selectedIds.includes(s.id) ? 'bg-primary/5' : ''}`}
                    >
                      {isAdmin && (
                        <td className="p-4 text-center">
                          <input
                            type="checkbox"
                            aria-label={`Select ${s.title}`}
                            checked={selectedIds.includes(s.id)}
                            onChange={() => toggleSelectItem(s.id)}
                            className="w-4 h-4 rounded text-primary focus:ring-primary cursor-pointer align-middle"
                          />
                        </td>
                      )}
                      <td className="p-4 font-semibold text-on-surface">{s.institution_name}</td>
                      <td className="p-4 text-on-surface-variant">{s.course_name}</td>
                      <td className="p-4 text-on-surface-variant">{s.branch_name}</td>
                      <td className="p-4 text-on-surface-variant">{s.year_label}</td>
                      <td className="p-4">
                        <div className="font-semibold text-on-surface">{s.title}</div>
                        {s.file_url ? (
                          <a href={s.file_url} target="_blank" rel="noreferrer" className="text-primary text-xs font-bold inline-flex items-center gap-1 hover:underline">
                            <span className="material-symbols-outlined text-base">picture_as_pdf</span>
                            Open PDF
                          </a>
                        ) : (
                          <span className="text-xs text-on-surface-variant">{s.has_text ? 'Text only' : 'No file'}</span>
                        )}
                      </td>
                      <td className="p-4 text-right">
                        {isAdmin && (
                          <button
                            onClick={() => handleDelete(s.id)}
                            className="p-1.5 rounded-lg text-on-surface-variant hover:text-error hover:bg-error/10 transition-colors"
                            title="Delete"
                          >
                            <span className="material-symbols-outlined text-lg">delete</span>
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      ) : (
        <div className="bg-surface-container-lowest border border-outline-variant/30 rounded-2xl overflow-hidden shadow-sm">
          {loading ? (
            <div className="p-12 text-center text-primary">
              <span className="material-symbols-outlined animate-spin text-3xl">progress_activity</span>
            </div>
          ) : dataList.length === 0 ? (
            <EmptyState
              title={search && activeTab === 'institutions' ? 'No college matches your search' : `No ${activeTab} records`}
              description="The database starts completely empty with zero seed data as required. Add your first record to begin populating."
              actionText={isEditor ? `Add First ${allTabs.find((t) => t.id === activeTab)?.label || 'record'}` : null}
              onAction={handleCreateNew}
            />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="bg-surface-container-low/60 border-b border-outline-variant/30 text-on-surface-variant font-label text-xs uppercase tracking-wider">
                    {isAdmin && (
                      <th className="p-4 w-12 text-center">
                        <input
                          type="checkbox"
                          aria-label="Select all records"
                          checked={dataList.length > 0 && selectedIds.length === dataList.length}
                          onChange={toggleSelectAll}
                          className="w-4 h-4 rounded text-primary focus:ring-primary cursor-pointer align-middle"
                        />
                      </th>
                    )}
                    <th className="p-4 w-16">#</th>
                    <th className="p-4">Name / Title</th>
                    {columns.map(([label]) => <th key={label} className="p-4">{label}</th>)}
                    {activeTab === 'years' && <th className="p-4">Seats / Strength</th>}
                    <th className="p-4 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-outline-variant/20 font-body text-sm">
                  {dataList.map((item, index) => (
                    <tr
                      key={item.id}
                      className={`hover:bg-surface-container-low/50 transition-colors ${selectedIds.includes(item.id) ? 'bg-primary/5' : ''}`}
                    >
                      {isAdmin && (
                        <td className="p-4 text-center">
                          <input
                            type="checkbox"
                            aria-label={`Select ${item.name || item.id}`}
                            checked={selectedIds.includes(item.id)}
                            onChange={() => toggleSelectItem(item.id)}
                            className="w-4 h-4 rounded text-primary focus:ring-primary cursor-pointer align-middle"
                          />
                        </td>
                      )}
                      <td className="p-4 font-mono text-xs font-semibold text-on-surface-variant">{firstNumber + index + 1}</td>
                      <td className="p-4 font-semibold text-on-surface">
                        {item.name || item.year_label || item.title}
                      </td>
                      {columns.map(([label, value]) => (
                        <td key={label} className="p-4 text-on-surface-variant">{value(item) || '-'}</td>
                      ))}
                      {activeTab === 'years' && (
                        <td className="p-4 font-label text-xs">
                          <span className="text-primary font-bold">{item.total_seats}</span> Seats /{' '}
                          <span className="text-amber-600 font-bold">{item.student_strength}</span> Enrolled
                        </td>
                      )}
                      <td className="p-4 text-right space-x-2">
                        {isEditor && (
                          <button
                            onClick={() => handleEdit(item)}
                            className="p-1.5 rounded-lg text-on-surface-variant hover:text-primary hover:bg-surface-container-high transition-colors"
                            title="Edit"
                          >
                            <span className="material-symbols-outlined text-lg">edit</span>
                          </button>
                        )}
                        {isAdmin && (
                          <button
                            onClick={() => handleDelete(item.id)}
                            className="p-1.5 rounded-lg text-on-surface-variant hover:text-error hover:bg-error/10 transition-colors"
                            title="Delete"
                          >
                            <span className="material-symbols-outlined text-lg">delete</span>
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {PAGED[activeTab] && total > 0 && (
        <div className="flex flex-wrap items-center justify-between gap-3 mt-4 text-sm text-on-surface-variant">
          <span>
            {(firstNumber + 1).toLocaleString()}-{(firstNumber + dataList.length).toLocaleString()} of {total.toLocaleString()}
          </span>
          {pageCount > 1 && (
            <div className="flex items-center gap-2">
              {[['First', 0], ['Previous', page - 1], ['Next', page + 1], ['Last', pageCount - 1]].map(([label, to]) => (
                <button
                  key={label}
                  type="button"
                  disabled={loading || to < 0 || to >= pageCount || to === page}
                  onClick={() => setPage(to)}
                  className="px-3.5 py-2 rounded-xl border border-outline-variant/40 font-label text-xs font-bold hover:bg-surface-container-high disabled:opacity-40"
                >
                  {label}
                </button>
              ))}
              <span className="font-label text-xs">Page {page + 1} of {pageCount.toLocaleString()}</span>
            </div>
          )}
        </div>
      )}

      {/* Modals */}
      {modalOpen && (
        <HierarchyFormModal
          isOpen={modalOpen}
          onClose={() => setModalOpen(false)}
          entityType={modalType}
          initialData={selectedItem}
          onSuccess={() => {
            setToast({ message: 'Record saved successfully', type: 'success' });
            fetchData();
          }}
        />
      )}

      {syllabusModalOpen && (
        <SyllabusUploadModal
          isOpen={syllabusModalOpen}
          onClose={() => setSyllabusModalOpen(false)}
          onSuccess={() => {
            setToast({ message: 'Syllabus uploaded successfully', type: 'success' });
            fetchData();
          }}
        />
      )}

      {toast && <Toast message={toast.message} type={toast.type} onClose={() => setToast(null)} duration={toast.type === 'error' || toast.type === 'warning' ? 9000 : 4000} />}
    </div>
  );
};

export default ManagementConsole;
