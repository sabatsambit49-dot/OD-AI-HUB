import React, { useState, useEffect, useMemo } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { institutionApi } from '../api/institutionApi';
import { hierarchyApi } from '../api/hierarchyApi';
import { useAuth } from '../context/AuthContext';
import InstitutionCard from '../components/institutions/InstitutionCard';
import EmptyState from '../components/common/EmptyState';

const SORT_OPTIONS = [
  { value: 'name_asc', label: 'Name (A to Z)' },
  { value: 'name_desc', label: 'Name (Z to A)' },
  { value: 'newest', label: 'Recently added' },
  { value: 'oldest', label: 'Oldest first' },
];

const PAGE_SIZE = 24;

const selectCls =
  'w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-3 py-2.5 text-sm text-on-surface focus:outline-none focus:ring-2 focus:ring-primary disabled:opacity-60 disabled:cursor-not-allowed';

const Field = ({ label, children }) => (
  <div>
    <label className="block text-xs font-label font-bold uppercase tracking-wider text-on-surface-variant mb-1">{label}</label>
    {children}
  </div>
);

const SearchResultsPage = () => {
  const { isAdmin } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const [institutions, setInstitutions] = useState([]);
  const [totalResults, setTotalResults] = useState(0);
  const [options, setOptions] = useState({ total: 0, states: [], districts: [], types: [] });
  const [sourcesStatus, setSourcesStatus] = useState(null);
  const [stateDistricts, setStateDistricts] = useState([]);
  const [districtsLoading, setDistrictsLoading] = useState(false);
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [syncNotice, setSyncNotice] = useState(null);
  const [error, setError] = useState(null);

  // URL is the single source of truth, so filtered views can be bookmarked / shared
  const query = searchParams.get('q') || '';
  const stateName = searchParams.get('state') || '';
  const districtName = searchParams.get('city') || '';
  const typeName = searchParams.get('type') || '';
  const categoryName = searchParams.get('category') || '';
  const sort = searchParams.get('sort') || 'name_asc';
  const page = Math.max(1, parseInt(searchParams.get('page') || '1', 10) || 1);

  const [searchText, setSearchText] = useState(query);
  useEffect(() => setSearchText(query), [query]);

  const setParams = (changes, resetPage = true) => {
    const next = new URLSearchParams(searchParams);
    if (resetPage && !('page' in changes)) {
      next.delete('page');
    }
    Object.entries(changes).forEach(([k, v]) => {
      if (v === '' || v == null || (k === 'page' && Number(v) <= 1)) next.delete(k);
      else next.set(k, String(v));
    });
    setSearchParams(next, { replace: true });
  };

  // Debounce typing in the search box
  useEffect(() => {
    if (searchText === query) return undefined;
    const t = setTimeout(() => setParams({ q: searchText.trim() }), 350);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchText]);

  const loadMetadata = () => {
    institutionApi.getFilterOptions().then(setOptions).catch((err) => console.error('Could not load filter options', err));
    institutionApi.getSourcesStatus().then(setSourcesStatus).catch(() => {});
  };

  useEffect(() => {
    loadMetadata();
  }, []);

  // Partition into 28 States and 8 Union Territories cleanly
  const { indianStates, unionTerritories } = useMemo(() => {
    const st = [];
    const uts = [];
    (options.states || []).forEach((s) => {
      if (s.is_union_territory) uts.push(s);
      else st.push(s);
    });
    return { indianStates: st, unionTerritories: uts };
  }, [options.states]);

  // Dependent District loader: State/UT -> officially recognized districts for that region
  const selectedStateObj = useMemo(
    () => (options.states || []).find((s) => s.name.trim().toLowerCase() === stateName.trim().toLowerCase()),
    [options.states, stateName]
  );

  useEffect(() => {
    if (!stateName) {
      setStateDistricts([]);
      return undefined;
    }
    let cancelled = false;
    setDistrictsLoading(true);
    const loader = selectedStateObj?.id
      ? hierarchyApi.getDistricts(selectedStateObj.id)
      : hierarchyApi.getDistricts();

    loader
      .then((rows) => {
        if (cancelled) return;
        const stateKey = stateName.trim().toLowerCase();
        const optionCounts = new Map();
        (options.districts || []).forEach((d) => {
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
      .catch((err) => {
        console.error('Failed to load districts for state:', err);
        if (!cancelled) setStateDistricts([]);
      })
      .finally(() => {
        if (!cancelled) setDistrictsLoading(false);
      });
    return () => { cancelled = true; };
  }, [stateName, selectedStateObj, options.districts]);

  // Visible institution types filtered optionally by selected major category
  const visibleTypes = useMemo(() => {
    const all = options.types || [];
    if (!categoryName) return all;
    return all.filter((t) => (t.category || '').toLowerCase() === categoryName.trim().toLowerCase());
  }, [options.types, categoryName]);

  // Paginated directory query
  useEffect(() => {
    let cancelled = false;
    const run = async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await institutionApi.searchInstitutionsPaged(
          {
            query: query || null,
            state_name: stateName || null,
            district_name: districtName || null,
            type_name: typeName || null,
            category: categoryName || null,
            sort,
          },
          (page - 1) * PAGE_SIZE,
          PAGE_SIZE
        );
        if (!cancelled) {
          setInstitutions(res.items || []);
          setTotalResults(res.total || 0);
        }
      } catch (err) {
        console.error('Error fetching search results:', err);
        if (!cancelled) setError('Could not load institutions. Please try again.');
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    run();
    return () => { cancelled = true; };
  }, [query, stateName, districtName, typeName, categoryName, sort, page]);

  const handleSyncOfficial = async () => {
    setSyncing(true);
    setSyncNotice(null);
    try {
      const res = await institutionApi.syncOfficialData(true);
      setSyncNotice(`Synced official LGD & AISHE directory: ${res.total_institutions.toLocaleString()} institutions (${res.institutions_inserted} added, ${res.institutions_updated} enriched).`);
      loadMetadata();
    } catch (err) {
      setSyncNotice(`Sync notice: ${err.response?.data?.detail || err.message}`);
    } finally {
      setSyncing(false);
    }
  };

  const activeFilters = [
    query && { key: 'q', label: `Search: "${query}"` },
    stateName && { key: 'state', label: `State / UT: ${stateName}` },
    districtName && { key: 'city', label: `District: ${districtName}` },
    categoryName && { key: 'category', label: `Category: ${categoryName}` },
    typeName && { key: 'type', label: `Type: ${typeName}` },
  ].filter(Boolean);

  const clearAll = () => {
    setSearchText('');
    setSearchParams(new URLSearchParams(), { replace: true });
  };

  const totalPages = Math.max(1, Math.ceil(totalResults / PAGE_SIZE));
  const startIdx = totalResults === 0 ? 0 : (page - 1) * PAGE_SIZE + 1;
  const endIdx = Math.min(page * PAGE_SIZE, totalResults);

  const activeCategories = (sourcesStatus?.categories || []).filter((c) => c.count > 0);

  return (
    <div className="max-w-screen-xl mx-auto px-6 py-10">
      <div className="mb-8 text-center max-w-3xl mx-auto">
        <div className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-primary/10 text-primary text-xs font-label font-bold uppercase tracking-wider mb-3">
          <span className="material-symbols-outlined text-sm">verified</span>
          Verified National Education Directory
        </div>
        <h1 className="font-headline text-3xl md:text-4xl font-bold text-on-surface mb-2">
          Indian Institution Search Index
        </h1>
        <p className="text-sm text-on-surface-variant">
          Search across {sourcesStatus ? `${sourcesStatus.states_count} States, ${sourcesStatus.union_territories_count} Union Territories, ${sourcesStatus.districts_count} official districts, and ${sourcesStatus.institutions_count.toLocaleString()} verified institutions` : 'verified institutions across India'} by name, AISHE code (e.g. <code>U-0356</code>), location, or category.
        </p>
        {isAdmin && (
          <div className="mt-4 flex justify-center">
            <Link
              to="/admin/institutions"
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-primary text-on-primary text-xs font-label font-bold shadow-sm hover:bg-primary/90 transition-colors"
            >
              <span className="material-symbols-outlined text-base">admin_panel_settings</span>
              Manage Institutions (Admin Console)
            </Link>
          </div>
        )}
      </div>

      {/* Category Quick Filter Strip */}
      {activeCategories.length > 0 && (
        <div className="flex flex-wrap justify-center gap-2 mb-6">
          <button
            type="button"
            onClick={() => setParams({ category: '', type: '' })}
            className={`px-4 py-2 rounded-full text-xs font-label font-bold transition-all ${
              !categoryName
                ? 'bg-primary text-on-primary shadow-sm'
                : 'bg-surface-container-low text-on-surface-variant hover:bg-surface-container-high border border-outline-variant/30'
            }`}
          >
            All Categories ({(sourcesStatus?.institutions_count || 0).toLocaleString()})
          </button>
          {activeCategories.map((cat) => (
            <button
              key={cat.name}
              type="button"
              onClick={() => setParams({ category: cat.name, type: '' })}
              className={`px-4 py-2 rounded-full text-xs font-label font-bold transition-all ${
                categoryName.toLowerCase() === cat.name.toLowerCase()
                  ? 'bg-primary text-on-primary shadow-sm'
                  : 'bg-surface-container-low text-on-surface-variant hover:bg-surface-container-high border border-outline-variant/30'
              }`}
            >
              {cat.name} ({cat.count.toLocaleString()})
            </button>
          ))}
        </div>
      )}

      {/* Search + Dependent Dropdown Filters */}
      <div className="bg-surface-container-lowest border border-outline-variant/35 rounded-2xl p-5 shadow-curator mb-6">
        <div className="relative mb-4">
          <span className="material-symbols-outlined absolute left-4 top-1/2 -translate-y-1/2 text-on-surface-variant">search</span>
          <input
            type="search"
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            placeholder="Search by institution name, AISHE code, city, course, or #ID..."
            className="w-full bg-surface border border-outline-variant/40 rounded-xl pl-12 pr-4 py-3 text-base text-on-surface focus:outline-none focus:ring-2 focus:ring-primary"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <Field label={`State / Union Territory (${options.states?.length || 0})`}>
            <select
              aria-label="State / Union Territory"
              value={stateName}
              onChange={(e) => setParams({ state: e.target.value, city: '' })}
              className={selectCls}
            >
              <option value="">All States & UTs ({options.states?.length || 0})</option>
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
          </Field>

          <Field label={stateName ? `District (${stateDistricts.length})` : 'District'}>
            <select
              aria-label="District"
              value={districtName}
              disabled={!stateName || districtsLoading}
              onChange={(e) => setParams({ city: e.target.value })}
              className={selectCls}
            >
              {!stateName ? (
                <option value="">Select a State / UT first</option>
              ) : districtsLoading ? (
                <option value="">Loading districts...</option>
              ) : (
                <>
                  <option value="">All Districts in {stateName} ({stateDistricts.length})</option>
                  {stateDistricts.map((d) => (
                    <option key={d.id || d.name} value={d.name}>
                      {d.name} ({d.count.toLocaleString()})
                    </option>
                  ))}
                </>
              )}
            </select>
          </Field>

          <Field label={`Institution Type (${visibleTypes.length})`}>
            <select
              aria-label="Institution Type"
              value={typeName}
              onChange={(e) => setParams({ type: e.target.value })}
              className={selectCls}
            >
              <option value="">All institution types</option>
              {visibleTypes.map((t) => (
                <option key={t.name} value={t.name}>
                  {t.name} ({t.count.toLocaleString()})
                </option>
              ))}
            </select>
          </Field>

          <Field label="Sort by">
            <select
              aria-label="Sort by"
              value={sort}
              onChange={(e) => setParams({ sort: e.target.value === 'name_asc' ? '' : e.target.value })}
              className={selectCls}
            >
              {SORT_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>{o.label}</option>
              ))}
            </select>
          </Field>
        </div>

        {activeFilters.length > 0 && (
          <div className="mt-4 flex flex-wrap items-center gap-2">
            {activeFilters.map((f) => (
              <button
                key={f.key}
                onClick={() => setParams({ [f.key]: '', ...(f.key === 'state' ? { city: '' } : {}), ...(f.key === 'category' ? { type: '' } : {}) })}
                className="inline-flex items-center gap-1 bg-primary/10 text-primary text-xs font-bold px-3 py-1.5 rounded-full hover:bg-primary/20 transition-colors"
                title="Remove this filter"
              >
                {f.label}
                <span className="material-symbols-outlined text-sm">close</span>
              </button>
            ))}
            <button onClick={clearAll} className="text-xs font-bold text-on-surface-variant underline underline-offset-2 hover:text-primary ml-1">
              Clear all
            </button>
          </div>
        )}
      </div>

      {/* Results Header */}
      <div className="flex flex-wrap justify-between items-center gap-3 mb-6 pb-4 border-b border-outline-variant/20">
        <span className="font-label text-sm text-on-surface-variant font-semibold">
          {loading
            ? 'Searching verified institutions...'
            : totalResults === 0
              ? 'No matching institutions found'
              : `Showing ${startIdx.toLocaleString()}–${endIdx.toLocaleString()} of ${totalResults.toLocaleString()} verified institution entries`}
        </span>

        {totalPages > 1 && !loading && (
          <span className="font-label text-xs text-on-surface-variant font-semibold">
            Page {page} of {totalPages.toLocaleString()}
          </span>
        )}
      </div>

      {error ? (
        <div className="p-5 rounded-2xl bg-error-container text-on-error-container text-sm flex items-center justify-between gap-4">
          <span>{error}</span>
          <button
            type="button"
            onClick={() => setParams({})}
            className="px-4 py-2 rounded-xl bg-error text-on-error text-xs font-bold"
          >
            Retry
          </button>
        </div>
      ) : loading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {[...Array(6)].map((_, i) => (
            <div key={i} className="bg-surface-container-lowest border border-outline-variant/30 rounded-2xl p-6 space-y-4">
              <div className="flex justify-between">
                <div className="h-6 w-24 rounded-full skeleton-shimmer" />
                <div className="h-4 w-16 rounded skeleton-shimmer" />
              </div>
              <div className="h-6 w-3/4 rounded skeleton-shimmer" />
              <div className="h-4 w-1/2 rounded skeleton-shimmer" />
              <div className="pt-4 border-t border-outline-variant/15 flex justify-between">
                <div className="h-4 w-24 rounded skeleton-shimmer" />
                <div className="h-4 w-20 rounded skeleton-shimmer" />
              </div>
            </div>
          ))}
        </div>
      ) : institutions.length === 0 ? (
        <EmptyState
          title="No Institutions Found"
          description={
            districtName
              ? `No recorded institutions match ${districtName}, ${stateName} with the current filters. Try clearing the institution type or search query.`
              : 'No institution matches your search and filters. Try removing a filter or using different keywords.'
          }
          icon="search_off"
          actionText={activeFilters.length ? 'Clear all filters' : null}
          onAction={clearAll}
        />
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {institutions.map((inst, idx) => (
              <div
                key={inst.id}
                className="stagger-item h-full"
                style={{ animationDelay: `${Math.min(idx, 8) * 35}ms` }}
              >
                <InstitutionCard institution={inst} />
              </div>
            ))}
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="mt-10 flex flex-wrap items-center justify-center gap-3">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setParams({ page: 1 }, false)}
                className="px-3.5 py-2 rounded-xl bg-surface-container-low border border-outline-variant/40 text-xs font-label font-bold text-on-surface-variant hover:bg-surface-container-high disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
              >
                First
              </button>
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setParams({ page: page - 1 }, false)}
                className="px-4 py-2 rounded-xl bg-surface-container-low border border-outline-variant/40 text-xs font-label font-bold text-on-surface hover:bg-surface-container-high disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
              >
                Previous
              </button>
              <span className="px-4 py-2 text-sm font-label font-semibold text-on-surface">
                Page {page} of {totalPages.toLocaleString()}
              </span>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setParams({ page: page + 1 }, false)}
                className="px-4 py-2 rounded-xl bg-surface-container-low border border-outline-variant/40 text-xs font-label font-bold text-on-surface hover:bg-surface-container-high disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
              >
                Next
              </button>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setParams({ page: totalPages }, false)}
                className="px-3.5 py-2 rounded-xl bg-surface-container-low border border-outline-variant/40 text-xs font-label font-bold text-on-surface-variant hover:bg-surface-container-high disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
              >
                Last
              </button>
            </div>
          )}
        </>
      )}

      {/* Authoritative Data Sources Notice */}
      {sourcesStatus && (
        <div className="mt-12 bg-surface-container-low/70 border border-outline-variant/35 rounded-2xl p-6">
          <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-4">
            <div>
              <h2 className="font-headline text-lg font-bold text-on-surface">
                Authoritative Government & Regulatory Data Sources
              </h2>
              <p className="text-xs text-on-surface-variant mt-0.5">
                Verified administrative boundaries and higher-education institutions across all 28 States & 8 Union Territories.
              </p>
            </div>
            {isAdmin && (
              <button
                type="button"
                disabled={syncing}
                onClick={handleSyncOfficial}
                className="btn-curator inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-primary text-on-primary text-xs font-label font-bold shadow-sm disabled:opacity-60"
              >
                <span className={`material-symbols-outlined text-base ${syncing ? 'animate-spin' : ''}`}>
                  sync
                </span>
                {syncing ? 'Syncing Official Sources...' : 'Sync Official AISHE & LGD Data'}
              </button>
            )}
          </div>

          {syncNotice && (
            <div className="mb-4 p-3 rounded-xl bg-primary/10 text-primary text-xs font-medium">
              {syncNotice}
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
            {(sourcesStatus.sources || []).map((src) => (
              <a
                key={src.name}
                href={src.url}
                target="_blank"
                rel="noopener noreferrer"
                className="bg-surface-container-lowest rounded-xl p-4 border border-outline-variant/30 hover:border-primary/40 transition-colors block"
              >
                <div className="font-bold text-on-surface mb-1">{src.name}</div>
                <div className="text-primary font-semibold mb-1">{src.authority}</div>
                <div className="text-on-surface-variant leading-relaxed">{src.scope}</div>
              </a>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default SearchResultsPage;
