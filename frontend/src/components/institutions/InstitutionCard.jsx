import React from 'react';
import { Link } from 'react-router-dom';

const InstitutionCard = ({ institution }) => {
  const {
    id,
    name,
    address,
    district,
    institution_type,
    aishe_code,
    management_type,
    established_year,
  } = institution;

  const locationLabel = [district?.name, district?.state?.name].filter(Boolean).join(', ');
  const fullLocation = address ? `${address}${locationLabel ? ` · ${locationLabel}` : ''}` : locationLabel;

  return (
    <div className="curator-card bg-surface-container-lowest border border-outline-variant/35 rounded-2xl p-6 shadow-sm flex flex-col justify-between group overflow-hidden h-full">
      <div className="absolute inset-x-0 top-0 h-0.5 bg-gradient-to-r from-primary/0 via-primary/60 to-primary/0 opacity-0 group-hover:opacity-100 transition-opacity duration-300" />
      <div>
        <div className="flex justify-between items-start mb-3 gap-2">
          <span className="flex flex-wrap items-center gap-1.5">
            <span className="bg-primary-container/15 text-primary text-xs font-label font-bold px-3 py-1 rounded-full uppercase tracking-wider">
              {institution_type?.name || 'Institution'}
            </span>
            {aishe_code ? (
              <span className="bg-surface-container-high text-on-surface-variant text-[11px] font-mono font-semibold px-2 py-0.5 rounded-md" title="AISHE Code">
                {aishe_code}
              </span>
            ) : (
              <span className="text-xs font-mono text-on-surface-variant" title="Directory ID">#{id}</span>
            )}
          </span>
          {district?.state && (
            <span className="text-xs font-label text-on-surface-variant font-medium text-right shrink-0">
              {district.state.name}
            </span>
          )}
        </div>

        <h3 className="font-headline text-xl font-bold text-on-surface group-hover:text-primary transition-colors mb-2 line-clamp-2">
          {name}
        </h3>

        {fullLocation && (
          <p className="font-body text-sm text-on-surface-variant flex items-start gap-1.5 mb-3 line-clamp-2">
            <span className="material-symbols-outlined text-base mt-0.5 shrink-0">location_on</span>
            <span>{fullLocation}</span>
          </p>
        )}

        {(management_type || established_year) && (
          <div className="flex flex-wrap items-center gap-2 mb-4 text-xs text-on-surface-variant font-label">
            {management_type && (
              <span className="px-2 py-0.5 rounded bg-surface-container-low border border-outline-variant/30">
                {management_type}
              </span>
            )}
            {established_year && (
              <span className="px-2 py-0.5 rounded bg-surface-container-low border border-outline-variant/30">
                Est. {established_year}
              </span>
            )}
          </div>
        )}
      </div>

      <div className="pt-4 border-t border-outline-variant/15 flex items-center justify-between">
        <span className="font-label text-xs text-on-surface-variant font-semibold">
          {institution.data_source?.startsWith('NCVT') ? 'NCVT / DGT Verified' : aishe_code ? 'AISHE Verified' : 'Curated Profile'}
        </span>
        <Link
          to={`/institution/${id}`}
          className="inline-flex items-center gap-1 text-sm font-label font-bold text-primary group-hover:translate-x-1 transition-transform"
        >
          View Profile
          <span className="material-symbols-outlined text-base">chevron_right</span>
        </Link>
      </div>
    </div>
  );
};

export default InstitutionCard;
