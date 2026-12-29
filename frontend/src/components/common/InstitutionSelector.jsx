import React, { useState, useEffect, useRef } from 'react';
import { institutionApi } from '../../api/institutionApi';

/**
 * Lightweight searchable picker for selecting any institution across a 70k+ directory
 * without mounting thousands of <option> elements.
 */
const InstitutionSelector = ({
  value,
  onChange,
  placeholder = 'Search institution by name, AISHE code, or city...',
  required = false,
  className = '',
  preferWithCourses = false,
  allowClear = false,
  clearLabel = 'Clear selection',
}) => {
  const [query, setQuery] = useState('');
  const [options, setOptions] = useState([]);
  const [selectedObj, setSelectedObj] = useState(null);
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const wrapperRef = useRef(null);

  // Load initial shortlist + resolve pre-selected ID if edited
  useEffect(() => {
    let cancelled = false;
    const params = preferWithCourses ? { has_courses: true, limit: 60 } : { limit: 60 };
    institutionApi
      .getInstitutions(params)
      .then(async (list) => {
        if (cancelled) return;
        let items = list || [];
        if (items.length === 0 && preferWithCourses) {
          items = (await institutionApi.getInstitutions({ limit: 60 })) || [];
        }
        setOptions(items);
        if (value) {
          const match = items.find((i) => String(i.id) === String(value));
          if (match) setSelectedObj(match);
        }
      })
      .catch(() => {});
    return () => { cancelled = true; };
  }, [preferWithCourses, value]);

  // If value points to an ID outside the initial shortlist, resolve its details
  useEffect(() => {
    if (!value) {
      setSelectedObj(null);
      return undefined;
    }
    const local = options.find((i) => String(i.id) === String(value));
    if (local) {
      setSelectedObj(local);
      return undefined;
    }
    let cancelled = false;
    institutionApi
      .getInstitutionDetail(value)
      .then((detail) => {
        if (!cancelled && detail) {
          setSelectedObj({
            id: detail.id,
            name: detail.name,
            aishe_code: detail.aishe_code,
            district: detail.district_name
              ? { name: detail.district_name, state: detail.state_name ? { name: detail.state_name } : null }
              : null,
          });
        }
      })
      .catch(() => {});
    return () => { cancelled = true; };
  }, [value, options]);

  // Debounced server search when dropdown is open and user types
  useEffect(() => {
    if (!open) return undefined;
    const trimmed = query.trim();
    const timer = setTimeout(async () => {
      setLoading(true);
      try {
        const res = trimmed
          ? await institutionApi.searchInstitutionsPaged({ query: trimmed }, 0, 40)
          : { items: await institutionApi.getInstitutions(preferWithCourses && !trimmed ? { has_courses: true, limit: 40 } : { limit: 40 }) };
        let items = res.items || [];
        if (!trimmed && items.length === 0) {
          items = await institutionApi.getInstitutions({ limit: 40 });
        }
        setOptions(items);
      } catch (err) {
        console.error('Institution lookup failed:', err);
      } finally {
        setLoading(false);
      }
    }, 250);
    return () => clearTimeout(timer);
  }, [query, open, preferWithCourses]);

  // Close on outside click
  useEffect(() => {
    const onDocClick = (e) => {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, []);

  const handleSelect = (inst) => {
    setSelectedObj(inst);
    setOpen(false);
    setQuery('');
    onChange(inst ? inst.id : '', inst || null);
  };

  return (
    <div ref={wrapperRef} className={`relative ${className}`}>
      {required && (
        <input
          tabIndex={-1}
          autoComplete="off"
          value={value ? String(value) : ''}
          onChange={() => {}}
          required
          className="sr-only"
          aria-hidden="true"
        />
      )}

      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        className="w-full text-left bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm text-on-surface flex items-center justify-between gap-2 focus:outline-none focus:ring-2 focus:ring-primary"
      >
        <span className="truncate">
          {selectedObj
            ? `${selectedObj.name}${selectedObj.district?.name ? ` (${selectedObj.district.name})` : ''}`
            : placeholder}
        </span>
        <span className="material-symbols-outlined text-lg text-on-surface-variant shrink-0">
          {open ? 'expand_less' : 'expand_more'}
        </span>
      </button>

      {open && (
        <div className="absolute z-40 mt-1.5 w-full min-w-[280px] bg-surface-container-lowest border border-outline-variant/50 rounded-2xl shadow-curator-lg overflow-hidden animate-scale-in">
          <div className="p-2.5 border-b border-outline-variant/25 bg-surface-container-low/60">
            <div className="relative">
              <span className="material-symbols-outlined text-base text-on-surface-variant absolute left-3 top-1/2 -translate-y-1/2">
                search
              </span>
              <input
                type="search"
                autoFocus
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Type institution name, city, or AISHE code..."
                className="w-full bg-surface border border-outline-variant/40 rounded-xl pl-9 pr-3 py-2 text-xs text-on-surface focus:outline-none focus:ring-2 focus:ring-primary"
              />
            </div>
          </div>

          <div className="max-h-60 overflow-y-auto divide-y divide-outline-variant/15">
            {allowClear && value && (
              <button
                type="button"
                onClick={() => handleSelect(null)}
                className="w-full text-left px-3.5 py-2 text-xs font-semibold text-primary hover:bg-surface-container-low transition-colors"
              >
                {clearLabel}
              </button>
            )}
            {loading ? (
              <div className="p-4 text-center text-xs text-on-surface-variant">Searching directory...</div>
            ) : options.length === 0 ? (
              <div className="p-4 text-center text-xs text-on-surface-variant">
                No matching institutions found. Try another keyword.
              </div>
            ) : (
              options.map((inst) => {
                const isSelected = String(inst.id) === String(value);
                const loc = [inst.district?.name, inst.district?.state?.name].filter(Boolean).join(', ');
                return (
                  <button
                    key={inst.id}
                    type="button"
                    onClick={() => handleSelect(inst)}
                    className={`w-full text-left px-3.5 py-2.5 text-xs hover:bg-surface-container-low transition-colors flex flex-col gap-0.5 ${
                      isSelected ? 'bg-primary/10 text-primary' : 'text-on-surface'
                    }`}
                  >
                    <div className="font-semibold truncate">{inst.name}</div>
                    {(loc || inst.aishe_code) && (
                      <div className="text-[11px] text-on-surface-variant flex items-center justify-between gap-2">
                        <span className="truncate">{loc}</span>
                        {inst.aishe_code && <span className="font-mono shrink-0">{inst.aishe_code}</span>}
                      </div>
                    )}
                  </button>
                );
              })
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default InstitutionSelector;
