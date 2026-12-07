import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Expand, PlusCircle, Send, XCircle } from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { EmptyState, HeroBanner, LoadingState, MedicalDisclaimer, MetricCard, STATUS_DISPLAY, StatusBadge } from '../components/CommonUI';

export default function RequestTrackingPage() {
  const { user, switchJourney } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();

  const [requests, setRequests] = useState([]);
  const [selectedId, setSelectedId] = useState(Number(searchParams.get('id')) || 0);
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');

  const loadList = async () => {
    setLoading(true);
    try {
      const res = await api.listRequests();
      const list = res.requests || [];
      setRequests(list);
      if (list.length > 0 && !selectedId) {
        setSelectedId(list[0].id);
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const loadDetail = async (id) => {
    if (!id) return;
    setError('');
    try {
      const res = await api.getRequestDetail(id);
      setDetail(res);
    } catch (e) {
      setError(e.message);
    }
  };

  useEffect(() => {
    if (user && user.role !== 'Blood Donor') loadList();
  }, [user]);

  useEffect(() => {
    if (selectedId && user && user.role !== 'Blood Donor') loadDetail(selectedId);
  }, [selectedId, user]);

  if (!user) {
    return (
      <div className="flow-container">
        <div className="card">
          <h2 style={{ marginTop: 0 }}>Track My Requests</h2>
          <p style={{ color: 'var(--muted)' }}>Sign in to track your submitted blood requests and donor responses.</p>
          <button className="btn btn-primary btn-lg" onClick={() => navigate('/auth')}>Continue with Phone</button>
        </div>
      </div>
    );
  }

  if (user.role === 'Blood Donor') {
    return (
      <div className="flow-container">
        <div className="card">
          <p>Switch to Requester view on your account to track your patient blood requests, or check incoming alerts.</p>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            <button
              className="btn btn-primary btn-lg"
              onClick={async () => {
                try {
                  await switchJourney('Blood Requester');
                } catch (e) {
                  setError(e.message);
                }
              }}
            >
              Switch to Requester View
            </button>
            <button className="btn btn-lg" onClick={() => navigate('/nearby-requests')}>
              Open Nearby Requests
            </button>
          </div>
        </div>
      </div>
    );
  }

  const handleEscalate = async () => {
    setMsg('');
    setError('');
    try {
      const res = await api.escalateRequest(selectedId, { force: true, notify_new_matches: true });
      setMsg(res.escalated ? `Search expanded to ${res.new_radius_km} km.` : res.reason);
      await loadList();
      await loadDetail(selectedId);
    } catch (e) {
      setError(e.message);
    }
  };

  const handleNotify = async () => {
    setMsg('');
    setError('');
    try {
      const res = await api.notifyRequest(selectedId, false);
      setMsg(`Sent ${res.sent_in_app} in-app, ${res.sent_sms} SMS alert(s).`);
      await loadDetail(selectedId);
    } catch (e) {
      setError(e.message);
    }
  };

  const handleCloseRequest = async (reason) => {
    setMsg('');
    setError('');
    try {
      await api.updateRequestStatus(selectedId, {
        new_status: 'Closed',
        closed_reason: reason,
      });
      setMsg(`Request #${selectedId} closed. Donor alerts stopped.`);
      await loadList();
      await loadDetail(selectedId);
    } catch (e) {
      setError(e.message);
    }
  };

  const req = detail?.request;
  const snap = detail?.snapshot;
  const matches = detail?.matches || [];
  const coordinatingCount = matches.filter((m) => ['Coordinating', 'Completed'].includes(m.response_status)).length;
  const isFinalized = req && ['Fulfilled', 'Closed'].includes(req.status);

  return (
    <div>
      <HeroBanner
        title="Track My Requests"
        subtitle="See interested donors, expand search distance, or close requests once blood is arranged"
      />

      {msg && <div className="banner-success">{msg}</div>}
      {error && <div className="banner-error">{error}</div>}

      {loading && requests.length === 0 ? (
        <LoadingState label="Loading your requests..." />
      ) : requests.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={PlusCircle}
            title="You have no blood requests yet"
            description="Create a guided 6-step blood request whenever a patient needs matching donors."
            actionLabel="Create Blood Request"
            onAction={() => navigate('/create-request')}
            secondaryLabel="Browse Donors"
            onSecondary={() => navigate('/discover')}
          />
        </div>
      ) : (
        <>
          <div className="card" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'end', flexWrap: 'wrap', gap: 12 }}>
            <div className="field" style={{ marginBottom: 0, flex: 1, minWidth: 220 }}>
              <label>Selected Request</label>
              <select
                className="select"
                value={selectedId || ''}
                onChange={(e) => {
                  const id = Number(e.target.value);
                  setSelectedId(id);
                  setSearchParams({ id: String(id) });
                }}
              >
                {requests.map((r) => (
                  <option key={r.id} value={r.id}>
                    #{r.id} — {r.blood_group} ({r.component}) • {r.hospital_name} [{STATUS_DISPLAY[r.status] || r.status}]
                  </option>
                ))}
              </select>
            </div>
            <button className="btn btn-primary" onClick={() => navigate('/create-request')}>
              <PlusCircle size={16} /> New Request
            </button>
          </div>

          {req && snap && (
            <>
              <div className="grid-4">
                <MetricCard label="Potential Donors" value={snap.potential_donors_found} subtext={`Within ${snap.current_radius_km} km`} />
                <MetricCard label="Contacted" value={snap.donors_notified} subtext="Alerts sent" />
                <MetricCard label="Interested" value={snap.interested_donors} subtext="Voluntary replies" />
                <MetricCard label="Coordinating" value={req.status === 'Fulfilled' ? 'Confirmed' : coordinatingCount} subtext={STATUS_DISPLAY[req.status] || req.status} />
              </div>

              <div className="card card-accent">
                <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
                  <div>
                    <h2 style={{ margin: 0, fontSize: '1.2rem' }}>
                      Request #{req.id} — {req.blood_group} ({req.units_required} unit{req.units_required > 1 ? 's' : ''})
                    </h2>
                    <div style={{ fontSize: '0.88rem', color: 'var(--muted)', marginTop: 4 }}>
                      {req.hospital_name} • {req.urgency}
                    </div>
                    <div style={{ marginTop: 8, display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                      <StatusBadge status={req.status} friendly />
                      <span className="badge badge-blue">Radius: {snap.current_radius_km} km</span>
                    </div>
                  </div>

                  {!isFinalized && (
                    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
                      <button className="btn btn-sm btn-primary" onClick={handleEscalate} disabled={!snap.next_radius_km}>
                        <Expand size={14} /> Expand {snap.next_radius_km ? `to ${snap.next_radius_km} km` : '(Max)'}
                      </button>
                      <button className="btn btn-sm" onClick={handleNotify}>
                        <Send size={14} /> Notify Matches
                      </button>
                      <button className="btn btn-sm" onClick={() => handleCloseRequest('Closed by requester (arranged with hospital).')}>
                        <XCircle size={14} /> Close Request
                      </button>
                    </div>
                  )}
                </div>
              </div>

              <div className="card">
                <h3 style={{ marginTop: 0 }}>Matched Potential Donors ({matches.length})</h3>
                {matches.length === 0 ? (
                  <EmptyState
                    icon={Expand}
                    title={`No matched donors within ${snap.current_radius_km} km`}
                    description="Try expanding your search distance to reach more nearby donors."
                    actionLabel={snap.next_radius_km ? `Expand to ${snap.next_radius_km} km` : undefined}
                    onAction={snap.next_radius_km ? handleEscalate : undefined}
                  />
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                    {matches.map((m) => (
                      <div
                        key={m.donor_id}
                        style={{
                          padding: 13,
                          borderRadius: 12,
                          background: 'var(--bg)',
                          border: '1px solid var(--border)',
                          display: 'flex',
                          justifyContent: 'space-between',
                          alignItems: 'center',
                          flexWrap: 'wrap',
                          gap: 8,
                        }}
                      >
                        <div>
                          <strong>{m.donor_name}</strong> ({m.blood_group}) • ~{m.distance_km} km
                          <div style={{ fontSize: '0.84rem', color: 'var(--muted)' }}>
                            Contact: <code>{m.contact_display}</code>
                          </div>
                        </div>
                        <StatusBadge status={m.response_status || 'Searching'} />
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          )}
        </>
      )}

      <MedicalDisclaimer compact />
    </div>
  );
}
