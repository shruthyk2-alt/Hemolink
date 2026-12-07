import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Activity, ArrowRight, Compass, PhoneCall, PlusCircle } from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { EmptyState, LoadingState, MedicalDisclaimer, StatusBadge } from '../components/CommonUI';

export default function UserDashboardPage() {
  const { user, switchJourney } = useAuth();
  const navigate = useNavigate();
  const [requests, setRequests] = useState([]);
  const [nearbySummary, setNearbySummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const handleGoDonor = async () => {
    if (user?.has_donor_profile || user?.donor_profile) {
      try {
        await switchJourney('Blood Donor');
        navigate('/donor-dashboard');
      } catch (e) {
        setError(e.message);
      }
    } else {
      navigate('/auth?mode=activate-donor');
    }
  };

  useEffect(() => {
    if (!user) return;
    setLoading(true);
    api
      .listRequests()
      .then((res) => {
        const list = res.requests || [];
        setRequests(list);
        const active = list.find((r) => !['Fulfilled', 'Closed'].includes(r.status));
        if (active) {
          api
            .searchDonors({
              lat: active.lat,
              lon: active.lon,
              blood_group: active.blood_group,
              component: active.component,
              radius_km: active.search_radius_km,
            })
            .then((s) => setNearbySummary({ count: s.matches?.length || 0, banks: s.nearby_blood_banks?.length || 0 }))
            .catch(() => {});
        }
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [user]);

  if (!user) {
    return (
      <div className="flow-container">
        <div className="card">
          <h2 style={{ marginTop: 0 }}>Sign in to need blood or track requests</h2>
          <p style={{ color: 'var(--muted)' }}>Enter your phone number to create a request or browse donors directly.</p>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            <button className="btn btn-primary btn-lg" onClick={() => navigate('/auth')}>Get Started</button>
            <button className="btn btn-lg" onClick={() => navigate('/discover')}>Find Blood Donors</button>
          </div>
        </div>
      </div>
    );
  }

  if (user.role === 'Blood Donor') {
    return (
      <div className="flow-container">
        <div className="card">
          <p>You are signed in as a Voluntary Blood Donor.</p>
          <button className="btn btn-primary btn-lg" onClick={() => navigate('/donor-dashboard')}>
            Go to Donor Home <ArrowRight size={17} />
          </button>
        </div>
      </div>
    );
  }

  const activeRequest = requests.find((r) => !['Fulfilled', 'Closed'].includes(r.status));

  return (
    <div>
      {/* 1. Dominant Primary Action Hero */}
      <div className="action-hero">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
          <div style={{ fontSize: '0.78rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: 1, opacity: 0.88 }}>
            Hello, {user.full_name}
          </div>
          <button
            type="button"
            onClick={handleGoDonor}
            style={{
              background: 'rgba(255,255,255,0.16)',
              border: '1px solid rgba(255,255,255,0.32)',
              color: '#fff',
              borderRadius: 999,
              padding: '5px 12px',
              fontSize: '0.78rem',
              fontWeight: 600,
              cursor: 'pointer',
              fontFamily: 'inherit',
            }}
          >
            Want to donate instead? Switch →
          </button>
        </div>
        <h1 style={{ fontSize: '1.65rem', marginTop: 4 }}>Need blood for a patient?</h1>
        <p>Start a clear 6-step blood request or search consenting donors nearby right away.</p>
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', marginTop: 18 }}>
          <button className="btn btn-lg btn-hero" onClick={() => navigate('/create-request')}>
            <PlusCircle size={19} /> Create a Blood Request
          </button>
          <button className="btn btn-lg btn-hero-ghost" onClick={() => navigate('/discover')}>
            <Compass size={19} /> Find Blood Donors
          </button>
        </div>
      </div>

      {error && <div className="banner-error">{error}</div>}

      {/* 2. Purpose-Built Core Cards: Find Blood Donors + Track My Requests */}
      <div className="grid-2" style={{ marginBottom: 16 }}>
        <div
          className="card card-interactive"
          style={{ marginBottom: 0, display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}
          onClick={() => navigate('/discover')}
        >
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
              <Compass size={22} color="#842536" />
              <h2 style={{ margin: 0, fontSize: '1.15rem' }}>Find Blood Donors</h2>
            </div>
            <p style={{ color: 'var(--muted)', fontSize: '0.9rem', margin: '0 0 14px' }}>
              Search nearby donors by blood group, expand distance radius, or contact verified blood banks.
            </p>
          </div>
          <button type="button" className="btn btn-block" onClick={(e) => { e.stopPropagation(); navigate('/discover'); }}>
            Open Donor Search <ArrowRight size={16} />
          </button>
        </div>

        <div
          className="card card-interactive"
          style={{ marginBottom: 0, display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}
          onClick={() => navigate('/requests')}
        >
          <div>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8, marginBottom: 8 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <Activity size={22} color="#842536" />
                <h2 style={{ margin: 0, fontSize: '1.15rem' }}>Track My Requests</h2>
              </div>
              {requests.length > 0 && <span className="badge badge-red">{requests.length} total</span>}
            </div>

            {activeRequest ? (
              <div style={{ padding: 12, borderRadius: 12, background: 'var(--bg)', border: '1px solid var(--border)', marginBottom: 14 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                  <strong>{activeRequest.blood_group} ({activeRequest.units_required} unit{activeRequest.units_required > 1 ? 's' : ''})</strong>
                  <StatusBadge status={activeRequest.status} friendly />
                </div>
                <div style={{ fontSize: '0.84rem', color: 'var(--muted)', marginTop: 4 }}>
                  {activeRequest.hospital_name} • {activeRequest.search_radius_km} km
                </div>
                {nearbySummary && (
                  <div style={{ fontSize: '0.83rem', color: 'var(--info)', fontWeight: 600, marginTop: 6 }}>
                    {nearbySummary.count} potential donor(s) • {nearbySummary.banks} blood centre(s) nearby
                  </div>
                )}
              </div>
            ) : (
              <p style={{ color: 'var(--muted)', fontSize: '0.9rem', margin: '0 0 14px' }}>
                No active request right now. All past updates and donor responses appear here.
              </p>
            )}
          </div>

          <button
            type="button"
            className="btn btn-primary btn-block"
            onClick={(e) => {
              e.stopPropagation();
              navigate(activeRequest ? `/requests?id=${activeRequest.id}` : '/requests');
            }}
          >
            {activeRequest ? 'Track Active Request' : 'Open Request Tracker'} <ArrowRight size={16} />
          </button>
        </div>
      </div>

      {/* 3. Recent Requests List */}
      {loading ? (
        <LoadingState label="Checking your blood requests..." />
      ) : requests.length === 0 ? (
        <div className="card">
          <EmptyState
            icon={PlusCircle}
            title="No blood requests yet"
            description="When you need blood, our step-by-step guide helps find nearby matching donors quickly."
            actionLabel="Create Your First Request"
            onAction={() => navigate('/create-request')}
            secondaryLabel="Browse Nearby Centres"
            onSecondary={() => navigate('/discover?tab=banks')}
          />
        </div>
      ) : (
        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
            <h3 style={{ margin: 0 }}>Recent Requests</h3>
            <button className="btn btn-sm" onClick={() => navigate('/requests')}>View All</button>
          </div>
          <div className="menu-list">
            {requests.slice(0, 3).map((r) => (
              <button
                key={r.id}
                type="button"
                className="menu-row"
                onClick={() => navigate(`/requests?id=${r.id}`)}
              >
                <div>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                    <strong>{r.blood_group} ({r.units_required} unit{r.units_required > 1 ? 's' : ''})</strong>
                    <StatusBadge status={r.status} friendly />
                  </div>
                  <div style={{ fontSize: '0.84rem', color: 'var(--muted)', marginTop: 3 }}>
                    {r.hospital_name} • {r.interested_donors} interested response(s)
                  </div>
                </div>
                <ArrowRight size={17} color="#777777" />
              </button>
            ))}
          </div>
        </div>
      )}

      {/* 4. Concise Emergency Helpline Strip */}
      <div className="card" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
        <div style={{ fontSize: '0.88rem', color: 'var(--muted)' }}>
          In an immediate medical emergency, contact the hospital blood bank desk alongside searching.
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <a href="tel:108" className="btn btn-sm">
            <PhoneCall size={15} /> Ambulance (108)
          </a>
          <button className="btn btn-sm" onClick={() => navigate('/discover?tab=banks')}>
            Blood Centres
          </button>
        </div>
      </div>

      <MedicalDisclaimer compact />
    </div>
  );
}
