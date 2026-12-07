import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bell, ChevronDown, ChevronUp, RefreshCw } from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { EmptyState, HeroBanner, LoadingState, StatusBadge } from '../components/CommonUI';

export default function NotificationsPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [notifications, setNotifications] = useState([]);
  const [smsCfg, setSmsCfg] = useState(null);
  const [showGateway, setShowGateway] = useState(false);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      const [nRes, cfgRes] = await Promise.all([api.getNotifications(), api.getSmsConfig()]);
      setNotifications(nRes.notifications || []);
      setSmsCfg(cfgRes);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (user) loadData();
  }, [user]);

  if (!user) {
    return (
      <div className="flow-container">
        <div className="card">
          <h2 style={{ marginTop: 0 }}>Notifications</h2>
          <p style={{ color: 'var(--muted)' }}>Sign in to view your HEMOLINK alerts and updates.</p>
          <button className="btn btn-primary btn-lg" onClick={() => navigate('/auth')}>Sign In</button>
        </div>
      </div>
    );
  }

  const handleMarkRead = async (id) => {
    try {
      await api.markNotificationRead(id);
      loadData();
    } catch (e) {
      setError(e.message);
    }
  };

  const handleRespond = async (reqId, status) => {
    setMsg('');
    setError('');
    try {
      const res = await api.respondToRequest(reqId, {
        response_status: status,
        consent_share_contact: status === 'Interested' ? Boolean(user.donor_profile?.consent_contact_share) : false,
        donor_note: `Responded (${status}) from Notifications`,
      });
      const hpNotice = res.hp_awarded > 0 ? ` +${res.hp_awarded} HP earned! (Balance: ${res.total_points} HP)` : '';
      setMsg(`Response "${status}" saved for Request #${reqId}.${hpNotice}`);
      loadData();
    } catch (e) {
      setError(e.message);
    }
  };

  const handleRetryFailed = async () => {
    setMsg('');
    setError('');
    try {
      const res = await api.retryFailedSms();
      setMsg(`Retried ${res.retried} failed SMS log(s): ${res.succeeded} succeeded, ${res.still_failed} still failed.`);
      loadData();
    } catch (e) {
      setError(e.message);
    }
  };

  return (
    <div className="flow-container">
      <HeroBanner
        title="Notifications"
        subtitle={user.role === 'Blood Donor' ? 'Blood alerts and responses' : 'Alert delivery updates for your requests'}
      />
      {msg && <div className="banner-success">{msg}</div>}
      {error && <div className="banner-error">{error}</div>}

      {loading ? (
        <LoadingState label="Loading notifications..." />
      ) : notifications.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={Bell}
            title="All caught up"
            description="No notifications right now. Important request updates will appear here."
            actionLabel="Back to Home"
            onAction={() => navigate(user.role === 'Blood Donor' ? '/donor-dashboard' : '/dashboard')}
          />
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10, marginBottom: 14 }}>
          {notifications.map((n) => (
            <div key={n.id} className="card" style={{ marginBottom: 0 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 8 }}>
                <div>
                  <strong>#{n.request_id} ({n.blood_group}) — {n.hospital_name}</strong>
                  <div style={{ fontSize: '0.84rem', color: 'var(--muted)', marginTop: 3 }}>
                    {user.role !== 'Blood Donor' ? `${n.donor_name} • ` : ''}
                    {n.channel} • {String(n.sent_at || '').slice(0, 16).replace('T', ' ')}
                  </div>
                </div>
                <StatusBadge status={n.delivery_status} />
              </div>

              {user.role === 'Blood Donor' && (
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 10 }}>
                  {!n.is_read && (
                    <button className="btn btn-sm" onClick={() => handleMarkRead(n.id)}>Mark Read</button>
                  )}
                  {!n.response_status && n.channel === 'In-App' && (
                    <>
                      <button className="btn btn-sm btn-primary" onClick={() => handleRespond(n.request_id, 'Interested')}>
                        I Can Donate
                      </button>
                      <button className="btn btn-sm" onClick={() => handleRespond(n.request_id, 'Declined')}>
                        Not Now
                      </button>
                    </>
                  )}
                  {n.response_status && <StatusBadge status={n.response_status} />}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {smsCfg && (
        <div className="card">
          <button
            type="button"
            className="disclosure-btn"
            onClick={() => setShowGateway((v) => !v)}
            aria-expanded={showGateway}
          >
            <span>SMS Delivery & Gateway Details</span>
            {showGateway ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
          </button>
          {showGateway && (
            <div className="disclosure-panel" style={{ fontSize: '0.85rem' }}>
              <div>
                <strong>Mode:</strong>{' '}
                {smsCfg.provider === 'Mock' || (!smsCfg.twilio_configured && !smsCfg.msg91_configured)
                  ? 'Local Demonstration Mode ("Delivered (Mock)" entries are simulated).'
                  : `Live Provider (${smsCfg.provider}).`}
              </div>
              {user.role === 'Blood Requester' && (
                <button className="btn btn-sm" style={{ marginTop: 10 }} onClick={handleRetryFailed}>
                  <RefreshCw size={14} /> Retry Failed SMS
                </button>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
