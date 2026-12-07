import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { useI18n } from '../context/I18nContext';
import AftercareSection from '../components/AftercareSection';
import { HeroBanner, MetricCard } from '../components/CommonUI';
import DonorProfilePage from './DonorProfilePage';

export default function ProfilePage() {
  const { user, updatePreferences, deactivateAccount, logout } = useAuth();
  const { lang, changeLanguage } = useI18n();
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();

  const isDonor = user?.role === 'Blood Donor';
  const defaultTab = isDonor ? (searchParams.get('tab') || 'aftercare') : 'account';
  const [tab, setTab] = useState(defaultTab);
  const [history, setHistory] = useState([]);
  const [eligibility, setEligibility] = useState(null);

  const [displayName, setDisplayName] = useState('');
  const [reportReason, setReportReason] = useState('');
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    const qTab = searchParams.get('tab');
    if (qTab) setTab(qTab);
  }, [searchParams]);

  useEffect(() => {
    if (user) setDisplayName(user.full_name || '');
    if (isDonor) {
      api.getAftercareOverview().then((res) => {
        setHistory(res.history || []);
        setEligibility(res.eligibility || null);
      }).catch(() => {});
    }
  }, [user, isDonor]);

  if (!user) {
    return (
      <div className="card">
        <p>Please sign in to view your profile and account settings.</p>
        <button className="btn btn-primary" onClick={() => navigate('/auth')}>Sign In</button>
      </div>
    );
  }

  const handleSaveAccount = async (e) => {
    e.preventDefault();
    setMsg('');
    setError('');
    try {
      await updatePreferences({ full_name: displayName, language_pref: lang });
      setMsg('Account preferences updated.');
    } catch (err) {
      setError(err.message);
    }
  };

  const handleSubmitReport = async (e) => {
    e.preventDefault();
    if (!reportReason.trim()) return;
    setMsg('');
    setError('');
    try {
      await api.submitMisuseReport({ target_type: 'platform', reason: reportReason });
      setReportReason('');
      setMsg('Safety / misuse report submitted for Administrator review.');
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDeactivate = async () => {
    if (!window.confirm('Are you sure you want to deactivate your account and withdraw all donor consent?')) return;
    await deactivateAccount();
    navigate('/');
  };

  const switchTab = (next) => {
    setTab(next);
    setSearchParams({ tab: next });
  };

  return (
    <div>
      <HeroBanner
        title="My Profile & Care"
        subtitle={`${user.full_name} • ${user.role}`}
      />
      {msg && <div className="banner-success">{msg}</div>}
      {error && <div className="banner-error">{error}</div>}

      <div className="tabs">
        {isDonor && (
          <>
            <button className={`tab-btn ${tab === 'aftercare' ? 'active' : ''}`} onClick={() => switchTab('aftercare')}>
              Aftercare & Recovery
            </button>
            <button className={`tab-btn ${tab === 'history' ? 'active' : ''}`} onClick={() => switchTab('history')}>
              Donation History & Eligibility
            </button>
            <button className={`tab-btn ${tab === 'donor' ? 'active' : ''}`} onClick={() => switchTab('donor')}>
              Donor Profile & Privacy
            </button>
          </>
        )}
        <button className={`tab-btn ${tab === 'account' ? 'active' : ''}`} onClick={() => switchTab('account')}>
          Account & Privacy Controls
        </button>
      </div>

      {isDonor && tab === 'aftercare' && <AftercareSection />}

      {isDonor && tab === 'history' && (
        <div>
          {eligibility && (
            <div className="grid-3">
              <MetricCard label="Verified Donations" value={history.length} subtext="Hospital-confirmed records" />
              <MetricCard label="Next Estimated Date" value={eligibility.estimated_eligible_date || 'Eligible for Screening'} subtext={eligibility.component} />
              <MetricCard label="Days Remaining" value={eligibility.days_remaining} subtext="Informational estimate only" />
            </div>
          )}
          <div className="banner-info" style={{ fontSize: '0.84rem' }}>
            {eligibility?.note || 'Only qualified donation-centre staff can confirm medical eligibility.'}
          </div>
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Verified Donation History</h3>
            {history.length === 0 ? (
              <p style={{ color: 'var(--muted)' }}>No verified donations recorded yet.</p>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Donation Centre</th>
                      <th>Blood Group</th>
                      <th>Component</th>
                      <th>Units</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {history.map((h) => (
                      <tr key={h.id}>
                        <td>{h.donation_date}</td>
                        <td>{h.hospital_name}</td>
                        <td><strong>{h.blood_group}</strong></td>
                        <td>{h.component}</td>
                        <td>{h.units_donated}</td>
                        <td><span className="badge badge-green">Verified</span></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>
      )}

      {isDonor && tab === 'donor' && <DonorProfilePage embedded />}

      {tab === 'account' && (
        <div className="grid-2">
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Account Preferences</h3>
            <form onSubmit={handleSaveAccount}>
              <div className="field">
                <label>Display Name</label>
                <input className="input" required value={displayName} onChange={(e) => setDisplayName(e.target.value)} />
              </div>
              <div className="field">
                <label>Registered Phone</label>
                <input className="input" disabled value={user.phone || ''} />
              </div>
              <div className="field">
                <label>Interface Language</label>
                <select className="select" value={lang} onChange={(e) => changeLanguage(e.target.value)}>
                  <option value="en">English</option>
                  <option value="hi">हिंदी (Hindi)</option>
                </select>
              </div>
              <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                <button className="btn btn-primary" type="submit">Save Preferences</button>
                <button className="btn" type="button" onClick={() => { logout(); navigate('/'); }}>Sign Out</button>
              </div>
            </form>
          </div>

          <div>
            <div className="card">
              <h3 style={{ marginTop: 0 }}>Report Safety Issue or Misuse</h3>
              <form onSubmit={handleSubmitReport}>
                <div className="field">
                  <label>Describe issue (spam, inaccurate listing, or harassment)</label>
                  <textarea
                    className="textarea"
                    rows={2}
                    value={reportReason}
                    onChange={(e) => setReportReason(e.target.value)}
                    placeholder="Provide details for our moderation team..."
                  />
                </div>
                <button className="btn btn-sm" type="submit">Submit Safety Report</button>
              </form>
            </div>

            <div className="card">
              <h3 style={{ marginTop: 0, color: 'var(--primary)' }}>Privacy & Account Deletion</h3>
              <p style={{ fontSize: '0.86rem', color: 'var(--muted)', marginTop: 0 }}>
                Deactivating your account immediately removes you from donor discovery, disables notifications, and revokes contact-sharing consent.
              </p>
              <button type="button" className="btn btn-sm" onClick={handleDeactivate} style={{ color: 'var(--primary-dark)', borderColor: '#e4bfc6' }}>
                Deactivate My Account
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
