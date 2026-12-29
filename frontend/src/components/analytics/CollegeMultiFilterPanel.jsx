import React, { useState, useEffect, useMemo } from 'react';
import { institutionApi } from '../../api/institutionApi';
import { hierarchyApi } from '../../api/hierarchyApi';

const LIST_PAGE_SIZE = 40;

const selectCls =
  'w-full bg-surface text-on-surface border border-outline-variant/50 rounded-xl px-3.5 py-2.5 text-sm font-body focus:outline-none focus:ring-2 focus:ring-primary disabled:opacity-55 disabled:cursor-not-allowed';

const CollegeMultiFilterPanel = ({
  selectedColleges,
  onToggleCollege,
  onSelectMany,
  onClearSelection,
}) => {
  const [filterOptions, setFilterOptions] = useState({ states: [], districts: [], total: 0 });
  const [stateName, setStateName] = useState('');
  const [districtName, setDistrictName] = useState('');
  const [onlyWithPrograms, setOnlyWithPrograms] = useState(true);
  const [searchInput, setSearchInput] = useState('');
  const [debouncedQuery, setDebouncedQuery] = useState('');

  const [stateDistricts, setStateDistricts] = useState([]);
  const [districtsLoading, setDistrictsLoading] = useState(false);

  const [colleges, setColleges] = useState([]);
  const [totalMatching, setTotalMatching] = useState(0);
  const [listLoading, setListLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [selectingAll, setSelectingAll] = useState(false);
  const [panelError, setPanelError] = useState(null);

  // Load States/UTs metadata once
  useEffect(() => {
    institutionApi
      .getFilterOptions()
      .then((res) => setFilterOptions(res || { states: [], districts: [], total: 0 }))
      .catch((err) => console.error('Failed to load location filters:', err));
  }, []);

  // Debounce college search input
  useEffect(() => {
    const t = setTimeout(() => setDebouncedQuery(searchInput.trim()), 280);
    return () => clearTimeout(t);
  }, [searchInput]);

  // Partition States (28) & Union Territories (8)
  const { indianStates, unionTerritories } = useMemo(() => {
    const st = [];
    const uts = [];
    (filterOptions.states || []).forEach((s) => {
      if (s.is_union_territory) uts.push(s);
      else st.push(s);
    });
    return { indianStates: st, unionTerritories: uts };
  }, [filterOptions.states]);

  const selectedStateObj = useMemo(
    () => (filterOptions.states || []).find((s) => s.name.trim().toLowerCase() === stateName.trim().toLowerCase()),
    [filterOptions.states, stateName]
  );

  // Dynamic dependent District/City loader when State/UT changes
  useEffect(() => {
    if (!stateName) {
      setStateDistricts([]);
      return undefined;
    }
    let cancelled = false;
    setDistrictsLoading(true);
    const loader = selectedStateObj?.id
      ? hierarchyApi.getDistricts(selectedStateObj.id)
      : hierarchyApi.getDistricts(undefined);

    loader
      .then((rows) => {
        if (cancelled) return;
        const stateKey = stateName.trim().toLowerCase();
        const optionCounts = new Map();
        (filterOptions.districts || []).forEach((d) => {
          const cnt = d.state_counts?.[stateKey] ?? (d.state_keys?.includes(stateKey) ? d.count : 0);
          optionCounts.set(d.name.trim().toLowerCase(), cnt);
        });
        const list = (rows || [])
          .filter((d) => !selectedStateObj?.id || d.state_id === selectedStateObj.id)
          .map((d) => ({
            id: d.id,
            name: d.name.trim(),
            count: optionCounts.get(d.name.trim().toLowerCase()) ?? 0,
          }));
        setStateDistricts(list);
      })
      .catch(() => {
        if (!cancelled) setStateDistricts([]);
      })
      .finally(() => {
        if (!cancelled) setDistrictsLoading(false);
      });

    return () => { cancelled = true; };
  }, [stateName, selectedStateObj, filterOptions.districts]);

  const buildFilterPayload = () => ({
    query: debouncedQuery || null,
    state_name: stateName || null,
    district_name: districtName || null,
    has_programs: onlyWithPrograms ? true : null,
    sort: 'name_asc',
  });

  // Automatically refresh college list whenever location filter or search changes
  useEffect(() => {
    let cancelled = false;
    const loadFirstPage = async () => {
      setListLoading(true);
      setPanelError(null);
      try {
        const res = await institutionApi.searchInstitutionsPaged(
          {
            query: debouncedQuery || null,
            state_name: stateName || null,
            district_name: districtName || null,
            has_programs: onlyWithPrograms ? true : null,
            sort: 'name_asc',
          },
          0,
          LIST_PAGE_SIZE
        );
        if (!cancelled) {
          setColleges(res.items || []);
          setTotalMatching(res.total || 0);
        }
      } catch (err) {
        console.error('Failed to load matching colleges:', err);
        if (!cancelled) setPanelError('Unable to load colleges for the selected filters.');
      } finally {
        if (!cancelled) setListLoading(false);
      }
    };
    loadFirstPage();
    return () => { cancelled = true; };
  }, [debouncedQuery, stateName, districtName, onlyWithPrograms]);

  const handleLoadMore = async () => {
    if (loadingMore || colleges.length >= totalMatching) return;
    setLoadingMore(true);
    try {
      const res = await institutionApi.searchInstitutionsPaged(
        buildFilterPayload(),
        colleges.length,
        LIST_PAGE_SIZE
      );
      setColleges((prev) => {
        const seen = new Set(prev.map((c) => c.id));
        const next = (res.items || []).filter((c) => !seen.has(c.id));
        return [...prev, ...next];
      });
    } catch (err) {
      console.error('Failed to load more colleges:', err);
    } finally {
      setLoadingMore(false);
    }
  };

  const handleSelectAllFiltered = async () => {
    if (totalMatching === 0 || selectingAll) return;
    setSelectingAll(true);
    try {
      if (totalMatching <= colleges.length) {
        onSelectMany(colleges);
      } else {
        const res = await institutionApi.getMatchingIds(buildFilterPayload(), 5000);
        onSelectMany(res.items || []);
      }
    } catch (err) {
      console.error('Select all failed:', err);
    } finally {
      setSelectingAll(false);
    }
  };

  const handleResetFilters = () => {
    setStateName('');
    setDistrictName('');
    setSearchInput('');
  };

  const selectedIdsSet = useMemo(
    () => new Set(selectedColleges.map((c) => c.id)),
    [selectedColleges]
  );

  const hasFilters = Boolean(stateName || districtName || searchInput.trim());

  return (
    <div className="bg-surface-container-lowest border border-outline-variant/35 rounded-2xl p-5 md:p-6 shadow-curator mb-8 space-y-5">
      {/* Filter Controls Row */}
      <div className="grid grid-cols-1 md:grid-cols-12 gap-4 items-end">
        <div className="md:col-span-5">
          <label htmlFor="analytics-college-search" className="block text-xs font-label font-bold uppercase tracking-wider text-on-surface-variant mb-1.5">
            Search College Name
          </label>
          <div className="relative">
            <span className="material-symbols-outlined text-lg text-on-surface-variant absolute left-3.5 top-1/2 -translate-y-1/2">
              search
            </span>
            <input
              id="analytics-college-search"
              type="search"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Search by college name or AISHE/NCVT code..."
              className="w-full bg-surface text-on-surface border border-outline-variant/50 rounded-xl pl-10 pr-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-primary"
            />
          </div>
        </div>

        <div className="md:col-span-3">
          <label htmlFor="analytics-state-filter" className="block text-xs font-label font-bold uppercase tracking-wider text-on-surface-variant mb-1.5">
            State / Union Territory
          </label>
          <select
            id="analytics-state-filter"
            value={stateName}
            onChange={(e) => {
              setStateName(e.target.value);
              setDistrictName('');
            }}
            className={selectCls}
          >
            <option value="">All States & UTs ({filterOptions.states?.length || 0})</option>
            {indianStates.length > 0 && (
              <optgroup label={`States (${indianStates.length})`}>
                {indianStates.map((s) => (
                  <option key={s.name} value={s.name}>
                    {s.name} ({s.count.toLocaleString()})
                  </option>
                ))}
              </optgroup>
            )}
            {unionTerritories.length > 0 && (
              <optgroup label={`Union Territories (${unionTerritories.length})`}>
                {unionTerritories.map((ut) => (
                  <option key={ut.name} value={ut.name}>
                    {ut.name} ({ut.count.toLocaleString()})
                  </option>
                ))}
              </optgroup>
            )}
          </select>
        </div>

        <div className="md:col-span-3">
          <label htmlFor="analytics-district-filter" className="block text-xs font-label font-bold uppercase tracking-wider text-on-surface-variant mb-1.5">
            District / City
          </label>
          <select
            id="analytics-district-filter"
            value={districtName}
            disabled={!stateName || districtsLoading}
            onChange={(e) => setDistrictName(e.target.value)}
            className={selectCls}
          >
            {!stateName ? (
              <option value="">Select a State / UT first</option>
            ) : districtsLoading ? (
              <option value="">Loading districts...</option>
            ) : (
              <>
                <option value="">All Districts ({stateDistricts.length})</option>
                {stateDistricts.map((d) => (
                  <option key={d.id || d.name} value={d.name}>
                    {d.name} ({d.count.toLocaleString()})
                  </option>
                ))}
              </>
            )}
          </select>
        </div>

        <div className="md:col-span-1 flex justify-end">
          <button
            type="button"
            disabled={!hasFilters}
            onClick={handleResetFilters}
            title="Reset search and location filters"
            className="w-full md:w-auto px-3.5 py-2.5 rounded-xl bg-surface-container-high hover:bg-surface-container-highest text-on-surface-variant text-xs font-label font-bold disabled:opacity-45 disabled:cursor-not-allowed transition-colors"
          >
            Reset
          </button>
        </div>
      </div>

      {/* Multi-select Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-outline-variant/25">
        <div className="flex flex-wrap items-center gap-3 text-xs font-label">
          <span className="text-on-surface-variant font-semibold">
            {listLoading
              ? 'Loading matching colleges...'
              : `${totalMatching.toLocaleString()} matching college${totalMatching === 1 ? '' : 's'}`}
            {!listLoading && colleges.length < totalMatching && ` (showing ${colleges.length})`}
          </span>
          <span className="px-2.5 py-1 rounded-full bg-primary/10 text-primary font-bold">
            {selectedColleges.length} Selected
          </span>
          <label className="inline-flex items-center gap-1.5 cursor-pointer text-on-surface-variant hover:text-on-surface font-medium select-none">
            <input
              type="checkbox"
              checked={onlyWithPrograms}
              onChange={(e) => setOnlyWithPrograms(e.target.checked)}
              className="w-3.5 h-3.5 text-primary border-outline rounded focus:ring-primary accent-primary cursor-pointer"
            />
            <span>Colleges with verified courses only</span>
          </label>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={listLoading || totalMatching === 0 || selectingAll}
            onClick={handleSelectAllFiltered}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-primary/10 hover:bg-primary/20 text-primary text-xs font-label font-bold transition-colors disabled:opacity-45 disabled:cursor-not-allowed"
          >
            <span className="material-symbols-outlined text-sm">select_all</span>
            {selectingAll
              ? 'Selecting...'
              : `Select All Filtered (${Math.min(totalMatching, 5000).toLocaleString()})`}
          </button>

          {selectedColleges.length > 0 && (
            <button
              type="button"
              onClick={onClearSelection}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-xl bg-surface-container-high hover:bg-surface-container-highest text-on-surface-variant text-xs font-label font-semibold transition-colors"
            >
              <span className="material-symbols-outlined text-sm">clear_all</span>
              Clear Selection
            </button>
          )}
        </div>
      </div>

      {/* Selected College Chips */}
      {selectedColleges.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          {selectedColleges.slice(0, 10).map((col) => (
            <span
              key={col.id}
              className="inline-flex items-center gap-1.5 bg-primary text-on-primary text-xs font-label font-semibold pl-3 pr-2 py-1 rounded-full shadow-sm"
            >
              <span className="max-w-[210px] truncate">{col.name}</span>
              <button
                type="button"
                onClick={() => onToggleCollege(col)}
                className="hover:bg-white/20 rounded-full p-0.5 transition-colors"
                aria-label={`Remove ${col.name}`}
              >
                <span className="material-symbols-outlined text-sm leading-none">close</span>
              </button>
            </span>
          ))}
          {selectedColleges.length > 10 && (
            <span className="px-3 py-1 rounded-full bg-surface-container-high text-on-surface-variant text-xs font-label font-bold">
              +{(selectedColleges.length - 10).toLocaleString()} more selected
            </span>
          )}
        </div>
      )}

      {/* Dynamic College Multi-Select List */}
      {panelError ? (
        <div className="p-4 rounded-xl bg-error-container text-on-error-container text-xs font-medium">
          {panelError}
        </div>
      ) : listLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 max-h-64 overflow-hidden">
          {[...Array(4)].map((_, i) => (
            <div key={i} className="h-14 rounded-xl skeleton-shimmer border border-outline-variant/20" />
          ))}
        </div>
      ) : colleges.length === 0 ? (
        <div className="p-6 text-center rounded-xl bg-surface-container-low/60 border border-outline-variant/25 text-xs text-on-surface-variant">
          No colleges match your current search or location filter.
        </div>
      ) : (
        <div className="space-y-3">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5 max-h-64 overflow-y-auto pr-1">
            {colleges.map((col) => {
              const checked = selectedIdsSet.has(col.id);
              const loc = [col.district?.name, col.district?.state?.name].filter(Boolean).join(', ');
              return (
                <label
                  key={col.id}
                  className={`flex items-start gap-3 p-3 rounded-xl border cursor-pointer transition-all ${
                    checked
                      ? 'bg-primary/8 border-primary/50 shadow-sm'
                      : 'bg-surface-container-low/40 border-outline-variant/30 hover:bg-surface-container-low'
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => onToggleCollege(col)}
                    className="mt-0.5 w-4 h-4 text-primary border-outline rounded focus:ring-primary accent-primary cursor-pointer"
                  />
                  <div className="flex-1 min-w-0">
                    <div className="font-headline text-sm font-bold text-on-surface truncate">
                      {col.name}
                    </div>
                    <div className="flex items-center justify-between gap-2 mt-0.5 text-[11px] font-label text-on-surface-variant">
                      <span className="truncate">{loc || 'Location unlisted'}</span>
                      {(col.aicte_id || col.aishe_code || col.institution_type?.name) && (
                        <span className="shrink-0 font-mono text-primary/85 font-semibold">
                          {col.aicte_id ? `AICTE ${col.aicte_id}` : col.aishe_code || col.institution_type?.name}
                        </span>
                      )}
                    </div>
                  </div>
                </label>
              );
            })}
          </div>

          {colleges.length < totalMatching && (
            <div className="flex justify-center pt-1">
              <button
                type="button"
                disabled={loadingMore}
                onClick={handleLoadMore}
                className="px-4 py-1.5 rounded-xl bg-surface-container-high hover:bg-surface-container-highest text-on-surface text-xs font-label font-bold transition-colors disabled:opacity-50"
              >
                {loadingMore
                  ? 'Loading more...'
                  : `Load More (${(totalMatching - colleges.length).toLocaleString()} remaining)`}
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default CollegeMultiFilterPanel;
