import React, { useState } from 'react';
import Modal from '../common/Modal';
import { authApi } from '../../api/authApi';
import { input, primaryButton, reason } from './shared';

const PasswordModal = ({ onClose }) => {
  const [form, setForm] = useState({ current: '', next: '', again: '' });
  const [message, setMessage] = useState('');
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    if (form.next !== form.again) return setMessage('The two new passwords do not match.');
    setBusy(true);
    try {
      await authApi.changePassword(form.current, form.next);
      setDone(true);
    } catch (err) {
      setMessage(reason(err));
    } finally {
      setBusy(false);
    }
  };

  const field = (key, label, autoComplete) => (
    <input required type="password" minLength={key === 'current' ? undefined : 8} maxLength={72} autoComplete={autoComplete} aria-label={label} placeholder={label}
      value={form[key]} onChange={(e) => { setMessage(''); setForm({ ...form, [key]: e.target.value }); }} className={input} />
  );

  return (
    <Modal isOpen onClose={onClose} title="Change password" maxWidth="max-w-sm">
      {done ? (
        <p className="text-sm">Your password is changed. Other devices have been signed out.</p>
      ) : (
        <form onSubmit={submit} className="space-y-3">
          {field('current', 'Current password', 'current-password')}
          {field('next', 'New password (8+)', 'new-password')}
          {field('again', 'New password again', 'new-password')}
          {message && <p role="alert" className="text-sm text-error">{message}</p>}
          <button type="submit" disabled={busy} className={`${primaryButton} w-full`}>Change password</button>
        </form>
      )}
    </Modal>
  );
};

export default PasswordModal;
