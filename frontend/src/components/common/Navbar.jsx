import React, { useState, useEffect } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import AuthModal from '../auth/AuthModal';
import { dp } from '../../api/dailyPlanApi';

const Navbar = () => {
  const { user, logout, isViewer } = useAuth();
  const [isAuthOpen, setIsAuthOpen] = useState(false);
  const [authMode, setAuthMode] = useState('login');
  const [mobileOpen, setMobileOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const location = useLocation();

  const isActive = (path) => location.pathname === path;

  // Only accounts that belong to the Team Daily Plan get its link.
  const [planLevel, setPlanLevel] = useState(null);
  useEffect(() => {
    let cancelled = false;
    setPlanLevel(null);
    if (user) dp.get('/me').then((me) => !cancelled && setPlanLevel(me.level)).catch(() => {});
    return () => { cancelled = true; };
  }, [user?.id]);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  const openAuthModal = (mode = 'login') => {
    setAuthMode(mode);
    setIsAuthOpen(true);
    setMobileOpen(false);
  };

  const navLinks = [
    { to: '/', label: 'Home', show: true },
    { to: '/search', label: 'Institutions', show: Boolean(user) },
    { to: '/course-matrix', label: 'Course Matrix', show: Boolean(user) },
    { to: '/analytics', label: 'Analytics Hub', show: Boolean(user) },
    { to: '/coaching', label: 'Coaching', show: Boolean(user) },
    { to: '/problem-statements', label: 'Problem Statements', show: Boolean(user) },
    { to: '/management', label: 'Management Console', show: !isViewer },
    { to: planLevel === 'member' ? '/my-tasks' : '/daily-plan', label: planLevel === 'member' ? 'My Tasks' : 'Daily Plan', show: Boolean(planLevel) },
    { to: '/admin/users', label: 'Users', show: user?.role === 'admin', icon: 'group' },
  ].filter((item) => item.show);
  const crowded = Boolean(planLevel);   // keep Sign Out on screen with the extra link

  return (
    <>
      <nav
        className={`docked full-width top-0 sticky z-50 transition-all duration-300 border-b ${
          scrolled
            ? 'bg-surface-container-lowest/92 backdrop-blur-2xl shadow-curator border-outline-variant/35'
            : 'bg-surface-container-lowest/75 backdrop-blur-xl shadow-sm border-outline-variant/20'
        }`}
      >
        <div className="flex justify-between items-center w-full px-4 sm:px-8 py-3.5 max-w-screen-2xl mx-auto">
          {/* Brand */}
          <Link to="/" className="group font-headline text-xl sm:text-2xl font-bold text-primary tracking-tight flex items-center gap-3">
            <img
              src="/logo.jpg"
              alt="OD AI HUB Logo"
              className="w-9 h-9 rounded-full object-cover shadow-sm border border-outline-variant/40 transition-transform duration-300 group-hover:scale-105 group-hover:rotate-3"
            />
            <span className="transition-colors duration-200 group-hover:text-terracotta-hover">OD AI HUB</span>
          </Link>

          {/* Desktop Navigation Links */}
          <div className={`hidden items-center ${crowded ? 'lg:flex gap-3 xl:gap-5' : 'md:flex gap-6 lg:gap-7'}`}>
            {navLinks.map((item) => {
              const active = isActive(item.to) || (item.to === '/admin/users' && isActive('/users'));
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  className={`relative font-headline ${crowded ? 'text-sm 2xl:text-base' : 'text-base'} tracking-tight transition-colors duration-200 hover:text-primary flex items-center gap-1.5 py-1 after:content-[''] after:absolute after:bottom-0 after:left-0 after:h-0.5 after:rounded-full after:bg-primary after:transition-all after:duration-300 ${
                    active
                      ? 'text-primary font-semibold after:w-full'
                      : 'text-on-surface-variant after:w-0 hover:after:w-full'
                  }`}
                >
                  {item.icon && <span className="material-symbols-outlined text-lg">{item.icon}</span>}
                  {item.label}
                </Link>
              );
            })}
          </div>

          {/* User Auth Action + Mobile Toggle */}
          <div className="flex items-center gap-3">
            {user ? (
              <div className="hidden sm:flex items-center gap-3">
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
              <div className="hidden sm:flex items-center gap-2">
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
                  className="btn-curator bg-gradient-to-r from-primary to-primary-container text-on-primary font-label font-semibold text-sm px-4 py-2 rounded-xl shadow-sm hover:shadow-terracotta-glow"
                >
                  Existing User
                </button>
                <button
                  onClick={() => openAuthModal('register')}
                  className="btn-curator bg-surface-container-high hover:bg-surface-container-highest text-primary font-label font-semibold text-sm px-3.5 py-2 rounded-xl border border-primary/20"
                >
                  New User
                </button>
              </div>
            )}

            <button
              type="button"
              onClick={() => setMobileOpen((prev) => !prev)}
              aria-label="Toggle navigation menu"
              aria-expanded={mobileOpen}
              className={`${crowded ? 'lg:hidden' : 'md:hidden'} p-2 rounded-xl bg-surface-container-high text-on-surface hover:bg-surface-container-highest transition-colors`}
            >
              <span className="material-symbols-outlined text-2xl">{mobileOpen ? 'close' : 'menu'}</span>
            </button>
          </div>
        </div>

        {/* Mobile Drawer */}
        {mobileOpen && (
          <div className={`${crowded ? 'lg:hidden' : 'md:hidden'} border-t border-outline-variant/20 bg-surface-container-lowest/95 backdrop-blur-xl px-4 py-4 space-y-2 animate-slide-up`}>
            {navLinks.map((item) => (
              <Link
                key={item.to}
                to={item.to}
                className={`block px-4 py-2.5 rounded-xl font-headline text-sm transition-colors ${
                  isActive(item.to)
                    ? 'bg-primary/10 text-primary font-semibold'
                    : 'text-on-surface-variant hover:bg-surface-container-low'
                }`}
              >
                {item.label}
              </Link>
            ))}

            <div className="pt-3 border-t border-outline-variant/20 flex items-center justify-between gap-2">
              {user ? (
                <>
                  <div className="text-xs">
                    <div className="font-bold text-on-surface">{user.username}</div>
                    <div className="uppercase text-primary font-bold">{user.role}</div>
                  </div>
                  <button
                    onClick={logout}
                    className="bg-surface-container-high text-on-surface-variant px-4 py-2 rounded-xl text-xs font-label font-semibold"
                  >
                    Sign Out
                  </button>
                </>
              ) : (
                <div className="flex gap-2 w-full">
                  <button
                    onClick={() => openAuthModal('login')}
                    className="flex-1 bg-primary text-on-primary font-label font-semibold text-xs px-4 py-2.5 rounded-xl"
                  >
                    Existing User
                  </button>
                  <button
                    onClick={() => openAuthModal('register')}
                    className="flex-1 bg-surface-container-high text-primary font-label font-semibold text-xs px-4 py-2.5 rounded-xl border border-primary/20"
                  >
                    New User
                  </button>
                </div>
              )}
            </div>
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