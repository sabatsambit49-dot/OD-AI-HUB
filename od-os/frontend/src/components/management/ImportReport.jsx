import React from 'react';

const SECTION_LABELS = {
  states: 'States',
  districts: 'Cities',
  types: 'Institution Types',
  institutions: 'Institutions',
  courses: 'Courses',
  branches: 'Branches',
  years: 'Academic Years',
  years_updated: 'Years updated',
  syllabus: 'Syllabus entries',
};

const Stat = ({ label, value, tone }) => (
  <div className={`rounded-xl px-4 py-3 border ${tone}`}>
    <div className="text-2xl font-bold">{value}</div>
    <div className="text-xs font-semibold uppercase tracking-wider opacity-80">{label}</div>
  </div>
);

/**
 * Shows the outcome of an import / validation / conversion:
 * how many rows were stored, how many failed, the accuracy, why rows failed,
 * and which recycle-bin file holds the failed rows.
 */
const ImportReport = ({ report, onClose, title }) => {
  if (!report) return null;
  const accuracyTone =
    report.accuracy >= 95 ? 'bg-emerald-500' : report.accuracy >= 70 ? 'bg-amber-500' : 'bg-error';
  const created = Object.entries(report.created || {}).filter(([, n]) => n > 0);

  return (
    <div className="mb-6 bg-surface-container-lowest border border-outline-variant/30 rounded-2xl shadow-sm p-5">
      <div className="flex justify-between items-start gap-4 mb-4">
        <div>
          <h3 className="font-headline text-lg font-bold text-on-surface">
            {title || (report.dry_run ? 'Validation report (nothing was saved)' : 'Import report')}
          </h3>
          <p className="text-xs text-on-surface-variant mt-0.5">{report.filename}</p>
        </div>
        {onClose && (
          <button onClick={onClose} className="text-on-surface-variant hover:text-on-surface" aria-label="Dismiss">
            <span className="material-symbols-outlined text-xl">close</span>
          </button>
        )}
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <Stat label="Rows in file" value={report.total_rows} tone="border-outline-variant/40 text-on-surface" />
        <Stat
          label={report.dry_run ? 'Would be stored' : 'Stored'}
          value={report.saved}
          tone="border-emerald-500/30 bg-emerald-500/10 text-emerald-700"
        />
        <Stat
          label="Already existed"
          value={report.duplicates}
          tone="border-outline-variant/40 bg-surface-container-low text-on-surface-variant"
        />
        <Stat
          label={report.dry_run ? 'Would fail' : 'Failed'}
          value={report.failed}
          tone={report.failed ? 'border-error/30 bg-error/10 text-error' : 'border-outline-variant/40 text-on-surface-variant'}
        />
      </div>

      <div className="mt-4">
        <div className="flex justify-between text-xs font-semibold text-on-surface-variant mb-1">
          <span>Accuracy (rows without errors)</span>
          <span>{report.accuracy}%</span>
        </div>
        <div className="h-2.5 rounded-full bg-surface-container-high overflow-hidden">
          <div className={`h-full ${accuracyTone}`} style={{ width: `${Math.max(report.accuracy, 1)}%` }} />
        </div>
      </div>

      {created.length > 0 && (
        <div className="mt-4 flex flex-wrap gap-2">
          {created.map(([k, n]) => (
            <span key={k} className="text-xs font-semibold px-2.5 py-1 rounded-full bg-primary/10 text-primary">
              {n} {SECTION_LABELS[k] || k}
            </span>
          ))}
        </div>
      )}

      {report.ai?.used && (
        <div className="mt-4 p-3 rounded-xl bg-primary/5 border border-primary/20 text-sm text-on-surface-variant">
          <span className="font-semibold text-primary">Converted with Gemini ({report.ai.model}).</span>{' '}
          {report.ai.rows_sent - report.ai.rows_fallback} of {report.ai.rows_sent} rows by AI
          {report.ai.rows_fallback > 0 && `, ${report.ai.rows_fallback} by the normal rules`}.
          {report.ai.notes?.length > 0 && (
            <ul className="list-disc pl-5 mt-1">{report.ai.notes.map((n, i) => <li key={i}>{n}</li>)}</ul>
          )}
        </div>
      )}

      {report.bin_file && (
        <div className="mt-4 p-3 rounded-xl bg-amber-500/10 border border-amber-500/30 text-sm text-amber-800 flex items-start gap-2">
          <span className="material-symbols-outlined text-lg">recycling</span>
          <span>
            {report.bin_rows} failed row(s) were saved to the recycle bin as <strong>{report.bin_file}</strong> (only the
            remaining rows, not the whole file). Fix them there and re-import from
            <em> Batch CSV Import &rarr; Recycle bin</em>.
          </span>
        </div>
      )}

      {report.errors_by_code?.length > 0 && (
        <div className="mt-4">
          <div className="text-xs font-bold uppercase tracking-wider text-on-surface-variant mb-2">Why rows failed</div>
          <div className="flex flex-wrap gap-2">
            {report.errors_by_code.map((e) => (
              <span key={e.code} className="text-xs px-2.5 py-1 rounded-lg bg-error/10 text-error font-semibold">
                {e.count} &times; {e.label}
              </span>
            ))}
          </div>
          <ul className="mt-3 text-sm text-on-surface-variant list-disc pl-5 space-y-0.5 max-h-44 overflow-y-auto">
            {report.errors.map((er, i) => (
              <li key={i}>
                <span className="font-semibold text-on-surface">Row {er.row}:</span> {er.message}
              </li>
            ))}
          </ul>
          {report.failed > report.errors.length && (
            <p className="text-xs text-on-surface-variant mt-1">
              Showing the first {report.errors.length} of {report.failed} errors.
            </p>
          )}
        </div>
      )}

      {report.warnings?.length > 0 && (
        <div className="mt-4">
          <div className="text-xs font-bold uppercase tracking-wider text-amber-700 mb-1">
            Warnings (rows were still accepted)
          </div>
          <ul className="text-sm text-on-surface-variant list-disc pl-5 max-h-24 overflow-y-auto">
            {report.warnings.map((w, i) => (
              <li key={i}>Row {w.row}: {w.message}</li>
            ))}
          </ul>
        </div>
      )}

      {Object.keys(report.mapped_columns || {}).length > 0 && (
        <details className="mt-4 text-xs text-on-surface-variant">
          <summary className="cursor-pointer font-semibold">Column mapping</summary>
          <ul className="mt-1 space-y-0.5">
            {Object.entries(report.mapped_columns).map(([from, to]) => (
              <li key={from}>&ldquo;{from}&rdquo; &rarr; {to}</li>
            ))}
            {report.ignored_columns?.length > 0 && <li>Ignored: {report.ignored_columns.join(', ')}</li>}
          </ul>
        </details>
      )}
    </div>
  );
};

export default ImportReport;
