export const input = 'w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-3 py-2 text-sm';
export const primaryButton = 'bg-primary text-on-primary rounded-xl px-4 py-2 text-sm font-label font-semibold disabled:opacity-50';
export const quietButton = 'bg-surface-container-high text-on-surface-variant rounded-xl px-3 py-1.5 text-xs font-label font-semibold hover:bg-surface-container-highest';
export const card = 'bg-surface-container-lowest border border-outline-variant/30 rounded-2xl p-5 shadow-sm';

export const STATUS_LABELS = {
  todo: 'To do', in_progress: 'In progress', done: 'Done',
  open: 'Open', fixed: 'Fixed', closed: 'Closed', rejected: 'Rejected',
};

export const TONES = {
  low: 'bg-surface-container-high text-on-surface-variant',
  medium: 'bg-amber-100 text-amber-800',
  high: 'bg-orange-200 text-orange-900',
  critical: 'bg-red-200 text-red-900',
};

// The server's own words when it refuses something.
export const reason = (error) => {
  const detail = error.response?.data?.detail;
  if (Array.isArray(detail)) return detail.map((d) => `${d.loc?.slice(-1)[0]}: ${d.msg}`).join('; ');
  return detail || 'Something went wrong. Please try again.';
};

export const formatDate = (value) => (value ? new Date(value).toLocaleDateString() : '');
