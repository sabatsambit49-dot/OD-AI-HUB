import React, { useState, useEffect } from 'react';
import { institutionApi } from '../../api/institutionApi';
import { getPage } from '../../api/paging';
import { collegeLabel } from '../../utils/collegeLabel';

const inputCls =
  'w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm text-on-surface';
const SHOWN = 50;

// There are too many colleges for one dropdown: type part of the name, then choose.
const CollegePicker = ({ value, onChange, required = false, placeholder = 'Select college...' }) => {
  const [text, setText] = useState('');
  const [matches, setMatches] = useState([]);
  const [total, setTotal] = useState(0);
  const [chosen, setChosen] = useState(null);

  useEffect(() => {
    let cancelled = false;
    const timer = setTimeout(() => {
      getPage('/institutions', { q: text.trim() || undefined, limit: SHOWN })
        .then((page) => {
          if (cancelled) return;
          setMatches(page.items);
          setTotal(page.total);
        })
        .catch((err) => console.error('Could not load colleges', err));
    }, 300);
    return () => { cancelled = true; clearTimeout(timer); };
  }, [text]);

  // keep the current choice in the list even when it is not among the matches
  useEffect(() => {
    if (!value || chosen?.id === Number(value)) return;
    institutionApi.getInstitutionDetail(value)
      .then((d) => setChosen({ id: d.id, name: d.name, address: d.address, district: { name: d.district_name } }))
      .catch((err) => console.error('Could not load the college', err));
  }, [value, chosen]);

  const options = value && chosen?.id === Number(value) && !matches.some((m) => m.id === chosen.id)
    ? [chosen, ...matches]
    : matches;

  const select = (id) => {
    const college = options.find((o) => o.id === Number(id)) || null;
    setChosen(college);
    onChange(college);
  };

  return (
    <div className="space-y-2">
      <input
        type="search"
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => { if (e.key === 'Enter') e.preventDefault(); }}
        placeholder="Type part of the college name..."
        aria-label="Find a college"
        className={inputCls}
      />
      <select required={required} value={value || ''} onChange={(e) => select(e.target.value)} className={inputCls}>
        <option value="">{placeholder}</option>
        {options.map((o) => <option key={o.id} value={o.id}>{collegeLabel(o)}</option>)}
      </select>
      {total > matches.length && (
        <p className="text-xs text-on-surface-variant">
          Showing {matches.length} of {total.toLocaleString()} colleges. Type to narrow down.
        </p>
      )}
    </div>
  );
};

export default CollegePicker;
