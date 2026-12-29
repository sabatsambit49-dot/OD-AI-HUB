import React, { useState, useEffect } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import AuthModal from '../auth/AuthModal';
import NotificationBell from '../work/NotificationBell';
const Navbar = () => {
  const { user, logout, isViewer, canEnterData } = useAuth();
  const [isAuthOpen, setIsAuthOpen] = useState(false);
  const [authMode, setAuthMode] = useState('login');
  const navigate = useNavigate();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  useEffect(() => setMenuOpen(false), [location.pathname]);

  const menuLinks = [
    ['/', 'Home'],
    ...(user ? [
      ['/work', 'My Work'],
      ['/os', 'My records'],
      ['/os/portal', 'My learning'],
      ['/account', 'Security'],
      ...(user.can_market ? [['/marketing', 'Marketing']] : []),
      ...(user.is_staff ? [['/resources', 'Resources']] : []),
      ['/search', 'Institutions'],
      ['/course-matrix', 'Course Matrix'],
      ['/analytics', 'Analytics Hub'],
      ['/coaching', 'Coaching'],
      ['/problem-statements', 'Problem Statements'],
    ] : []),
    ...(!isViewer || canEnterData ? [['/management', 'Management Console']] : []),
    ...(user?.role === 'admin' ? [['/admin/users', 'Users']] : []),
  ];

  const isActive = (path) => location.pathname === path;

  const openAuthModal = (mode = 'login') => {
    setAuthMode(mode);
    setIsAuthOpen(true);
  };

  return (
    <>
      <nav className="bg-surface-container-lowest/80 backdrop-blur-xl docked full-width top-0 sticky z-50 shadow-sm border-b border-outline-variant/20">
        <div className="flex justify-between items-center w-full px-8 py-4 max-w-screen-2xl mx-auto">
          {/* Brand */}
          <Link to="/" className="font-headline text-2xl font-bold text-primary tracking-tight flex items-center gap-3 whitespace-nowrap">
            <img src="/logo.jpg" alt="OD AI HUB Logo" className="w-9 h-9 rounded-full object-cover shadow-sm border border-outline-variant/30" />
            <span>OD AI HUB</span>
          </Link>

          {/* Navigation Links */}
          <div className="hidden xl:flex items-center gap-5 whitespace-nowrap [&>a]:text-sm">
            <Link
              to="/"
              className={`font-headline text-base tracking-tight transition-colors hover:text-primary ${
                isActive('/') ? 'text-primary font-semibold border-b-2 border-primary pb-1' : 'text-on-surface-variant'
              }`}
            >
              Home
            </Link>
            {user && (
              <>
                <Link
                  to="/work"
                  className={`font-headline text-base tracking-tight transition-colors hover:text-primary ${
                    isActive('/work') ? 'text-primary font-semibold border-b-2 border-primary pb-1' : 'text-on-surface-variant'
                  }`}
                >
                  My Work
                </Link>
                {user.can_market && (
                  <Link
                    to="/marketing"
                    className={`font-headline text-base tracking-tight transition-colors hover:text-primary ${
                      isActive('/marketing') ? 'text-primary font-semibold border-b-2 border-primary pb-1' : 'text-on-surface-variant'
                    }`}
                  >
                    Marketing
                  </Link>
                )}
                {user.is_staff && (
                  <Link
                    to="/resources"
                    className={`font-headline text-base tracking-tight transition-colors hover:text-primary ${
                      isActive('/resources') ? 'text-primary font-semibold border-b-2 border-primary pb-1' : 'text-on-surface-variant'
                    }`}
                  >
                    Resources
                  </Link>
                )}
                <Link
                  to="/search"
                  className={`font-headline text-base tracking-tight transition-colors hover:text-primary ${
                    isActive('/search') ? 'text-primary font-semibold border-b-2 border-primary pb-1' : 'text-on-surface-variant'
                  }`}
                >
                  Institutions
                </Link>
                <Link
                  to="/course-matrix"
                  className={`font-headline text-base tracking-tight transition-colors hover:text-primary ${
                    isActive('/course-matrix') ? 'text-primary font-semibold border-b-2 border-primary pb-1' : 'text-on-surface-variant'
                  }`}
                >
                  Course Matrix
                </Link>
                <Link
                  to="/analytics"
                  className={`font-headline text-base tracking-tight transition-colors hover:text-primary ${
                    isActive('/analytics') ? 'text-primary font-semibold border-b-2 border-primary pb-1' : 'text-on-surface-variant'
                  }`}
                >
                  Analytics Hub
                </Link>
                <Link
                  to="/coaching"
                  className={`font-headline text-base tracking-tight transition-colors hover:text-primary ${
                    isActive('/coaching') ? 'text-primary font-semibold border-b-2 border-primary pb-1' : 'text-on-surface-variant'
                  }`}
                >
                  Coaching
                </Link>
                <Link
                  to="/problem-statements"
                  className={`font-headline text-base tracking-tight transition-colors hover:text-primary ${
                    isActive('/problem-statements') ? 'text-primary font-semibold border-b-2 border-primary pb-1' : 'text-on-surface-variant'
                  }`}
                >
                  Problem Statements
                </Link>
              </>
            )}
            {(!isViewer || canEnterData) && (
              <Link
                to="/management"
                className={`font-headline text-base tracking-tight transition-colors hover:text-primary ${
                  isActive('/management') ? 'text-primary font-semibold border-b-2 border-primary pb-1' : 'text-on-surface-variant'
                }`}
              >
                Management Console
              </Link>
            )}
            {user?.role === 'admin' && (
              <Link
                to="/admin/users"
                className={`font-headline text-base tracking-tight transition-colors hover:text-primary flex items-center gap-1.5 ${
                  isActive('/admin/users') || isActive('/users') ? 'text-primary font-semibold border-b-2 border-primary pb-1' : 'text-on-surface-variant'
                }`}
              >
                <span className="material-symbols-outlined text-lg">group</span>
                Users
              </Link>
            )}
          </div>

          <button
            type="button"
            onClick={() => setMenuOpen((open) => !open)}
            className="xl:hidden order-last ml-2 text-on-surface-variant"
            aria-label="Menu"
            aria-expanded={menuOpen}
          >
            <span className="material-symbols-outlined text-3xl">{menuOpen ? 'close' : 'menu'}</span>
          </button>

          {/* User Auth Action */}
          <div className="flex items-center gap-4">
            {user ? (
              <div className="flex items-center gap-3">
                <NotificationBell key={user.id} />
                <div className="flex flex-col text-right">
                  <span className="font-label text-sm font-bold text-on-surface">{user.username}</span>
                  <span className="font-label text-xs uppercase px-2 py-0.5 rounded bg-primary-container/20 text-primary font-bold w-fit ml-auto">
                    {user.role}
                  </span>
                </div>
                <button
                  onClick={logout}
                  className="bg-surface-container-high hover:bg-surface-container-highest text-on-surface-variant px-4 py-2 rounded-xl text-sm font-label font-semibold transition-colors"
                >
                  Sign Out
                </button>
              </div>
            ) : (
              <div className="flex items-center gap-2">
                <button
                  onClick={() => openAuthModal('login')}
                  className="w-9 h-9 rounded-full bg-surface-container-high hover:bg-surface-container-highest text-on-surface-variant flex items-center justify-center transition-colors shadow-sm focus:outline-none"
                  title="Existing User / User Profile"
                  aria-label="User Profile"
                >
                  <svg className="w-5 h-5 fill-current" viewBox="0 0 24 24">
                    <path d="M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z" />
                  </svg>
                </button>
                <button
                  onClick={() => openAuthModal('login')}
                  className="bg-gradient-to-r from-primary to-primary-container text-on-primary font-label font-semibold text-sm px-4 py-2 rounded-xl scale-95 active:scale-90 transition-all hover:shadow-md"
                >
                  Existing User
                </button>
                <button
                  onClick={() => openAuthModal('register')}
                  className="bg-surface-container-high hover:bg-surface-container-highest text-primary font-label font-semibold text-sm px-3.5 py-2 rounded-xl border border-primary/20 transition-all"
                >
                  New User
                </button>
              </div>
            )}
          </div>
        </div>
        {menuOpen && (
          <div className="xl:hidden flex flex-col px-8 pb-4 border-t border-outline-variant/20">
            {menuLinks.map(([path, label]) => (
              <Link
                key={path}
                to={path}
                className={`font-headline py-3 ${isActive(path) ? 'text-primary font-semibold' : 'text-on-surface-variant'}`}
              >
                {label}
              </Link>
            ))}
          </div>
        )}
      </nav>

      {isAuthOpen && (
        <AuthModal
          isOpen={isAuthOpen}
          onClose={() => setIsAuthOpen(false)}
          initialMode={authMode}
        />
      )}
    </>
  );
};

export default Navbar;