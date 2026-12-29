import React from 'react';
import { Link, Navigate, useParams } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { useOs } from '../../context/OsContext';
import { card } from '../../components/work/shared';
import { Page } from '../../components/os/common';
import useSections, { ICONS, slug } from '../../components/os/useSections';

const Tile = ({ to, icon, title, detail }) => (
  <Link to={to} className={`${card} flex flex-col items-center text-center gap-2 hover:bg-surface-container-low hover:-translate-y-0.5 transition-all`}>
    <span className="material-symbols-outlined text-4xl text-primary">{icon}</span>
    <span className="font-headline font-bold text-on-surface">{title}</span>
    {detail && <span className="text-xs text-on-surface-variant line-clamp-2">{detail}</span>}
  </Link>
);

const Grid = ({ children }) => <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">{children}</div>;

// The home page: one tile for each section.
export const HomeSections = () => {
  const { user } = useAuth();
  const sections = useSections();
  return (
    <Page title={`Welcome, ${user.username}`}>
      <Grid>
        {sections.map((s) => (
          // a section with a single page opens it straight away
          <Tile key={s.title} to={s.links.length === 1 ? s.links[0][0] : `/os/s/${slug(s.title)}`} icon={ICONS[s.title]} title={s.title}
            detail={s.title === 'Dashboard' ? 'Your tasks and today' : s.links.map(([, text]) => text).join(' · ')} />
        ))}
      </Grid>
    </Page>
  );
};

// One section: a tile for each of its pages.
export const SectionPage = () => {
  const { name } = useParams();
  const info = useOs();
  const section = useSections().find((s) => slug(s.title) === name);
  if (!section) return info ? <Navigate to="/" replace /> : <Page title="Loading…" />;
  return (
    <Page title={section.title} actions={<Link to="/" className="text-sm font-semibold text-primary">← Home</Link>}>
      <Grid>
        {section.links.map(([to, text, icon]) => <Tile key={to} to={to} icon={icon || ICONS[section.title]} title={text} />)}
      </Grid>
    </Page>
  );
};
