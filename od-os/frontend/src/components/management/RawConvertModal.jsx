import React, { useEffect, useState } from 'react';
import Modal from '../common/Modal';
import ImportReport from './ImportReport';
import { bulkApi, saveBlob, apiErrorMessage } from '../../api/bulkApi';

const CATEGORIES = [
  { id: 'institutions', label: 'Institutions / colleges list', defaults: ['state', 'district', 'type'] },
  { id: 'states', label: 'States', defaults: [] },
  { id: 'cities', label: 'Cities / districts', defaults: ['state'] },
  { id: 'types', label: 'Institution types', defaults: [] },
  { id: 'courses', label: 'Courses', defaults: ['institution'] },
  { id: 'branches', label: 'Branches', defaults: ['institution', 'course'] },
  { id: 'years', label: 'Academic years / seats', defaults: ['institution', 'course', 'branch'] },
  { id: 'syllabus', label: 'Syllabus entries', defaults: ['institution', 'course', 'branch', 'year'] },
];

const DEFAULT_LABELS = {
  state: 'State',
  district: 'City / District',
  type: 'Institution type',
  institution: 'Institution',
  course: 'Course',
  branch: 'Branch',
  year: 'Year',
};

/**
 * Converts a raw list (e.g. only college names) into the standard template.
 * Shows how many rows would pass validation, lets the user download the standard CSV
 * or import it straight away.
 */
const RawConvertModal = ({ isOpen, onClose, onImported, setToast, defaultCategory = 'institutions' }) => {
  const [category, setCategory] = useState(defaultCategory);
  const [file, setFile] = useState(null);
  const [defaults, setDefaults] = useState({});
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [ai, setAi] = useState({ available: false, model: '', max_rows: 0 });
  const [useAi, setUseAi] = useState(false);

  useEffect(() => {
    if (isOpen) bulkApi.aiStatus().then(setAi).catch(() => setAi({ available: false, model: '', max_rows: 0 }));
  }, [isOpen]);

  const cat = CATEGORIES.find((c) => c.id === category) || CATEGORIES[0];

  const reset = () => {
    setResult(null);
  };

  const handleConvert = async (e) => {
    e.preventDefault();
    if (!file) return;
    setBusy(true);
    setResult(null);
    try {
      const wanted = {};
      cat.defaults.forEach((k) => {
        if (defaults[k]?.trim()) wanted[k] = defaults[k].trim();
      });
      setResult(await bulkApi.convertRaw(file, category, wanted, useAi && ai.available));
    } catch (err) {
      setToast({ message: apiErrorMessage(err, 'Conversion failed'), type: 'error' });
    } finally {
      setBusy(false);
    }
  };

  const standardFile = () => new File([result.csv_text], result.filename, { type: 'text/csv' });

  const handleDownload = () => saveBlob(new Blob([result.csv_text], { type: 'text/csv' }), result.filename);

  const handleImport = async () => {
    setBusy(true);
    try {
      const report = await bulkApi.importCsv(standardFile());
      onImported(report, `Import of ${result.filename}`);
      onClose();
    } catch (err) {
      setToast({ message: apiErrorMessage(err, 'Import failed'), type: 'error' });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="Convert raw data to the standard template" maxWidth="max-w-3xl">
      <form onSubmit={handleConvert} className="space-y-4">
        <p className="text-sm text-on-surface-variant">
          Upload any raw list (for example only a list of colleges), say what kind of data it is, and it is converted to
          the standard CSV. Columns are matched by name; values you enter below fill empty cells in every row.
        </p>

        <div>
          <label className="block text-sm font-label font-semibold text-on-surface mb-1">What does this file contain?</label>
          <select
            value={category}
            onChange={(e) => { setCategory(e.target.value); reset(); }}
            className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
          >
            {CATEGORIES.map((c) => (
              <option key={c.id} value={c.id}>{c.label}</option>
            ))}
          </select>
        </div>

        {cat.defaults.length > 0 && (
          <div>
            <div className="text-sm font-label font-semibold text-on-surface mb-1">
              Fill when the file does not have it <span className="font-normal text-on-surface-variant">(optional)</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {cat.defaults.map((k) => (
                <input
                  key={k}
                  type="text"
                  placeholder={DEFAULT_LABELS[k]}
                  value={defaults[k] || ''}
                  onChange={(e) => { setDefaults({ ...defaults, [k]: e.target.value }); reset(); }}
                  className="bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
                />
              ))}
            </div>
          </div>
        )}

        <div>
          <label className="block text-sm font-label font-semibold text-on-surface mb-1">Raw CSV file</label>
          <input
            type="file"
            accept=".csv,text/csv"
            required
            onChange={(e) => { setFile(e.target.files[0] || null); reset(); }}
            className="w-full text-sm"
          />
        </div>

        <label className={`flex items-start gap-3 p-3 rounded-xl border ${ai.available ? 'border-primary/30 bg-primary/5 cursor-pointer' : 'border-outline-variant/30 opacity-70'}`}>
          <input
            type="checkbox"
            className="mt-1"
            disabled={!ai.available}
            checked={useAi && ai.available}
            onChange={(e) => { setUseAi(e.target.checked); reset(); }}
          />
          <span className="text-sm">
            <span className="font-semibold text-on-surface flex items-center gap-1">
              <span className="material-symbols-outlined text-base text-primary">auto_awesome</span>
              Use Gemini AI to convert
            </span>
            <span className="block text-xs text-on-surface-variant mt-0.5">
              {ai.available
                ? `Handles messy headers and combined cells (e.g. "College, City"). The rows of this file are sent to Google Gemini (${ai.model}); up to ${ai.max_rows} rows per file. Rows AI cannot handle fall back to the normal conversion.`
                : 'Not available: set GEMINI_API_KEY on the server (backend/.env) and restart the backend.'}
            </span>
          </span>
        </label>

        <div className="flex justify-end">
          <button
            type="submit"
            disabled={busy || !file}
            className="px-6 py-2.5 rounded-xl bg-primary text-on-primary font-label text-sm font-semibold hover:bg-primary-container disabled:opacity-60"
          >
            {busy && !result ? (useAi && ai.available ? 'Converting with AI...' : 'Converting...') : 'Convert & check'}
          </button>
        </div>
      </form>

      {result && (
        <div className="mt-6">
          <ImportReport report={result.report} title={`Converted ${result.rows} row(s) - validation preview`} />
          <div className="flex flex-wrap justify-end gap-3">
            <button
              onClick={handleDownload}
              className="px-5 py-2.5 rounded-xl bg-surface-container-high text-on-surface-variant font-label text-sm font-semibold hover:bg-surface-container-highest"
            >
              Download standard CSV
            </button>
            <button
              onClick={handleImport}
              disabled={busy || result.rows === 0}
              className="px-5 py-2.5 rounded-xl bg-primary text-on-primary font-label text-sm font-semibold hover:bg-primary-container disabled:opacity-60"
            >
              {busy ? 'Importing...' : 'Import now'}
            </button>
          </div>
          <p className="text-xs text-on-surface-variant mt-2 text-right">
            Rows that fail validation are saved to the recycle bin when you import.
          </p>
        </div>
      )}
    </Modal>
  );
};

export default RawConvertModal;
