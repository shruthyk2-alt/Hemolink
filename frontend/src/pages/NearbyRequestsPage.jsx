import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { CalendarHeart, HeartHandshake } from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { EmptyState, HeroBanner, LoadingState, StatusBadge } from '../components/CommonUI';

export default function NearbyRequestsPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [alerts, setAlerts] = useState([]);
  const [expandedId, setExpandedId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');

  const loadAlerts = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await api.getNotifications();
      const raw = res.notifications || [];
      const seen = new Set();
      const deduped = [];
      raw.forEach((n) => {
        if (n.channel === 'In-App' && !seen.has(n.request_id)) {
          seen.add(n.request_id);
          deduped.push(n);
        }
      });
      setAlerts(deduped);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (user?.role === 'Blood Donor') loadAlerts();
  }, [user]);

  if (!user || user.role !== 'Blood Donor') {
    return (
      <div className="flow-container">
        <div className="card">
          <h2 style={{ marginTop: 0 }}>Nearby Blood Requests</h2>
          <p style={{ color: 'var(--muted)' }}>Sign in with your Voluntary Blood Donor account to view requests near you.</p>
          <button className="btn btn-primary btn-lg" onClick={() => navigate('/auth')}>
            Continue with Phone Number
          </button>
        </div>
      </div>
    );
  }

  const respond = async (reqId, status) => {
    setMsg('');
    setError('');
    try {
      const res = await api.respondToRequest(reqId, {
        response_status: status,
        consent_share_contact: status === 'Interested' ? Boolean(user.donor_profile?.consent_contact_share) : false,
        donor_note: status === 'Interested' ? 'Accepted from Nearby Requests' : 'Declined — not available right now',
      });
      if (status === 'Interested') {
        const hpNotice = res.hp_awarded > 0 ? ` +${res.hp_awarded} HP earned! (Balance: ${res.total_points} HP)` : '';
        setMsg(`Your response has been sent for Request #${reqId}.${hpNotice}`);
      } else {
        setMsg(`Declined Request #${reqId}.`);
      }
      await loadAlerts();
    } catch (e) {
      setError(e.message);
    }
  };

  return (
    <div className="flow-container">
      <HeroBanner
        title="Nearby Blood Requests"
        subtitle="Voluntary alerts matched to your blood group and area"
      />

      {msg && <div className="banner-success">{msg}</div>}
      {error && <div className="banner-error">{error}</div>}

      {loading ? (
        <LoadingState label="Checking nearby blood requests..." />
      ) : alerts.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={HeartHandshake}
            title="No nearby requests right now"
            description="We'll notify you if a hospital or family nearby matches your blood group. You can also plan a centre visit anytime."
            actionLabel="Book Donation Visit"
            onAction={() => navigate('/donate-blood')}
            secondaryLabel="Back to Donor Home"
            onSecondary={() => navigate('/donor-dashboard')}
          />
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {alerts.map((a) => {
            const isClosed = ['Fulfilled', 'Closed'].includes(a.request_status);
            return (
              <div key={a.id} className="card" style={{ marginBottom: 0 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 8 }}>
                  <div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                      <span className="badge badge-red">{a.blood_group}</span>
                      <strong>{a.component} • {a.units_required} unit(s)</strong>
                      <StatusBadge status={a.request_status} friendly />
                    </div>
                    <div style={{ fontSize: '0.9rem', fontWeight: 600, marginTop: 6 }}>{a.hospital_name}</div>
                    <div style={{ fontSize: '0.84rem', color: 'var(--muted)', marginTop: 2 }}>
                      ~{a.distance_km} km away • {a.urgency}
                    </div>
                  </div>

                  {a.response_status && <StatusBadge status={a.response_status} />}
                </div>

                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 12 }}>
                  {!a.response_status && !isClosed && (
                    <>
                      <button className="btn btn-primary" style={{ flex: 1 }} onClick={() => respond(a.request_id, 'Interested')}>
                        I Can Donate
                      </button>
                      <button className="btn" onClick={() => respond(a.request_id, 'Declined')}>
                        Not Available
                      </button>
                    </>
                  )}
                  <button
                    type="button"
                    className="btn btn-sm"
                    onClick={() => setExpandedId(expandedId === a.id ? null : a.id)}
                  >
                    {expandedId === a.id ? 'Hide Details' : 'Details'}
                  </button>
                </div>

                {expandedId === a.id && (
                  <div className="disclosure-panel" style={{ fontSize: '0.86rem' }}>
                    <div><strong>Hospital Location:</strong> {a.location_label}</div>
                    {a.message && <div style={{ marginTop: 4 }}>{a.message}</div>}
                    <div style={{ color: 'var(--muted)', marginTop: 6 }}>
                      Phone sharing is{' '}
                      <strong>{user.donor_profile?.consent_contact_share ? 'enabled when you accept' : 'masked by your privacy settings'}</strong>.
                    </div>
                  </div>
                )}
              </div>
            );
          })}

          <div className="card" style={{ marginTop: 4, display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
            <span style={{ fontSize: '0.88rem', color: 'var(--muted)' }}>Prefer to donate at a scheduled time?</span>
            <button className="btn btn-sm" onClick={() => navigate('/donate-blood')}>
              <CalendarHeart size={15} /> Book Centre Visit
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
