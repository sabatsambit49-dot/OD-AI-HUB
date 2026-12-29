import React, { useState } from 'react';
import Modal from '../common/Modal';
import { useAuth } from '../../context/AuthContext';
import { authApi } from '../../api/authApi';
import { workApi } from '../../api/workApi';
import { accountApi } from '../../api/osExtraApi';
import { useLocation, useNavigate } from 'react-router-dom';

const AuthModal = ({ isOpen, onClose, initialMode = 'login' }) => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [mode, setMode] = useState(initialMode); // 'login' | 'register' | 'registered' | 'forgot'

  React.useEffect(() => {
    if (isOpen && initialMode) {
      setMode(initialMode);
    }
  }, [isOpen, initialMode]);

  // Form states
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [email, setEmail] = useState('');
  const [otp, setOtp] = useState('');
  const [needOtp, setNeedOtp] = useState(false);
  const [inviteOnly, setInviteOnly] = useState(false);

  React.useEffect(() => {
    if (isOpen) accountApi.options().then((o) => setInviteOnly(o.invite_only)).catch(() => {});
  }, [isOpen]);
  const [successMessage, setSuccessMessage] = useState(null);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const resetFormState = () => {
    setError(null);
    setSuccessMessage(null);
  };

  const handleLoginSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    resetFormState();
    try {
      await login(username, password, otp);
      setOtp('');
      setNeedOtp(false);
      onClose();
      // Staff signing in from the home page land on their day's work.
      if (pathname === '/') {
        const me = await workApi.me().catch(() => null);
        if (me && (me.is_admin || me.memberships.length)) navigate('/work');
      }
    } catch (err) {
      console.error(err);
      const detail = err.response?.data?.detail;
      if (typeof detail === 'string' && /6-digit/.test(detail)) setNeedOtp(true);
      setError(detail || "Authentication failed. Check credentials.");
    } finally {
      setLoading(false);
    }
  };

  const handleRegisterSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    resetFormState();

    try {
      // The role is assigned by an administrator after verification - never chosen here.
      const res = await authApi.register({ username: username.trim(), email: email.trim().toLowerCase(), password });
      setSuccessMessage(res.message || 'Registration received. An administrator must approve your account before you can sign in.');
      setPassword('');
      setMode('registered');
    } catch (err) {
      console.error(err);
      const detail = err.response?.data?.detail;
      setError(typeof detail === 'string' ? detail : Array.isArray(detail) ? detail.map((d) => d.msg).join(', ') : "Registration failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleForgot = async (e) => {
    e.preventDefault();
    resetFormState();
    try { setSuccessMessage((await accountApi.forgot(email.trim())).message); } catch { setError('Enter a valid email address.'); }
  };

  const getTitle = () => {
    if (mode === 'register') return 'Create User Account';
    if (mode === 'registered') return 'Awaiting Admin Approval';
    if (mode === 'forgot') return 'Forgot Password';
    return 'Existing User Login';
  };

  return (
    <Modal isOpen={isOpen} onClose={onClose} title={getTitle()}>
      <div className="space-y-4">
        {error && <div className="p-3 rounded-xl bg-error/10 text-error text-sm font-body">{error}</div>}
        {successMessage && <div className="p-3 rounded-xl bg-emerald-500/10 text-emerald-700 text-sm font-body">{successMessage}</div>}

        {/* Mode: Login (Existing User) */}
        {mode === 'login' && (
          <form onSubmit={handleLoginSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Username</label>
              <input
                type="text"
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="Username"
                className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
              />
            </div>
            <div>
              <div className="flex justify-between items-center mb-1">
                <label className="block text-sm font-label font-semibold text-on-surface">Password</label>
                <button
                  type="button"
                  onClick={() => {
                    setMode('forgot');
                    resetFormState();
                  }}
                  className="font-label text-xs font-semibold text-primary hover:underline"
                >
                  Forgot Password?
                </button>
              </div>
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
              />
            </div>
            {needOtp && (
              <input type="text" inputMode="numeric" autoComplete="one-time-code" autoFocus aria-label="6-digit code" placeholder="6-digit code from your app"
                value={otp} onChange={(e) => setOtp(e.target.value)} className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm" />
            )}
            <div className="pt-2">
              <button
                type="submit"
                disabled={loading}
                className="w-full py-3 rounded-xl bg-gradient-to-r from-primary to-primary-container text-on-primary font-label text-base font-bold shadow-md hover:shadow-lg transition-all"
              >
                {loading ? 'Signing In...' : 'Existing User Login'}
              </button>
            </div>
          </form>
        )}

        {/* Mode: Register */}
        {mode === 'register' && inviteOnly && <p className="text-sm text-on-surface-variant">Sign-up is by invitation only. Ask your administrator for a link.</p>}
        {mode === 'register' && !inviteOnly && (
          <form onSubmit={handleRegisterSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Username</label>
              <input
                type="text"
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder="Username"
                className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Email Address</label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="user@example.com"
                className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-label font-semibold text-on-surface mb-1">Password</label>
              <input
                type="password"
                minLength={8}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm"
              />
            </div>
            <div className="pt-2">
              <button
                type="submit"
                disabled={loading}
                className="w-full py-3 rounded-xl bg-gradient-to-r from-primary to-primary-container text-on-primary font-label text-base font-bold shadow-md hover:shadow-lg transition-all"
              >
                {loading ? 'Registering...' : 'Register Account'}
              </button>
            </div>
            <div className="text-center pt-2">
              <button
                type="button"
                onClick={() => {
                  setMode('login');
                  resetFormState();
                }}
                className="font-label text-sm text-primary hover:underline"
              >
                Already have an account? Existing User Login
              </button>
            </div>
          </form>
        )}

        {/* Mode: Registered - pending approval */}
        {mode === 'registered' && (
          <div className="space-y-4 text-center py-2">
            <span className="material-symbols-outlined text-5xl text-amber-500">hourglass_top</span>
            <p className="font-body text-sm text-on-surface-variant">
              Your account has been created and is <strong>pending verification</strong>. An administrator will review it and
              assign your role. You will be able to sign in once it is approved.
            </p>
            <button
              type="button"
              onClick={() => { setMode('login'); resetFormState(); }}
              className="px-6 py-2.5 rounded-xl bg-primary text-on-primary font-label text-sm font-semibold hover:bg-primary-container transition-colors shadow-sm"
            >
              Back to Sign In
            </button>
          </div>
        )}

        {/* Mode: Forgot Password */}
        {mode === 'forgot' && (
          <div className="space-y-4">
            <form onSubmit={handleForgot} className="flex gap-2">
              <input type="email" required aria-label="Your email" placeholder="Your email" value={email} onChange={(e) => setEmail(e.target.value)}
                className="flex-1 bg-surface-container-lowest border border-outline-variant/40 rounded-xl px-4 py-2.5 text-sm" />
              <button type="submit" className="px-4 rounded-xl bg-primary text-on-primary text-sm font-semibold">Send link</button>
            </form>
            <p className="font-body text-sm text-on-surface-variant">
              If no email arrives, ask your administrator: they can give you the link.
            </p>
            <button
              type="button"
              onClick={() => {
                setMode('login');
                resetFormState();
              }}
              className="px-5 py-2.5 rounded-xl border border-outline-variant/40 text-on-surface-variant font-label text-sm font-semibold hover:bg-surface-container-low"
            >
              Back to Sign In
            </button>
          </div>
        )}
      </div>
    </Modal>
  );
};

export default AuthModal;
