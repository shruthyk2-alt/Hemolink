import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { HeroBanner } from '../components/CommonUI';

export default function DonorProfilePage({ embedded = false }) {
  const { user, meta, refreshUser } = useAuth();
  const navigate = useNavigate();

  const [fullName, setFullName] = useState('');
  const [phone, setPhone] = useState('');
  const [bloodGroup, setBloodGroup] = useState('B+');
  const [donorSex, setDonorSex] = useState('Unspecified');
  const [areaName, setAreaName] = useState('');
  const [lat, setLat] = useState(13.0285);
  const [lon, setLon] = useState(77.5697);
  const [isAvailable, setIsAvailable] = useState(true);
  const [lastDonationDate, setLastDonationDate] = useState('');
  const [consentDiscovery, setConsentDiscovery] = useState(true);
  const [consentContactShare, setConsentContactShare] = useState(false);
  const [notifyInApp, setNotifyInApp] = useState(true);
  const [notifySms, setNotifySms] = useState(true);
  const [isDeferred, setIsDeferred] = useState(false);
  const [deferralNote, setDeferralNote] = useState('');
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (user?.donor_profile) {
      const d = user.donor_profile;
      setFullName(user.full_name || '');
      setPhone(user.phone || '');
      setBloodGroup(d.blood_group || 'B+');
      setDonorSex(d.donor_sex || 'Unspecified');
      setAreaName(d.area_name || '');
      setLat(d.approx_lat ?? 13.0285);
      setLon(d.approx_lon ?? 77.5697);
      setIsAvailable(Boolean(d.is_available));
      setLastDonationDate(d.last_donation_date || '');
      setConsentDiscovery(Boolean(d.consent_discovery));
      setConsentContactShare(Boolean(d.consent_contact_share));
      setNotifyInApp(Boolean(d.notify_in_app));
      setNotifySms(Boolean(d.notify_sms));
      setIsDeferred(Boolean(d.is_deferred));
      setDeferralNote(d.deferral_note || '');
    }
  }, [user]);

  if (!user || user.role !== 'Blood Donor' || !user.donor_profile) {
    return (
      <div className="card">
        <p>Please sign in as a Voluntary Blood Donor to manage your profile and privacy controls.</p>
        <button className="btn btn-primary" onClick={() => navigate('/auth')}>Sign In</button>
      </div>
    );
  }

  const locMap = meta?.bengaluru_locations || {};
  const locKeys = Object.keys(locMap);

  const handleSave = async (e) => {
    e.preventDefault();
    setError('');
    setMsg('');
    setSaving(true);
    try {
      await api.updateDonorProfile({
        full_name: fullName,
        phone,
        blood_group: bloodGroup,
        area_name: areaName,
        lat: Number(lat),
        lon: Number(lon),
        is_available: isAvailable,
        last_donation_date: lastDonationDate || null,
        consent_discovery: consentDiscovery,
        consent_contact_share: consentContactShare,
        notify_in_app: notifyInApp,
        notify_sms: notifySms,
        donor_sex: donorSex,
        is_deferred: isDeferred,
        deferral_note: deferralNote || null,
      });
      await refreshUser();
      setMsg('Donor profile & privacy settings saved.');
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      {!embedded && (
        <HeroBanner
          title="Donor Profile & Privacy Controls"
          subtitle="Manage discovery consent, contact preferences, and eligibility safeguards"
        />
      )}
      {msg && <div className="banner-success">{msg}</div>}
      {error && <div className="banner-error">{error}</div>}

      <div className="card">
        <form onSubmit={handleSave}>
          <div className="form-grid">
            <div className="field">
              <label>Full Name</label>
              <input className="input" required value={fullName} onChange={(e) => setFullName(e.target.value)} />
            </div>
            <div className="field">
              <label>Phone Number (kept private unless consented)</label>
              <input className="input" required value={phone} onChange={(e) => setPhone(e.target.value)} />
            </div>
            <div className="field">
              <label>Blood Group (user-provided until verified at centre)</label>
              <select className="select" value={bloodGroup} onChange={(e) => setBloodGroup(e.target.value)}>
                {(meta?.blood_groups || ['B+']).map((bg) => (
                  <option key={bg} value={bg}>{bg}</option>
                ))}
              </select>
            </div>
            <div className="field">
              <label>Donor Sex (for NBTC 90/120-day interval guidance)</label>
              <select className="select" value={donorSex} onChange={(e) => setDonorSex(e.target.value)}>
                <option value="Unspecified">Prefer not to say (120-day reminder)</option>
                <option value="Male">Male (90-day NBTC interval)</option>
                <option value="Female">Female (120-day NBTC interval)</option>
              </select>
            </div>
            <div className="field">
              <label>Neighbourhood Preset</label>
              <select
                className="select"
                defaultValue=""
                onChange={(e) => {
                  const info = locMap[e.target.value];
                  if (info) {
                    setAreaName(info.area);
                    setLat(info.lat);
                    setLon(info.lon);
                  }
                }}
              >
                <option value="">-- Choose Area Preset --</option>
                {locKeys.map((k) => (
                  <option key={k} value={k}>{k}</option>
                ))}
              </select>
            </div>
            <div className="field">
              <label>General Locality Label (exact home address never shown)</label>
              <input className="input" required value={areaName} onChange={(e) => setAreaName(e.target.value)} />
            </div>
            <div className="field">
              <label>Last Donation Date</label>
              <input className="input" type="date" value={lastDonationDate} onChange={(e) => setLastDonationDate(e.target.value)} />
            </div>
          </div>

          <div style={{ marginTop: 10 }}>
            <label className="checkbox-row">
              <input type="checkbox" checked={isAvailable} onChange={(e) => setIsAvailable(e.target.checked)} disabled={isDeferred} />
              Currently available for voluntary blood donation
            </label>
            <label className="checkbox-row">
              <input type="checkbox" checked={consentDiscovery} onChange={(e) => setConsentDiscovery(e.target.checked)} />
              Consent to hyperlocal donor discovery (approximate zone only)
            </label>
            <label className="checkbox-row">
              <input type="checkbox" checked={consentContactShare} onChange={(e) => setConsentContactShare(e.target.checked)} />
              Allow sharing phone number only when I accept a request
            </label>
            <label className="checkbox-row">
              <input type="checkbox" checked={notifyInApp} onChange={(e) => setNotifyInApp(e.target.checked)} />
              Receive In-App emergency blood alerts
            </label>
            <label className="checkbox-row">
              <input type="checkbox" checked={notifySms} onChange={(e) => setNotifySms(e.target.checked)} />
              Receive SMS notifications (when gateway configured)
            </label>
          </div>

          <div style={{ marginTop: 14, paddingTop: 14, borderTop: '1px solid var(--border)' }}>
            <label className="checkbox-row">
              <input type="checkbox" checked={isDeferred} onChange={(e) => setIsDeferred(e.target.checked)} />
              <strong>I have been advised of a temporary or permanent deferral by a donation centre</strong>
            </label>
            {isDeferred && (
              <div className="field" style={{ marginTop: 8 }}>
                <label>Deferral Note (private to your profile)</label>
                <input
                  className="input"
                  value={deferralNote}
                  onChange={(e) => setDeferralNote(e.target.value)}
                  placeholder="Optional note or centre follow-up date"
                />
              </div>
            )}
          </div>

          <button className="btn btn-primary" type="submit" disabled={saving} style={{ marginTop: 12 }}>
            {saving ? 'Saving...' : 'Save Donor Profile'}
          </button>
        </form>
      </div>
    </div>
  );
}
