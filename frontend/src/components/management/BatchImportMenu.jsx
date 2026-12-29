import React, { useEffect, useRef, useState } from 'react';
import RecycleBinModal from './RecycleBinModal';
import RawConvertModal from './RawConvertModal';
import { bulkApi, saveBlob, apiErrorMessage } from '../../api/bulkApi';

const MenuItem = ({ icon, label, hint, onClick }) => (
  <button
    type="button"
    onClick={onClick}
    className="w-full text-left px-4 py-3 flex items-start gap-3 hover:bg-surface-container-low transition-colors"
  >
    <span className="material-symbols-outlined text-xl text-primary mt-0.5">{icon}</span>
    <span>
      <span className="block text-sm font-semibold text-on-surface">{label}</span>
      <span className="block text-xs text-on-surface-variant">{hint}</span>
    </span>
  </button>
);

const BatchImportMenu = ({ onReport, onDone, setToast, defaultCategory }) => {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [updateExisting, setUpdateExisting] = useState(false);
  const [binOpen, setBinOpen] = useState(false);
  const [convertOpen, setConvertOpen] = useState(false);
  const wrapRef = useRef(null);
  const importInput = useRef(null);
  const validateInput = useRef(null);

  useEffect(() => {
    const close = (e) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target)) setOpen(false);
    };
    document.addEventListener('mousedown', close);
    return () => document.removeEventListener('mousedown', close);
  }, []);

  const finish = (report, title) => {
    onReport(report, title);
    const failed = report.failed || 0;
    setToast({
      message: report.dry_run
        ? `Validation: ${report.total_rows - failed} of ${report.total_rows} rows OK (${report.accuracy}% accurate)`
        : `${report.saved} saved, ${report.duplicates || 0} duplicates skipped, ${failed} failed${report.bin_file ? ` - failed rows in recycle bin (${report.bin_file})` : ''}`,
      type: failed ? 'warning' : 'success',
    });
    if (!report.dry_run) onDone();
  };

  const run = async (e, dryRun) => {
    const file = e.target.files[0];
    e.target.value = '';
    if (!file) return;
    setBusy(true);
    try {
      finish(
        dryRun ? await bulkApi.validateCsv(file) : await bulkApi.importCsv(file, updateExisting),
        dryRun ? `Validation Report (${file.name})` : `Import Report (${file.name})`
      );
    } catch (err) {
      console.error(err);
      setToast({ message: apiErrorMessage(err, dryRun ? 'Validation failed' : 'Batch import failed'), type: 'error' });
    } finally {
      setBusy(false);
    }
  };

  const downloadTemplate = async () => {
    setOpen(false);
    try {
      saveBlob(await bulkApi.downloadTemplate(), 'odaihub_standard_template.csv');
    } catch (err) {
      setToast({ message: apiErrorMessage(err, 'Could not download template'), type: 'error' });
    }
  };

  const downloadSectionTemplate = async () => {
    setOpen(false);
    const sec = defaultCategory || 'institutions';
    try {
      saveBlob(await bulkApi.downloadSectionTemplate(sec), `odaihub_${sec}_template.csv`);
    } catch (err) {
      setToast({ message: apiErrorMessage(err, 'Could not download section template'), type: 'error' });
    }
  };

  return (
    <div className="relative" ref={wrapRef}>
      <button
        type="button"
        disabled={busy}
        onClick={() => setOpen(!open)}
        aria-haspopup="menu"
        aria-expanded={open}
        className="bg-surface-container-high hover:bg-surface-container-highest text-on-surface-variant font-label text-sm font-semibold px-4 py-2.5 rounded-xl transition-colors flex items-center gap-2 disabled:opacity-60"
      >
        <span className={`material-symbols-outlined text-lg ${busy ? 'animate-spin' : ''}`}>
          {busy ? 'progress_activity' : 'upload_file'}
        </span>
        {busy ? 'Working...' : 'Batch CSV Import'}
        <span className="material-symbols-outlined text-lg">{open ? 'expand_less' : 'expand_more'}</span>
      </button>

      {open && (
        <div
          role="menu"
          className="absolute right-0 mt-2 w-80 z-40 bg-surface-container-lowest border border-outline-variant/30 rounded-2xl shadow-xl overflow-hidden divide-y divide-outline-variant/20"
        >
          <div className="px-4 py-2.5 bg-surface-container-low/60 flex items-center justify-between text-xs">
            <label className="flex items-center gap-2 font-label font-semibold text-on-surface cursor-pointer">
              <input
                type="checkbox"
                checked={updateExisting}
                onChange={(e) => setUpdateExisting(e.target.checked)}
                className="w-4 h-4 rounded text-primary"
              />
              Update existing records
            </label>
          </div>
          <MenuItem
            icon="upload_file"
            label="Upload standard CSV"
            hint={updateExisting ? 'Creates new rows & updates matched metadata' : 'Creates new rows & skips duplicates'}
            onClick={() => { setOpen(false); importInput.current?.click(); }}
          />
          <MenuItem
            icon="fact_check"
            label="Validate only (Dry Run)"
            hint="Check errors & duplicates without saving"
            onClick={() => { setOpen(false); validateInput.current?.click(); }}
          />
          <MenuItem
            icon="recycling"
            label="Recycle bin"
            hint="Choose a file of failed rows and re-import"
            onClick={() => { setOpen(false); setBinOpen(true); }}
          />
          <MenuItem
            icon="transform"
            label="Convert raw data"
            hint="Turn a raw CSV list into the standard layout"
            onClick={() => { setOpen(false); setConvertOpen(true); }}
          />
          <MenuItem
            icon="download"
            label={`Download ${defaultCategory || 'section'} template`}
            hint="CSV columns tailored for the active tab"
            onClick={downloadSectionTemplate}
          />
          <MenuItem
            icon="description"
            label="Standard hierarchy template"
            hint="Full 13-column layout for all hierarchy levels"
            onClick={downloadTemplate}
          />
        </div>
      )}

      <input ref={importInput} type="file" accept=".csv,text/csv" className="hidden" onChange={(e) => run(e, false)} />
      <input ref={validateInput} type="file" accept=".csv,text/csv" className="hidden" onChange={(e) => run(e, true)} />

      <RecycleBinModal
        isOpen={binOpen}
        onClose={() => setBinOpen(false)}
        onImported={finish}
        setToast={setToast}
      />
      {convertOpen && (
        <RawConvertModal
          isOpen={convertOpen}
          onClose={() => setConvertOpen(false)}
          onImported={finish}
          setToast={setToast}
          defaultCategory={defaultCategory}
        />
      )}
    </div>
  );
};

export default BatchImportMenu;
