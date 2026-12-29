import React, { useEffect, useState } from 'react';
import Modal from '../common/Modal';
import { bulkApi, saveBlob, apiErrorMessage } from '../../api/bulkApi';

const RecycleBinModal = ({ isOpen, onClose, onImported, setToast }) => {
  const [files, setFiles] = useState([]);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(null);

  const load = async () => {
    setLoading(true);
    try {
      const data = await bulkApi.listBin();
      setFiles(data.files || []);
    } catch (err) {
      setToast({ message: apiErrorMessage(err, 'Could not load the recycle bin'), type: 'error' });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (isOpen) load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen]);

  const handleImport = async (name) => {
    setBusy(name);
    try {
      const report = await bulkApi.importFromBin(name);
      onImported(report, `Re-import of ${name}`);
      await load();
      onClose();
    } catch (err) {
      setToast({ message: apiErrorMessage(err, 'Re-import failed'), type: 'error' });
    } finally {
      setBusy(null);
    }
  };

  const handleDownload = async (name) => {
    try {
      saveBlob(await bulkApi.downloadBinFile(name), name);
    } catch (err) {
      setToast({ message: apiErrorMessage(err, 'Download failed'), type: 'error' });
    }
  };

  const handleDelete = async (name) => {
    if (!window.confirm(`Delete ${name} from the recycle bin? The failed rows in it will be lost.`)) return;
    setBusy(name);
    try {
      await bulkApi.deleteBinFile(name);
      await load();
    } catch (err) {
      setToast({ message: apiErrorMessage(err, 'Delete failed'), type: 'error' });
    } finally {
      setBusy(null);
    }
  };

  return (
    <Modal isOpen={isOpen} onClose={onClose} title="Recycle bin - failed rows" maxWidth="max-w-3xl">
      <p className="text-sm text-on-surface-variant mb-4">
        Rows that could not be stored are kept here as <code>&lt;uploaded name&gt;bin.csv</code>. Pick a file to import
        it again; rows that still fail stay in the file, and the file disappears once everything is stored.
      </p>
      {loading ? (
        <div className="p-8 text-center text-primary">
          <span className="material-symbols-outlined animate-spin text-3xl">progress_activity</span>
        </div>
      ) : files.length === 0 ? (
        <div className="p-8 text-center text-on-surface-variant">
          <span className="material-symbols-outlined text-5xl opacity-40">recycling</span>
          <p className="mt-2 font-semibold">The recycle bin is empty</p>
        </div>
      ) : (
        <ul className="divide-y divide-outline-variant/20 border border-outline-variant/30 rounded-xl overflow-hidden">
          {files.map((f) => (
            <li key={f.name} className="flex flex-wrap items-center justify-between gap-3 p-4">
              <div className="min-w-0">
                <div className="font-semibold text-on-surface truncate">{f.name}</div>
                <div className="text-xs text-on-surface-variant">
                  {f.rows} row(s) &middot; {(f.size_bytes / 1024).toFixed(1)} KB &middot; {f.modified.replace('T', ' ')}
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => handleImport(f.name)}
                  disabled={busy === f.name}
                  className="bg-primary text-on-primary font-label text-xs font-bold px-3 py-2 rounded-xl hover:bg-primary-container disabled:opacity-60"
                >
                  {busy === f.name ? 'Working...' : 'Import'}
                </button>
                <button
                  onClick={() => handleDownload(f.name)}
                  className="bg-surface-container-high text-on-surface-variant font-label text-xs font-bold px-3 py-2 rounded-xl hover:bg-surface-container-highest"
                >
                  Download
                </button>
                <button
                  onClick={() => handleDelete(f.name)}
                  disabled={busy === f.name}
                  className="text-error bg-error/10 font-label text-xs font-bold px-3 py-2 rounded-xl hover:bg-error/20"
                >
                  Delete
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
    </Modal>
  );
};

export default RecycleBinModal;
