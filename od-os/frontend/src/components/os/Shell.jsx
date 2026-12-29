import React, { useEffect, useState } from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import useSections from './useSections';
import NotificationBell from '../work/NotificationBell';
import PasswordModal from '../work/PasswordModal';

// the phone's bottom bar
const TABS = [['/', 'Home', 'home'], ['/work', 'My Work', 'task_alt'], ['/os/chat', 'Chat', 'forum'], ['/os/ai', 'AI', 'smart_toy']];

// The sidebar layout for team members. Visitors and students keep the public site layout.
const Shell = ({ children }) => {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState(false);
  const [query, setQuery] = useState('');
  const { pathname } = useLocation();
  const navigate = useNavigate();
  useEffect(() => setOpen(false), [pathname]);

  // Home first, then every section
  const sections = useSections();
  const groups = [['', [['/', 'Home', 'home'], ['/os', 'Dashboard', 'dashboard']]], ...sections.filter((x) => x.title !== 'Dashboard').map((x) => [x.title, x.links])];

  return (
    <div className="flex min-h-screen bg-background text-on-background font-body">
      {open && <button type="button" aria-label="Close menu" className="fixed inset-0 bg-on-surface/30 z-30 lg:hidden" onClick={() => setOpen(false)} />}
      <aside className={`fixed lg:sticky top-0 h-screen z-40 w-60 shrink-0 overflow-y-auto bg-surface-container-low border-r border-outline-variant/30 px-3 py-4 transition-transform ${open ? '' : '-translate-x-full lg:translate-x-0'}`}>
        <div className="flex items-center gap-2 px-2 mb-3">
          <img src="/logo.jpg" alt="" className="w-8 h-8 rounded-full" />
          <span className="font-headline text-xl font-bold text-primary">OD OS</span>
        </div>
        {groups.map(([title, links]) => {
          const shown = links.filter(Boolean);
          return shown.length > 0 && (
            <nav key={title || 'top'} className="mb-3">
              {title && <p className="px-2 text-[11px] font-bold uppercase tracking-wide text-on-surface-variant/70 mb-1">{title}</p>}
              {shown.map(([to, text, icon]) => (
                <NavLink key={to} to={to} end={to === '/' || to === '/os'}
                  className={({ isActive }) => `flex items-center gap-2 px-2 py-1.5 rounded-lg text-sm ${isActive ? 'bg-primary text-on-primary font-semibold' : 'text-on-surface hover:bg-surface-container-high'}`}>
                  {icon && <span className="material-symbols-outlined text-lg">{icon}</span>}
                  {text}
                </NavLink>
              ))}
            </nav>
          );
        })}
      </aside>
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-20 flex items-center gap-3 px-4 py-3 bg-surface-container-lowest/90 backdrop-blur border-b border-outline-variant/20">
          <button type="button" className="lg:hidden" aria-label="Menu" onClick={() => setOpen(true)}>
            <span className="material-symbols-outlined text-2xl">menu</span>
          </button>
          <form className="flex-1 max-w-md" onSubmit={(e) => { e.preventDefault(); if (query.trim()) navigate(`/os/search?q=${encodeURIComponent(query.trim())}`); }}>
            <input aria-label="Search" placeholder="Search projects, documents, students…" value={query} onChange={(e) => setQuery(e.target.value)}
              className="w-full bg-surface-container-low border border-outline-variant/30 rounded-xl px-3 py-1.5 text-sm" />
          </form>
          <div className="ml-auto flex items-center gap-3">
            <NotificationBell />
            <button type="button" className="text-sm font-semibold text-on-surface hidden sm:block" title="Change password" onClick={() => setPassword(true)}>{user.username}</button>
            <button type="button" className="text-sm font-semibold text-primary whitespace-nowrap" onClick={() => { logout(); navigate('/'); }}>Sign out</button>
          </div>
        </header>
        <div className="flex-1 pb-16 lg:pb-0">{children}</div>
        <nav aria-label="Main" className="lg:hidden fixed bottom-0 inset-x-0 z-20 grid grid-cols-5 bg-surface-container-lowest border-t border-outline-variant/30 pb-[env(safe-area-inset-bottom)]">
          {TABS.map(([to, text, icon]) => (
            <NavLink key={to} to={to} end={to === '/' || to === '/os'} className={({ isActive }) => `flex flex-col items-center py-1.5 text-[11px] font-semibold ${isActive ? 'text-primary' : 'text-on-surface-variant'}`}>
              <span className="material-symbols-outlined text-2xl">{icon}</span>{text}
            </NavLink>
          ))}
          <button type="button" onClick={() => setOpen(true)} className="flex flex-col items-center py-1.5 text-[11px] font-semibold text-on-surface-variant">
            <span className="material-symbols-outlined text-2xl">menu</span>More
          </button>
        </nav>
      </div>
      {password && <PasswordModal onClose={() => setPassword(false)} />}
    </div>
  );
};

export default Shell;
