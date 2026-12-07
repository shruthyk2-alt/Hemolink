import React from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Award,
  Bell,
  Building2,
  ChevronRight,
  Globe,
  HeartPulse,
  History,
  LogIn,
  LogOut,
  QrCode,
  Repeat,
  Shield,
  UserCog,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useI18n } from '../context/I18nContext';
import { HeroBanner, MedicalDisclaimer } from '../components/CommonUI';

function MenuRow({ icon: Icon, title, subtitle, badge, onClick }) {
  return (
    <button type="button" className="menu-row" onClick={onClick}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
        <div
          style={{
            width: 40,
            height: 40,
            borderRadius: 12,
            background: 'var(--primary-light)',
            color: 'var(--primary)',
            display: 'inline-flex',
            alignItems: 'center',
            justifyContent: 'center',
            flexShrink: 0,
          }}
        >
          <Icon size={20} />
        </div>
        <div>
          <div style={{ fontWeight: 700, fontSize: '0.96rem' }}>{title}</div>
          {subtitle && <div style={{ fontSize: '0.82rem', color: 'var(--muted)', marginTop: 2 }}>{subtitle}</div>}
        </div>
      </div>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        {badge}
        <ChevronRight size={18} color="#777777" />
      </div>
    </button>
  );
}

export default function MorePage() {
  const { user, logout, switchJourney } = useAuth();
  const { lang, changeLanguage } = useI18n();
  const navigate = useNavigate();
  const [switchBusy, setSwitchBusy] = React.useState(false);
  const [switchError, setSwitchError] = React.useState('');

  const isDonor = user?.role === 'Blood Donor';

  const handleSwitchJourney = async () => {
    if (!user) return;
    setSwitchError('');
    if (isDonor) {
      setSwitchBusy(true);
      try {
        await switchJourney('Blood Requester');
        navigate('/dashboard');
      } catch (err) {
        setSwitchError(err.message);
      } finally {
        setSwitchBusy(false);
      }
      return;
    }
    if (user.has_donor_profile || user.donor_profile) {
      setSwitchBusy(true);
      try {
        await switchJourney('Blood Donor');
        navigate('/donor-dashboard');
      } catch (err) {
        setSwitchError(err.message);
      } finally {
        setSwitchBusy(false);
      }
    } else {
      navigate('/auth?mode=activate-donor');
    }
  };

  return (
    <div className="flow-container">
      <HeroBanner
        title={user ? `More & Settings` : 'Explore HEMOLINK'}
        subtitle={
          user
            ? `${user.full_name} • ${isDonor ? 'Voluntary Blood Donor' : 'Blood Requester'}`
            : 'Secondary tools, donation centres, and safety information'
        }
      />

      {!user && (
        <div className="card card-accent">
          <h3 style={{ marginTop: 0 }}>Sign in for personalised tools</h3>
          <p style={{ color: 'var(--muted)', fontSize: '0.9rem', marginTop: 4 }}>
            Sign in with your mobile number to create requests, manage donor availability, book appointments, or view HemoPoints.
          </p>
          <button className="btn btn-primary btn-lg btn-block" onClick={() => navigate('/auth')}>
            <LogIn size={18} /> Sign In / Get Started
          </button>
        </div>
      )}

      {user && (
        <div className="card card-accent">
          <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--primary)', textTransform: 'uppercase', marginBottom: 8 }}>
            Switch Journey (Same Account)
          </div>
          {switchError && <div className="banner-error">{switchError}</div>}
          <MenuRow
            icon={Repeat}
            title={isDonor ? 'Switch to Blood Requester' : 'Switch to Voluntary Donor'}
            subtitle={
              isDonor
                ? 'Need blood for someone? Access request & donor search using this phone account.'
                : 'Want to donate blood too? Access donor booking, nearby needs & aftercare.'
            }
            badge={<span className="badge badge-red">{switchBusy ? 'Switching...' : 'Switch'}</span>}
            onClick={handleSwitchJourney}
          />
        </div>
      )}

      {user && (
        <div className="card">
          <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase', marginBottom: 10 }}>
            Your Account & Activity
          </div>
          <div className="menu-list">
            <MenuRow
              icon={Bell}
              title="Notifications"
              subtitle="In-app alerts and delivery updates"
              onClick={() => navigate('/notifications')}
            />
            {isDonor && (
              <>
                <MenuRow
                  icon={HeartPulse}
                  title="Aftercare & Recovery"
                  subtitle="Recovery checklist, hydration reminders, and symptom help"
                  onClick={() => navigate('/aftercare')}
                />
                <MenuRow
                  icon={History}
                  title="Donation History & Appointments"
                  subtitle="Track visits, reschedule, and check next eligibility date"
                  onClick={() => navigate('/my-donations')}
                />
                <MenuRow
                  icon={Award}
                  title="My HemoPoints & Certificates"
                  subtitle="View recognition badges, download or print PDF certificate"
                  onClick={() => navigate('/community')}
                />
                <MenuRow
                  icon={Shield}
                  title="Donor Privacy & Deferral Controls"
                  subtitle="Manage phone consent, discovery radius, and deferral status"
                  onClick={() => navigate('/donor-profile')}
                />
              </>
            )}
            <MenuRow
              icon={UserCog}
              title="Profile & Account Controls"
              subtitle="Display name, safety report, or account deactivation"
              onClick={() => navigate('/profile?tab=account')}
            />
          </div>
        </div>
      )}

      <div className="card">
        <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase', marginBottom: 10 }}>
          Directories & Verification
        </div>
        <div className="menu-list">
          <MenuRow
            icon={Building2}
            title="Blood Donation Centres"
            subtitle="Search regional blood banks and contact details"
            onClick={() => navigate('/discover?tab=banks')}
          />
          <MenuRow
            icon={QrCode}
            title="Verify Appreciation Certificate"
            subtitle="Verify a HEMOLINK QR certificate reference ID"
            onClick={() => navigate('/verify')}
          />
        </div>
      </div>

      <div className="card">
        <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase', marginBottom: 10 }}>
          Language & Session
        </div>
        <div className="field" style={{ marginBottom: user ? 14 : 0 }}>
          <label style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <Globe size={15} /> Language
          </label>
          <select className="select" value={lang} onChange={(e) => changeLanguage(e.target.value)}>
            <option value="en">English</option>
            <option value="hi">हिंदी (Hindi)</option>
          </select>
        </div>

        {user && (
        <div className="card card-accent">
          <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--primary)', textTransform: 'uppercase', marginBottom: 8 }}>
            Switch Journey (Same Account)
          </div>
          {switchError && <div className="banner-error">{switchError}</div>}
          <MenuRow
            icon={Repeat}
            title={isDonor ? 'Switch to Blood Requester' : 'Switch to Voluntary Donor'}
            subtitle={
              isDonor
                ? 'Need blood for someone? Access request & donor search using this phone account.'
                : 'Want to donate blood too? Access donor booking, nearby needs & aftercare.'
            }
            badge={<span className="badge badge-red">{switchBusy ? 'Switching...' : 'Switch'}</span>}
            onClick={handleSwitchJourney}
          />
        </div>
      )}

      {user && (
          <button
            type="button"
            className="btn btn-block"
            onClick={() => {
              logout();
              navigate('/');
            }}
          >
            <LogOut size={17} /> Sign Out
          </button>
        )}
      </div>

      <MedicalDisclaimer compact />
    </div>
  );
}
