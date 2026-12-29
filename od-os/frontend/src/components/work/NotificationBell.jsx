import React, { useCallback, useEffect, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { workApi } from '../../api/workApi';
import { formatDate } from './shared';

const NotificationBell = () => {
  const [alerts, setAlerts] = useState({ unread: 0, items: [] });
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();
  const { key } = useLocation();

  const load = useCallback(() => workApi.notifications().then(setAlerts).catch(() => {}), []);

  // Checked on every page change and once a minute.
  useEffect(() => {
    setOpen(false);
    load();
    const timer = setInterval(load, 60000);
    return () => clearInterval(timer);
  }, [key, load]);

  const show = async (item) => {
    setOpen(false);
    if (!item.is_read) await workApi.readNotification(item.id).catch(() => {});
    navigate(item.link);
  };

  return (
    <div className="relative">
      <button type="button" onClick={() => { setOpen(!open); load(); }} aria-label={`Alerts, ${alerts.unread} unread`} aria-expanded={open}
        className="relative text-on-surface-variant hover:text-primary flex">
        <span className="material-symbols-outlined text-2xl">notifications</span>
        {alerts.unread > 0 && (
          <span className="absolute -top-1 -right-2 bg-error text-white text-[10px] font-bold rounded-full px-1.5">{alerts.unread > 99 ? '99+' : alerts.unread}</span>
        )}
      </button>
      {open && (
        <div className="absolute right-0 mt-2 w-80 max-w-[85vw] max-h-96 overflow-y-auto bg-surface-container-lowest border border-outline-variant/30 rounded-2xl shadow-2xl z-50">
          <div className="flex justify-between items-center px-4 py-2 border-b border-outline-variant/20">
            <b className="text-sm">Alerts</b>
            {alerts.unread > 0 && (
              <button type="button" onClick={() => workApi.readAllNotifications().then(load).catch(() => {})} className="text-xs text-primary font-semibold">Mark all read</button>
            )}
          </div>
          {!alerts.items.length && <p className="px-4 py-3 text-sm text-on-surface-variant">No alerts yet.</p>}
          {alerts.items.map((n) => (
            <button key={n.id} type="button" onClick={() => show(n)}
              className={`block w-full text-left px-4 py-2 text-sm border-b border-outline-variant/10 hover:bg-surface-container-low ${n.is_read ? 'text-on-surface-variant' : 'font-semibold bg-primary-container/10'}`}>
              {n.text}
              <span className="block text-xs font-normal text-on-surface-variant">{formatDate(n.created_at)}</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
};

export default NotificationBell;
