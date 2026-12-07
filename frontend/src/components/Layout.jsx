import React, { useEffect, useState } from 'react';
import { NavLink, useNavigate } from 'react-router-dom';
import {
  Activity,
  Bell,
  CalendarHeart,
  Compass,
  HeartHandshake,
  Home,
  LogIn,
  Menu,
  PlusCircle,
  User,
} from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useI18n } from '../context/I18nContext';
import { HemolinkLogo } from './HemolinkLogo';

export function getRoleNavItems(user, t) {
  if (!user) {
    return [
      { to: '/', label: t('navHome', 'Home'), icon: Home, end: true },
      { to: '/auth', label: 'Get Started', icon: LogIn },
    ];
  }

  if (user.role === 'Blood Donor') {
    return [
      { to: '/donor-dashboard', label: 'Home', icon: Home },
      { to: '/donate-blood', label: 'Donate', icon: CalendarHeart },
      { to: '/nearby-requests', label: 'Needs', icon: HeartHandshake },
      { to: '/my-donations', label: 'Care & History', icon: Activity },
      { to: '/more', label: 'More', icon: Menu },
    ];
  }

  // Blood Requester
  return [
    { to: '/dashboard', label: 'Home', icon: Home },
    { to: '/discover', label: 'Find Donors', icon: Compass },
    { to: '/create-request', label: 'Request', icon: PlusCircle },
    { to: '/requests', label: 'Track', icon: Activity },
    { to: '/more', label: 'More', icon: Menu },
  ];
}

export default function Layout({ children }) {
  const { user } = useAuth();
  const { lang, changeLanguage, t } = useI18n();
  const navigate = useNavigate();
  const [unreadCount, setUnreadCount] = useState(0);

  const navItems = getRoleNavItems(user, t);
  const homePath = !user ? '/' : user.role === 'Blood Donor' ? '/donor-dashboard' : '/dashboard';

  useEffect(() => {
    if (!user) {
      setUnreadCount(0);
      return;
    }
    api
      .getNotifications()
      .then((res) => {
        const list = res.notifications || [];
        setUnreadCount(list.filter((n) => !n.is_read).length);
      })
      .catch(() => {});
  }, [user]);

  return (
    <div className="app-shell">
      {/* Clean Sidebar-Free Header */}
      <header className="topbar">
        <div className="topbar-inner">
          <NavLink to={homePath} aria-label="HEMOLINK Home">
            <HemolinkLogo size={28} />
          </NavLink>

          <nav className="top-nav-pills" aria-label="Primary Navigation">
            {navItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={Boolean(item.end)}
                  className={({ isActive }) => `top-nav-item ${isActive ? 'active' : ''}`}
                >
                  <Icon size={16} />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
          </nav>

          <div className="topbar-actions">
            <select
              aria-label="Language"
              className="select hide-mobile"
              value={lang}
              onChange={(e) => changeLanguage(e.target.value)}
              style={{ width: 'auto', minHeight: 38, padding: '4px 10px', fontSize: '0.84rem' }}
            >
              <option value="en">EN</option>
              <option value="hi">हिंदी</option>
            </select>

            {user && (
              <button
                type="button"
                className="bell-btn"
                onClick={() => navigate('/notifications')}
                aria-label="Notifications"
                title="Notifications"
              >
                <Bell size={18} />
                {unreadCount > 0 && <span className="bell-dot">{unreadCount > 9 ? '9+' : unreadCount}</span>}
              </button>
            )}

            {user && (
              <button
                type="button"
                className="account-chip hide-mobile"
                onClick={() => navigate('/more')}
                aria-label="Profile and More"
              >
                <User size={15} color="#842536" />
                <span>{user.full_name.split(' ')[0]}</span>
              </button>
            )}
          </div>
        </div>
      </header>

      <main className="main-content">{children}</main>

      <footer className="app-footer-bar">
        HEMOLINK • Connecting Lives, One Donation at a Time. • Preliminary screening support only; authorised blood banks confirm medical eligibility.
      </footer>

      {/* Simple Mobile Bottom Navigation */}
      <nav className="mobile-bottom-nav" aria-label="Mobile Navigation">
        {navItems.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={Boolean(item.end)}
              className={({ isActive }) => `mobile-nav-item ${isActive ? 'active' : ''}`}
            >
              <Icon size={20} />
              <span>{item.label}</span>
            </NavLink>
          );
        })}
      </nav>
    </div>
  );
}
