import React from 'react';

export const STATUS = {
  idea: ['Idea', 'bg-surface-container-high text-on-surface-variant'],
  draft: ['Draft', 'bg-surface-container-high text-on-surface'],
  review: ['In review', 'bg-amber-100 text-amber-800'],
  changes: ['Changes needed', 'bg-orange-200 text-orange-900'],
  approved: ['Approved', 'bg-emerald-100 text-emerald-800'],
  scheduled: ['Scheduled', 'bg-sky-100 text-sky-800'],
  published: ['Published', 'bg-emerald-600 text-white'],
};

export const Badge = ({ status }) => (
  <span className={`text-xs font-bold px-2 py-0.5 rounded-full whitespace-nowrap ${STATUS[status]?.[1] || ''}`}>
    {STATUS[status]?.[0] || status}
  </span>
);

export const Field = ({ label, children, className = '' }) => (
  <label className={`block ${className}`}>
    <span className="block text-xs font-label font-bold text-on-surface-variant mb-1">{label}</span>
    {children}
  </label>
);

// publishing times are kept as typed, without a time zone
export const when = (value) => (value
  ? new Date(value).toLocaleString([], { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
  : 'No date');

export const ContentRow = ({ item, onOpen }) => (
  <button type="button" onClick={() => onOpen(item.id)}
    className="w-full text-left flex flex-wrap items-center gap-x-3 gap-y-1 py-3 border-b border-outline-variant/20 hover:bg-surface-container-low px-2 rounded-lg">
    <span className="font-semibold text-on-surface flex-1 min-w-[10rem]">{item.title}</span>
    <span className="text-xs text-on-surface-variant">{item.brand_name} · {item.platform} · {item.content_type}</span>
    <span className="text-xs text-on-surface-variant">{when(item.publish_at)}</span>
    <Badge status={item.status} />
  </button>
);
