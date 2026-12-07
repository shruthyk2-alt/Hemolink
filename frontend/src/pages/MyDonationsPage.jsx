import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Calendar, HeartPulse, PlusCircle } from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import AftercareSection from '../components/AftercareSection';
import { EmptyState, HeroBanner, LoadingState, MetricCard, StatusBadge } from '../components/CommonUI';

export default function MyDonationsPage() {
  const { user, meta } = useAuth();
  const navigate = useNavigate();

  const [tab, setTab] = useState('visits');
  const [appointments, setAppointments] = useState([]);
  const [history, setHistory] = useState([]);
  const [eligibility, setEligibility] = useState(null);
  const [loading, setLoading] = useState(true);
  const [rescheduleId, setRescheduleId] = useState(null);
  const [newDate, setNewDate] = useState('');
  const [newSlot, setNewSlot] = useState('Morning (09:00 AM - 12:00 PM)');
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');

  const slots = meta?.appointment_time_slots || [
    'Morning (09:00 AM - 12:00 PM)',
    'Afternoon (12:00 PM - 04:00 PM)',
    'Evening (04:00 PM - 07:00 PM)',
  ];

  const loadAll = async () => {
    setLoading(true);
    setError('');
    try {
      const [aRes, acRes] = await Promise.all([api.listAppointments(), api.getAftercareOverview()]);
      setAppointments(aRes.appointments || []);
      setHistory(acRes.history || []);
      setEligibility(acRes.eligibility || null);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (user?.role === 'Blood Donor') loadAll();
  }, [user]);

  if (!user || user.role !== 'Blood Donor') {
    return (
      <div className="flow-container">
        <div className="card">
          <h2 style={{ marginTop: 0 }}>My Donations & Care</h2>
          <p style={{ color: 'var(--muted)' }}>Sign in as a Voluntary Blood Donor to view your visits, history, and aftercare.</p>
          <button className="btn btn-primary btn-lg" onClick={() => navigate('/auth')}>Continue with Phone</button>
        </div>
      </div>
    );
  }

  const handleCancel = async (id) => {
    setMsg('');
    setError('');
    try {
      await api.cancelAppointment(id);
      setMsg(`Appointment #${id} cancelled.`);
      loadAll();
    } catch (e) {
      setError(e.message);
    }
  };

  const handleReschedule = async (e) => {
    e.preventDefault();
    setMsg('');
    setError('');
    try {
      await api.rescheduleAppointment(rescheduleId, {
        preferred_date: newDate,
        preferred_time_slot: newSlot,
      });
      setMsg(`Appointment #${rescheduleId} rescheduled.`);
      setRescheduleId(null);
      loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div>
      <HeroBanner
        title="Donation Care & History"
        subtitle="Manage planned visits, check NBTC eligibility, and follow post-donation recovery"
      />
      {msg && <div className="banner-success">{msg}</div>}
      {error && <div className="banner-error">{error}</div>}

      <div className="tabs">
        <button className={`tab-btn ${tab === 'visits' ? 'active' : ''}`} onClick={() => setTab('visits')}>
          Visits & History
        </button>
        <button className={`tab-btn ${tab === 'aftercare' ? 'active' : ''}`} onClick={() => setTab('aftercare')}>
          Aftercare & Recovery
        </button>
      </div>

      {tab === 'aftercare' ? (
        <AftercareSection />
      ) : loading ? (
        <LoadingState label="Loading your visits and history..." />
      ) : (
        <>
          <div className="grid-3">
            <MetricCard
              label="Active Visits"
              value={appointments.filter((a) => !['Cancelled', 'Completed'].includes(a.status)).length}
              subtext="Scheduled appointments"
            />
            <MetricCard label="Verified Donations" value={history.length} subtext="Centre confirmed" />
            <MetricCard
              label="Next Screening Estimate"
              value={eligibility?.is_deferred ? 'Deferred' : (eligibility?.estimated_eligible_date || 'Ready')}
              subtext={eligibility ? `${eligibility.interval_days}-day NBTC interval` : 'WHO / NBTC'}
            />
          </div>

          {eligibility && (
            <div className={eligibility.is_deferred ? 'banner-warning' : 'banner-info'} style={{ fontSize: '0.86rem' }}>
              <strong>Eligibility Reminder:</strong> {eligibility.note}
            </div>
          )}

          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginBottom: 16 }}>
            <button className="btn btn-primary" onClick={() => navigate('/donate-blood')}>
              <PlusCircle size={17} /> Book New Appointment
            </button>
            <button className="btn" onClick={() => setTab('aftercare')}>
              <HeartPulse size={17} /> Open Aftercare Checklist
            </button>
          </div>

          <div className="card">
            <h3 style={{ marginTop: 0 }}>Donation Appointments ({appointments.length})</h3>
            {appointments.length === 0 ? (
              <EmptyState
                icon={Calendar}
                title="No donation appointments yet"
                description="Book a planned visit at a nearby blood centre in 6 easy steps."
                actionLabel="Book Appointment"
                onAction={() => navigate('/donate-blood')}
              />
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                {appointments.map((a) => (
                  <div key={a.id} style={{ padding: 14, borderRadius: 12, background: 'var(--bg)', border: '1px solid var(--border)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
                      <div>
                        <strong>{a.centre_name}</strong> <StatusBadge status={a.status} />
                        <div style={{ fontSize: '0.86rem', color: 'var(--muted)', marginTop: 4 }}>
                          {a.preferred_date} • {a.preferred_time_slot} • {a.donation_type}
                        </div>
                        <div style={{ fontSize: '0.82rem', color: 'var(--muted)', marginTop: 2 }}>
                          {a.centre_address} • {a.centre_phone}
                        </div>
                      </div>

                      {!['Cancelled', 'Completed'].includes(a.status) && (
                        <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                          <button
                            type="button"
                            className="btn btn-sm"
                            onClick={() => {
                              setRescheduleId(a.id);
                              setNewDate(a.preferred_date);
                              setNewSlot(a.preferred_time_slot);
                            }}
                          >
                            Reschedule
                          </button>
                          <button type="button" className="btn btn-sm" onClick={() => handleCancel(a.id)}>
                            Cancel
                          </button>
                        </div>
                      )}
                    </div>

                    {rescheduleId === a.id && (
                      <form onSubmit={handleReschedule} style={{ marginTop: 12, paddingTop: 12, borderTop: '1px solid var(--border)' }}>
                        <div className="form-grid">
                          <div className="field">
                            <label>New Preferred Date</label>
                            <input
                              className="input"
                              type="date"
                              required
                              min={new Date().toISOString().slice(0, 10)}
                              value={newDate}
                              onChange={(e) => setNewDate(e.target.value)}
                            />
                          </div>
                          <div className="field">
                            <label>New Time Window</label>
                            <select className="select" value={newSlot} onChange={(e) => setNewSlot(e.target.value)}>
                              {slots.map((s) => (
                                <option key={s} value={s}>{s}</option>
                              ))}
                            </select>
                          </div>
                        </div>
                        <div style={{ display: 'flex', gap: 8 }}>
                          <button className="btn btn-sm btn-primary" type="submit">Confirm</button>
                          <button className="btn btn-sm" type="button" onClick={() => setRescheduleId(null)}>Close</button>
                        </div>
                      </form>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card">
            <h3 style={{ marginTop: 0 }}>Verified Donation History</h3>
            {history.length === 0 ? (
              <p style={{ color: 'var(--muted)', marginBottom: 0 }}>
                No verified donations recorded yet. Confirmed visits appear here automatically.
              </p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {history.map((h) => (
                  <div key={h.id} style={{ padding: 12, borderRadius: 12, background: 'var(--bg)', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
                    <div>
                      <strong>{h.hospital_name}</strong>
                      <div style={{ fontSize: '0.84rem', color: 'var(--muted)' }}>
                        {h.donation_date} • {h.blood_group} ({h.component}) • {h.units_donated} unit(s)
                      </div>
                    </div>
                    <span className="badge badge-green">Verified</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
