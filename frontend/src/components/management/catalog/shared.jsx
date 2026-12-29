import React, { useState, useEffect, useCallback } from 'react';
import { apiErrorMessage } from '../../../api/bulkApi';
import Modal from '../../common/Modal';

export const inputCls =
  'w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-3.5 py-2 text-sm text-on-surface focus:outline-none focus:ring-2 focus:ring-primary disabled:opacity-60';
export const primaryBtn =
  'px-4 py-2 rounded-xl bg-primary text-on-primary font-label text-sm font-bold disabled:opacity-50 inline-flex items-center gap-1.5';
export const linkBtn = 'text-primary text-xs font-label font-bold hover:underline px-1.5';
export const dangerBtn = 'text-error text-xs font-label font-bold hover:underline px-1.5';

export const PAGE_SIZE = 50;

export const Icon = ({ name }) => <span className="material-symbols-outlined text-base">{name}</span>;

/** Loads data whenever `deps` change; stale responses are ignored. */
export const useLoad = (loader, deps, onError) => {
  const [data, setData] = useState(null);
  const [version, setVersion] = useState(0);
  useEffect(() => {
    let cancelled = false;
    loader()
      .then((d) => !cancelled && setData(d))
      .catch((err) => !cancelled && onError?.(apiErrorMessage(err, 'Could not load data')));
    return () => { cancelled = true; };
  }, [...deps, version]);
  const reload = useCallback(() => setVersion((v) => v + 1), []);
  return [data, reload];
};

export const Table = ({ headers, rows, empty }) => (
  <div className="bg-surface-container-lowest border border-outline-variant/30 rounded-2xl shadow-sm overflow-x-auto">
    <table className="w-full text-left text-sm">
      <thead className="bg-surface-container-low/80 font-label text-xs uppercase text-on-surface-variant">
        <tr>{headers.map((h) => <th key={h} className="p-3">{h}</th>)}</tr>
      </thead>
      <tbody className="divide-y divide-outline-variant/15">
        {rows === null ? (
          <tr><td colSpan={headers.length} className="p-6 text-center text-on-surface-variant">Loading…</td></tr>
        ) : rows.length === 0 ? (
          <tr><td colSpan={headers.length} className="p-6 text-center text-on-surface-variant">{empty}</td></tr>
        ) : rows}
      </tbody>
    </table>
  </div>
);

export const Pager = ({ page, total, onChange }) => {
  const pages = Math.max(1, Math.ceil((total || 0) / PAGE_SIZE));
  return (
    <div className="flex items-center justify-between text-xs font-label text-on-surface-variant mt-3">
      <span>{(total || 0).toLocaleString()} record(s)</span>
      {pages > 1 && (
        <span className="flex items-center gap-2">
          <button type="button" disabled={page <= 1} onClick={() => onChange(page - 1)} className="px-3 py-1.5 rounded-lg bg-surface-container-high disabled:opacity-40">Previous</button>
          Page {page} of {pages.toLocaleString()}
          <button type="button" disabled={page >= pages} onClick={() => onChange(page + 1)} className="px-3 py-1.5 rounded-lg bg-surface-container-high disabled:opacity-40">Next</button>
        </span>
      )}
    </div>
  );
};

/** A modal form that shows the server's error message and closes on success. */
export const FormModal = ({ title, onClose, onSubmit, children, submitLabel = 'Save' }) => {
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await onSubmit();
      onClose();
    } catch (err) {
      setError(apiErrorMessage(err, 'Could not save'));
    } finally {
      setBusy(false);
    }
  };
  return (
    <Modal isOpen onClose={onClose} title={title}>
      <form onSubmit={submit} className="space-y-3">
        {error && <div role="alert" className="p-3 rounded-xl bg-error/10 text-error text-sm">{error}</div>}
        {children}
        <div className="flex justify-end gap-3 pt-2">
          <button type="button" onClick={onClose} className="px-4 py-2 rounded-xl bg-surface-container-high text-sm font-label font-semibold">Cancel</button>
          <button type="submit" disabled={busy} className={primaryBtn}>{busy ? 'Working…' : submitLabel}</button>
        </div>
      </form>
    </Modal>
  );
};

export const Field = ({ label, children }) => (
  <label className="block">
    <span className="block text-xs font-label font-semibold text-on-surface mb-1">{label}</span>
    {children}
  </label>
);

export const LEVELS = ['UG', 'PG', 'Diploma', 'Doctoral', 'Integrated / Dual Degree', 'Post Diploma', 'Certificate', 'Other'];
