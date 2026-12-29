import React, { useState, useEffect, useMemo } from 'react';
import { useSearchParams } from 'react-router-dom';
import { institutionApi } from '../api/institutionApi';
import InstitutionCard from '../components/institutions/InstitutionCard';
import EmptyState from '../components/common/EmptyState';
import { postPage } from '../api/paging';

const PAGE_SIZE = 60;

const SORT_OPTIONS = [
  { value: 'name_asc', label: 'Name (A to Z)' },
  { value: 'name_desc', label: 'Name (Z to A)' },
  { value: 'newest', label: 'Recently added' },
  { value: 'oldest', label: 'Oldest first' },
];

const selectCls =
  'w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-3 py-2.5 text-sm text-on-surface focus:outline-none focus:ring-2 focus:ring-primary';

const Field = ({ label, children }) => (
  <div>
    <label className="block text-xs font-label font-bold uppercase tracking-wider text-on-surface-variant mb-1">{label}</label>
    {children}
  </div>
);

const SearchResultsPage = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const [institutions, setInstitutions] = useState([]);
  const [total, setTotal] = useState(0);
  const [loadingMore, setLoadingMore] = useState(false);
  const [options, setOptions] = useState({ total: 0, states: [], districts: [], types: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  // URL is the single source of truth, so filtered views can be bookmarked / shared
  const query = searchParams.get('q') || '';
  // filters are kept by NAME so a name that exists twice in the console is still one choice
  const stateName = searchParams.get('state') || '';
  const districtName = searchParams.get('city') || '';
  const typeName = searchParams.get('type') || '';
  const sort = searchParams.get('sort') || 'name_asc';

  const [searchText, setSearchText] = useState(query);
  useEffect(() => setSearchText(query), [query]);

  const setParams = (changes) => {
    const next = new URLSearchParams(searchParams);
    Object.entries(changes).forEach(([k, v]) => {
      if (v === '' || v == null) next.delete(k);
      else next.set(k, v);
    });
    setSearchParams(next, { replace: true });
  };

  // debounce typing in the search box
  useEffect(() => {
    if (searchText === query) return undefined;
    const t = setTimeout(() => setParams({ q: searchText.trim() }), 350);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchText]);

  useEffect(() => {
    institutionApi.getFilterOptions().then(setOptions).catch((err) => console.error('Could not load filter options', err));
  }, []);

  const searchBody = () => ({
    query: query || null,
    state_name: stateName || null,
    district_name: districtName || null,
    type_name: typeName || null,
    sort,
  });

  const loadMore = async () => {
    setLoadingMore(true);
    try {
      const found = await postPage('/institutions/search', searchBody(), { skip: institutions.length, limit: PAGE_SIZE });
      // a filter changed while this was loading: the ids would not follow on
      setInstitutions((prev) => [...prev, ...found.items.filter((i) => !prev.some((p) => p.id === i.id))]);
    } catch (err) {
      console.error(err);
      setError('Could not load more institutions. Please try again.');
    } finally {
      setLoadingMore(false);
    }
  };

  useEffect(() => {
    let cancelled = false;
    const run = async () => {
      setLoading(true);
      setError(null);
      try {
        const found = await postPage('/institutions/search', searchBody(), { limit: PAGE_SIZE });
        if (!cancelled) {
          setInstitutions(found.items);
          setTotal(found.total);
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
  }, [query, stateName, districtName, typeName, sort]);

  const visibleDistricts = useMemo(
    () => (stateName
      ? options.districts.filter((d) => d.state_keys.includes(stateName.trim().toLowerCase()))
      : options.districts),
    [options.districts, stateName]
  );

  const activeFilters = [
    query && { key: 'q', label: `Search: "${query}"` },
    stateName && { key: 'state', label: `State: ${stateName}` },
    districtName && { key: 'city', label: `City: ${districtName}` },
    typeName && { key: 'type', label: `Type: ${typeName}` },
  ].filter(Boolean);

  const clearAll = () => {
    setSearchText('');
    setSearchParams(new URLSearchParams(), { replace: true });
  };

  const withCount = (item) => `${item.name} (${item.count})`;

  return (
    <div className="max-w-screen-xl mx-auto px-6 py-10">
      <div className="mb-8 text-center max-w-2xl mx-auto">
        <h1 className="font-headline text-3xl font-bold text-on-surface mb-2">Institution Search Index</h1>
        <p className="text-sm text-on-surface-variant">
          Search by name, address, city or institution ID (for example <code>#12</code>), and narrow down with the filters.
        </p>
      </div>

      {/* Search + filters */}
      <div className="bg-surface-container-lowest border border-outline-variant/30 rounded-2xl p-5 shadow-sm mb-6">
        <div className="relative mb-4">
          <span className="material-symbols-outlined absolute left-4 top-1/2 -translate-y-1/2 text-on-surface-variant">search</span>
          <input
            type="search"
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
            placeholder="Search institutions..."
            className="w-full bg-surface border border-outline-variant/40 rounded-xl pl-12 pr-4 py-3 text-base text-on-surface focus:outline-none focus:ring-2 focus:ring-primary"
          />
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          <Field label="State">
            <select
              value={stateName}
              onChange={(e) => setParams({ state: e.target.value, city: '' })}
              className={selectCls}
            >
              <option value="">All states</option>
              {options.states.map((s) => (
                <option key={s.name} value={s.name}>{withCount(s)}</option>
              ))}
            </select>
          </Field>

          <Field label="City / District">
            <select value={districtName} onChange={(e) => setParams({ city: e.target.value })} className={selectCls}>
              <option value="">All cities</option>
              {visibleDistricts.map((d) => (
                <option key={d.name} value={d.name}>{withCount(d)}</option>
              ))}
            </select>
          </Field>

          <Field label="Institution type">
            <select value={typeName} onChange={(e) => setParams({ type: e.target.value })} className={selectCls}>
              <option value="">All types</option>
              {options.types.map((t) => (
                <option key={t.name} value={t.name}>{withCount(t)}</option>
              ))}
            </select>
          </Field>

          <Field label="Sort by">
            <select value={sort} onChange={(e) => setParams({ sort: e.target.value === 'name_asc' ? '' : e.target.value })} className={selectCls}>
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
                onClick={() => setParams({ [f.key]: '', ...(f.key === 'state' ? { city: '' } : {}) })}
                className="inline-flex items-center gap-1 bg-primary/10 text-primary text-xs font-bold px-3 py-1.5 rounded-full hover:bg-primary/20"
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

      {/* Results header */}
      <div className="flex justify-between items-center mb-6 pb-4 border-b border-outline-variant/20">
        <span className="font-label text-sm text-on-surface-variant font-semibold">
          {loading
            ? 'Searching...'
            : `Showing ${institutions.length.toLocaleString()} of ${total.toLocaleString()} institution entries`}
        </span>
      </div>

      {error ? (
        <div className="p-4 rounded-xl bg-error/10 text-error text-sm">{error}</div>
      ) : loading ? (
        <div className="flex justify-center items-center min-h-[40vh]">
          <span className="material-symbols-outlined animate-spin text-primary text-4xl">progress_activity</span>
        </div>
      ) : institutions.length === 0 ? (
        <EmptyState
          title="No Institutions Found"
          description="No institution matches your search and filters. Try removing a filter or using different keywords."
          icon="search_off"
          actionText={activeFilters.length ? 'Clear all filters' : null}
          onAction={clearAll}
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {institutions.map((inst) => (
            <InstitutionCard key={inst.id} institution={inst} />
          ))}
        </div>
      )}

      {!loading && !error && institutions.length < total && (
        <div className="flex justify-center mt-8">
          <button
            type="button"
            onClick={loadMore}
            disabled={loadingMore}
            className="bg-primary text-on-primary font-label text-sm font-semibold px-6 py-3 rounded-xl disabled:opacity-60"
          >
            {loadingMore ? 'Loading...' : 'Load more'}
          </button>
        </div>
      )}
    </div>
  );
};

export default SearchResultsPage;
