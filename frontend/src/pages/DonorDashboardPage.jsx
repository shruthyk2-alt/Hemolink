import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  Award,
  BellOff,
  BellRing,
  CalendarHeart,
  CheckCircle2,
  HeartHandshake,
  HeartPulse,
} from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { EmptyState, LoadingState, MedicalDisclaimer, StatusBadge } from '../components/CommonUI';
import MarkDonationDoneCard from '../components/MarkDonationDoneCard';

export default function DonorDashboardPage() {
  const { user, refreshUser, updatePreferences, switchJourney } = useAuth();
  const navigate = useNavigate();
  const [hp, setHp] = useState(null);
  const [notifs, setNotifs] = useState([]);
  const [appointments, setAppointments] = useState([]);
  const [aftercare, setAftercare] = useState(null);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');

  const loadData = async (silent = false) => {
    if (!silent) setLoading(true);
    try {
      const [hpRes, nRes, acRes, aRes] = await Promise.all([
        api.getMyHemoPoints(),
        api.getNotifications(),
        api.getAftercareOverview(),
        api.listAppointments(),
      ]);
      setHp(hpRes);
      setNotifs(nRes.notifications || []);
      setAftercare(acRes);
      setAppointments(aRes.appointments || []);
    } catch (e) {
      setError(e.message);
    } finally {
      if (!silent) setLoading(false);
    }
  };

  useEffect(() => {
    if (user?.role === 'Blood Donor') loadData();
  }, [user]);

  if (!user || user.role !== 'Blood Donor' || !user.donor_profile) {
    return (
      <div className="flow-container">
        <div className="card">
          <h2 style={{ marginTop: 0 }}>Sign in as a Voluntary Blood Donor</h2>
          <p style={{ color: 'var(--muted)' }}>
            Access centre appointments, nearby urgent requests, aftercare, and your HemoPoints certificate.
          </p>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            <button className="btn btn-primary btn-lg" onClick={() => navigate('/auth')}>Get Started</button>
            <button className="btn btn-lg" onClick={() => navigate('/donate-blood')}>Browse Centres</button>
          </div>
        </div>
      </div>
    );
  }

  const donor = user.donor_profile;
  const paused = Boolean(user.notifications_paused);
  const isDeferred = Boolean(donor.is_deferred);

  const toggleAvailability = async () => {
    setError('');
    setMsg('');
    try {
      await api.updateDonorProfile({
        full_name: user.full_name,
        phone: user.phone,
        blood_group: donor.blood_group,
        area_name: donor.area_name,
        lat: Number(donor.approx_lat),
        lon: Number(donor.approx_lon),
        is_available: !donor.is_available,
        last_donation_date: donor.last_donation_date,
        consent_discovery: Boolean(donor.consent_discovery),
        consent_contact_share: Boolean(donor.consent_contact_share),
        notify_in_app: Boolean(donor.notify_in_app),
        notify_sms: Boolean(donor.notify_sms),
        donor_sex: donor.donor_sex || 'Unspecified',
        is_deferred: isDeferred,
        deferral_note: donor.deferral_note || null,
      });
      await refreshUser();
      setMsg(`You are now ${!donor.is_available ? 'Available for requests' : 'Paused from discovery'}.`);
    } catch (e) {
      setError(e.message);
    }
  };

  const togglePauseNotifications = async () => {
    setError('');
    setMsg('');
    try {
      await updatePreferences({ notifications_paused: !paused });
      setMsg(!paused ? 'Request alerts paused.' : 'Request alerts resumed.');
    } catch (e) {
      setError(e.message);
    }
  };

  const respond = async (reqId, status) => {
    setError('');
    setMsg('');
    try {
      const res = await api.respondToRequest(reqId, {
        response_status: status,
        consent_share_contact: status === 'Interested' ? Boolean(donor.consent_contact_share) : false,
        donor_note: status === 'Interested' ? 'Accepted from Donor Home' : 'Not available right now',
      });
      if (typeof res.total_points === 'number') {
        setHp((prev) => ({
          ...(prev || {}),
          total_points: res.total_points,
          tier: res.tier || prev?.tier,
        }));
      }
      if (status === 'Interested') {
        const hpNotice = res.hp_awarded > 0 ? ` +${res.hp_awarded} HP earned! (Balance: ${res.total_points} HP)` : '';
        setMsg(`Thank you — response sent for Request #${reqId}.${hpNotice}`);
      } else {
        setMsg(`Declined Request #${reqId}.`);
      }
      await loadData(true);
    } catch (e) {
      setError(e.message);
    }
  };

  const inAppAlerts = [];
  const seenReq = new Set();
  notifs.forEach((n) => {
    if (n.channel === 'In-App' && !seenReq.has(n.request_id)) {
      seenReq.add(n.request_id);
      inAppAlerts.push(n);
    }
  });

  const activeAlerts = inAppAlerts.filter((a) => !a.response_status && !['Fulfilled', 'Closed'].includes(a.request_status));
  const upcomingAppointments = appointments.filter((a) => !['Cancelled', 'Completed'].includes(a.status));
  const elig = aftercare?.eligibility;
  const historyCount = aftercare?.history?.length || 0;

  return (
    <div>
      {msg && <div className="banner-success">{msg}</div>}
      {error && <div className="banner-error">{error}</div>}
      {isDeferred && (
        <div className="banner-warning">
          <strong>Deferral Active:</strong> You are temporarily excluded from donor searches and booking until cleared by a donation centre.
        </div>
      )}

      {/* 1. Visually Prioritised Primary Action Hero */}
      <div className="action-hero">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
              <span style={{ fontSize: '0.78rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: 1, opacity: 0.88 }}>
                Welcome, {user.full_name} • {donor.blood_group} ({donor.area_name})
              </span>
              <button
                type="button"
                onClick={async () => {
                  try {
                    await switchJourney('Blood Requester');
                    navigate('/dashboard');
                  } catch (e) {
                    setError(e.message);
                  }
                }}
                style={{
                  background: 'rgba(255,255,255,0.16)',
                  border: '1px solid rgba(255,255,255,0.32)',
                  color: '#fff',
                  borderRadius: 999,
                  padding: '4px 11px',
                  fontSize: '0.76rem',
                  fontWeight: 600,
                  cursor: 'pointer',
                  fontFamily: 'inherit',
                }}
              >
                Need blood instead? Switch →
              </button>
            </div>
            <h1 style={{ fontSize: '1.65rem', marginTop: 4 }}>Ready to donate blood?</h1>
            <p>Book a planned centre visit in 6 quick steps, or respond to a patient need near you.</p>
          </div>
          {upcomingAppointments[0] && (
            <div style={{ background: 'rgba(255,255,255,0.16)', padding: '10px 14px', borderRadius: 12, fontSize: '0.85rem' }}>
              <strong>Next Visit:</strong> {upcomingAppointments[0].centre_name}
              <div>{upcomingAppointments[0].preferred_date} • {upcomingAppointments[0].status}</div>
            </div>
          )}
        </div>

        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginTop: 18 }}>
          <button className="btn btn-lg btn-hero" onClick={() => navigate('/donate-blood')}>
            <CalendarHeart size={19} /> Donate Blood / Book Appointment
          </button>
          <button className="btn btn-lg btn-hero-ghost" onClick={() => navigate('/nearby-requests')}>
            <HeartHandshake size={19} /> Nearby Blood Requests ({activeAlerts.length})
          </button>
        </div>
      </div>

      {/* Compact Availability Control Strip */}
      <div className="card" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12, padding: '14px 18px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <CheckCircle2 size={20} color={donor.is_available ? '#27845B' : '#777777'} />
          <div>
            <div style={{ fontWeight: 700, fontSize: '0.94rem' }}>
              Donor Discovery: {donor.is_available ? 'Available' : 'Paused'}
            </div>
            <div style={{ fontSize: '0.82rem', color: 'var(--muted)' }}>
              Turn off anytime if you cannot take urgent requests.
            </div>
          </div>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button
            className={`btn btn-sm ${donor.is_available ? '' : 'btn-success'}`}
            onClick={toggleAvailability}
            disabled={isDeferred}
          >
            {donor.is_available ? 'Pause Availability' : 'Mark Available'}
          </button>
          <button className="btn btn-sm" onClick={togglePauseNotifications}>
            {paused ? <BellRing size={15} /> : <BellOff size={15} />}
            {paused ? 'Resume Alerts' : 'Pause Alerts'}
          </button>
        </div>
      </div>

      {/* Quick Post-Donation Action (+10 HP & Certificate + Optional Community Photo) */}
      <MarkDonationDoneCard
        appointments={appointments}
        compact
        onCompleted={async () => {
          await refreshUser();
          await loadData(true);
        }}
      />

      {loading ? (
        <LoadingState label="Loading your donor summary..." />
      ) : (
        <>
          {/* 2. Nearby Blood Requests */}
          <div className="card">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8, marginBottom: 12 }}>
              <div>
                <h2 style={{ margin: 0, fontSize: '1.15rem' }}>Nearby Blood Requests</h2>
                <div style={{ fontSize: '0.84rem', color: 'var(--muted)' }}>
                  Responding is always voluntary. Declining never penalises your profile.
                </div>
              </div>
              <button className="btn btn-sm" onClick={() => navigate('/nearby-requests')}>
                See All ({inAppAlerts.length}) <ArrowRight size={15} />
              </button>
            </div>

            {inAppAlerts.length === 0 ? (
              <EmptyState
                icon={HeartHandshake}
                title="No nearby urgent requests right now"
                description="Want to donate soon anyway? Book a planned visit at a nearby donation centre."
                actionLabel="Find a Donation Centre"
                onAction={() => navigate('/donate-blood')}
              />
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {inAppAlerts.slice(0, 3).map((a) => (
                  <div key={a.id} style={{ padding: 14, borderRadius: 12, background: 'var(--bg)', border: '1px solid var(--border)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
                      <div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                          <span className="badge badge-red">{a.blood_group}</span>
                          <strong>{a.component} • {a.units_required} unit(s)</strong>
                          <StatusBadge status={a.request_status} friendly />
                        </div>
                        <div style={{ fontSize: '0.86rem', color: 'var(--muted)', marginTop: 4 }}>
                          {a.hospital_name} • ~{a.distance_km} km away • {a.urgency}
                        </div>
                      </div>

                      <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
                        {a.response_status ? (
                          <StatusBadge status={a.response_status} />
                        ) : ['Fulfilled', 'Closed'].includes(a.request_status) ? (
                          <span className="badge badge-gray">Closed</span>
                        ) : (
                          <>
                            <button className="btn btn-sm btn-primary" onClick={() => respond(a.request_id, 'Interested')}>
                              I Can Donate
                            </button>
                            <button className="btn btn-sm" onClick={() => respond(a.request_id, 'Declined')}>
                              Not Now
                            </button>
                          </>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* 3 & 4. My Donation History & Aftercare + My HemoPoints & Certificates */}
          <div className="grid-2">
            <div className="card" style={{ marginBottom: 0, display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
              <div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
                  <HeartPulse size={22} color="#842536" />
                  <h2 style={{ margin: 0, fontSize: '1.15rem' }}>My Donation History & Aftercare</h2>
                </div>
                <p style={{ fontSize: '0.88rem', color: 'var(--muted)', margin: '0 0 12px' }}>
                  <strong>{historyCount}</strong> verified donation(s) • Next screening estimate:{' '}
                  <strong>{elig?.is_deferred ? 'Deferred' : (elig?.estimated_eligible_date || 'Ready for screening')}</strong>
                </p>
              </div>
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <button className="btn btn-primary" style={{ flex: 1 }} onClick={() => navigate('/my-donations')}>
                  Donations & Visits
                </button>
                <button className="btn" style={{ flex: 1 }} onClick={() => navigate('/aftercare')}>
                  Aftercare Care
                </button>
              </div>
            </div>

            <div className="card" style={{ marginBottom: 0, display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
              <div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
                  <Award size={22} color="#842536" />
                  <h2 style={{ margin: 0, fontSize: '1.15rem' }}>My HemoPoints & Certificates</h2>
                </div>
                <p style={{ fontSize: '0.88rem', color: 'var(--muted)', margin: '0 0 12px' }}>
                  Balance: <strong>{hp?.total_points ?? 0} HP</strong> ({hp?.tier?.badge} {hp?.tier?.name || 'Donor'}) — View recognition & downloadable QR certificate.
                </p>
              </div>
              <button className="btn btn-block" onClick={() => navigate('/community')}>
                Open Community, HP & Certificate <ArrowRight size={16} />
              </button>
            </div>
          </div>
        </>
      )}

      <MedicalDisclaimer compact />
    </div>
  );
}
