import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  ArrowRight,
  Calendar,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  List,
  Map,
  MapPin,
  Phone,
  Search,
} from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import LeafletMap from '../components/LeafletMap';
import { EmptyState, LoadingState, StatusBadge } from '../components/CommonUI';

const STEP_LABELS = [
  'Find a donation centre',
  'Select a centre',
  'Choose a date',
  'Appointment details',
  'Submit booking request',
  'Booking status',
];

function addDaysIso(offset) {
  const d = new Date();
  d.setDate(d.getDate() + offset);
  return d.toISOString().slice(0, 10);
}

export default function DonateBloodPage() {
  const { user, meta, switchJourney } = useAuth();
  const navigate = useNavigate();

  const [step, setStep] = useState(1);

  // Step 1: Search
  const [query, setQuery] = useState('');
  const [verifiedOnly, setVerifiedOnly] = useState(false);

  // Step 2: Centres list/map + selection
  const [centres, setCentres] = useState([]);
  const [loadingCentres, setLoadingCentres] = useState(true);
  const [viewMode, setViewMode] = useState('list');
  const [selectedCentre, setSelectedCentre] = useState(null);

  // Step 3 & 4: Date + Appointment info
  const [preferredDate, setPreferredDate] = useState(() => addDaysIso(1));
  const slots = meta?.appointment_time_slots || [
    'Morning (09:00 AM - 12:00 PM)',
    'Afternoon (12:00 PM - 04:00 PM)',
    'Evening (04:00 PM - 07:00 PM)',
  ];
  const [timeSlot, setTimeSlot] = useState(slots[0]);
  const [donationType, setDonationType] = useState('Whole Blood / RBC');
  const [showEligibility, setShowEligibility] = useState(false);

  // Step 5 & 6: Notes & Submit
  const [notes, setNotes] = useState('');
  const [bookingResult, setBookingResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const loadCentres = async (customQuery = query, customVerified = verifiedOnly) => {
    setLoadingCentres(true);
    setError('');
    try {
      const res = await api.getBloodBanks({ q: customQuery, verified_only: customVerified });
      setCentres(res.blood_banks || []);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoadingCentres(false);
    }
  };

  useEffect(() => {
    loadCentres();
  }, [verifiedOnly]);

  const handleFindNext = async () => {
    await loadCentres(query, verifiedOnly);
    setStep(2);
  };

  const handleChooseCentre = (centre) => {
    setSelectedCentre(centre);
    setError('');
    setStep(3);
  };

  const handleBookRequest = async (e) => {
    e.preventDefault();
    if (!selectedCentre) return;
    setError('');
    setBusy(true);
    try {
      const res = await api.createAppointment({
        centre_id: selectedCentre.id,
        preferred_date: preferredDate,
        preferred_time_slot: timeSlot,
        donation_type: donationType,
        notes,
      });
      setBookingResult(res);
      setNotes('');
      setStep(6);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const isDeferred = Boolean(user?.donor_profile?.is_deferred);
  const guidance = meta?.medical_guidance;

  const quickDates = [
    { label: 'Tomorrow', value: addDaysIso(1) },
    { label: 'In 2 Days', value: addDaysIso(2) },
    { label: 'In 5 Days', value: addDaysIso(5) },
  ];

  return (
    <div className="flow-container">
      {/* 6-Step Progress Bar */}
      <div className="wizard-header">
        <div className="wizard-meta-row">
          <span>Step {step} of 6</span>
          <span>{STEP_LABELS[step - 1]}</span>
        </div>
        <div className="wizard-steps" aria-label={`Step ${step} of 6: ${STEP_LABELS[step - 1]}`}>
          {STEP_LABELS.map((_, idx) => (
            <div key={idx} className={`wizard-step-bar ${idx + 1 <= step ? 'done' : ''}`} />
          ))}
        </div>
      </div>

      {error && <div className="banner-error" role="alert">{error}</div>}
      {isDeferred && (
        <div className="banner-warning">
          <strong>Deferral Active:</strong> Your profile has an active blood-centre deferral. You can browse centres,
          but appointment booking stays locked until cleared by a donation centre.
        </div>
      )}

      {/* STEP 1: Find a donation centre */}
      {step === 1 && (
        <div className="card">
          <h1 style={{ marginTop: 0, fontSize: '1.4rem' }}>Find a blood donation centre</h1>
          <p style={{ color: 'var(--muted)', fontSize: '0.92rem', marginTop: 4 }}>
            Search by area or centre name, or tap a popular neighbourhood below.
          </p>

          <div className="field">
            <label htmlFor="centre-search-input">Area or Centre Name (optional)</label>
            <input
              id="centre-search-input"
              className="input"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="e.g. Ramaiah, Indiranagar, Hebbal..."
            />
          </div>

          <div className="field">
            <label>Quick Area Filter</label>
            <div className="radius-pills">
              {['', 'Ramaiah', 'Indiranagar', 'Jayanagar', 'Hebbal'].map((area) => (
                <button
                  type="button"
                  key={area || 'all'}
                  className={`radius-pill ${query === area ? 'active' : ''}`}
                  onClick={() => setQuery(area)}
                >
                  {area || 'All Bengaluru'}
                </button>
              ))}
            </div>
          </div>

          <label className="checkbox-row">
            <input type="checkbox" checked={verifiedOnly} onChange={(e) => setVerifiedOnly(e.target.checked)} />
            Show verified centres only
          </label>

          <div className="wizard-actions">
            <button type="button" className="btn btn-primary btn-lg btn-block" onClick={handleFindNext}>
              <Search size={18} /> Continue to Centres
            </button>
          </div>
        </div>
      )}

      {/* STEP 2: Select a centre */}
      {step === 2 && (
        <div>
          <div className="card" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
            <div>
              <h1 style={{ margin: 0, fontSize: '1.35rem' }}>Select a donation centre ({centres.length})</h1>
              <div style={{ fontSize: '0.84rem', color: 'var(--muted)' }}>
                Tap any centre to choose your visit date.
              </div>
            </div>
            <div style={{ display: 'flex', gap: 8 }}>
              <button type="button" className={`btn btn-sm ${viewMode === 'list' ? 'btn-primary' : ''}`} onClick={() => setViewMode('list')}>
                <List size={15} /> List
              </button>
              <button type="button" className={`btn btn-sm ${viewMode === 'map' ? 'btn-primary' : ''}`} onClick={() => setViewMode('map')}>
                <Map size={15} /> Map
              </button>
            </div>
          </div>

          {loadingCentres ? (
            <LoadingState label="Finding nearby donation centres..." />
          ) : centres.length === 0 ? (
            <div className="card">
              <EmptyState
                icon={MapPin}
                title="No matching centres found"
                description="Try clearing your search filter or showing all regional centres."
                actionLabel="Show All Centres"
                onAction={() => { setQuery(''); setVerifiedOnly(false); loadCentres('', false); }}
              />
            </div>
          ) : viewMode === 'map' ? (
            <div className="card">
              <LeafletMap bloodBanks={centres} showCenterPin={false} height={340} />
              <div style={{ marginTop: 12 }}>
                <div style={{ fontSize: '0.84rem', fontWeight: 600, marginBottom: 8 }}>
                  Tap a centre below to continue:
                </div>
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                  {centres.map((c) => (
                    <button
                      key={c.id}
                      type="button"
                      className={`btn btn-sm ${selectedCentre?.id === c.id ? 'btn-primary' : ''}`}
                      onClick={() => handleChooseCentre(c)}
                    >
                      {c.name}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12, marginBottom: 14 }}>
              {centres.map((c) => (
                <div
                  key={c.id}
                  className={`choice-card ${selectedCentre?.id === c.id ? 'selected' : ''}`}
                  onClick={() => handleChooseCentre(c)}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 8 }}>
                    <div>
                      <strong style={{ fontSize: '1.04rem' }}>{c.name}</strong>{' '}
                      <StatusBadge status={c.is_verified ? 'Verified' : 'Pending Verification'} />
                    </div>
                    {c.distance_km != null && <span className="badge badge-blue">{c.distance_km} km</span>}
                  </div>
                  <div style={{ fontSize: '0.86rem', color: 'var(--muted)', marginTop: 4 }}>
                    {c.address} • {c.operating_hours}
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 10, flexWrap: 'wrap', gap: 8 }}>
                    <a
                      href={`tel:${c.contact_phone}`}
                      className="btn btn-sm"
                      onClick={(e) => e.stopPropagation()}
                    >
                      <Phone size={14} /> {c.contact_phone}
                    </a>
                    <span className="badge badge-red">Select Centre →</span>
                  </div>
                </div>
              ))}
            </div>
          )}

          <div className="card" style={{ padding: 14 }}>
            <div style={{ display: 'flex', gap: 10 }}>
              <button type="button" className="btn btn-lg" onClick={() => setStep(1)}>
                <ArrowLeft size={17} /> Back to Search
              </button>
              {selectedCentre && (
                <button type="button" className="btn btn-primary btn-lg" style={{ flex: 1 }} onClick={() => setStep(3)}>
                  Continue <ArrowRight size={17} />
                </button>
              )}
            </div>
          </div>
        </div>
      )}

      {/* STEP 3: Choose a date */}
      {step === 3 && selectedCentre && (
        <div className="card">
          <h1 style={{ marginTop: 0, fontSize: '1.4rem' }}>Choose your preferred date</h1>
          <p style={{ color: 'var(--muted)', fontSize: '0.9rem', marginTop: 4 }}>
            Visiting <strong>{selectedCentre.name}</strong>
          </p>

          <div className="field" style={{ marginTop: 14 }}>
            <label>Quick Date Options</label>
            <div className="radius-pills">
              {quickDates.map((qd) => (
                <button
                  type="button"
                  key={qd.value}
                  className={`radius-pill ${preferredDate === qd.value ? 'active' : ''}`}
                  onClick={() => setPreferredDate(qd.value)}
                >
                  {qd.label} ({qd.value})
                </button>
              ))}
            </div>
          </div>

          <div className="field" style={{ marginTop: 14 }}>
            <label htmlFor="preferred-date-input">Or Pick Exact Date</label>
            <input
              id="preferred-date-input"
              className="input"
              type="date"
              required
              min={new Date().toISOString().slice(0, 10)}
              value={preferredDate}
              onChange={(e) => setPreferredDate(e.target.value)}
            />
          </div>

          <div className="wizard-actions">
            <button type="button" className="btn btn-lg" onClick={() => setStep(2)}>
              <ArrowLeft size={17} /> Back
            </button>
            <button
              type="button"
              className="btn btn-primary btn-lg"
              style={{ flex: 1 }}
              onClick={() => {
                if (!preferredDate) {
                  setError('Please pick a preferred date.');
                  return;
                }
                setError('');
                setStep(4);
              }}
            >
              Continue <ArrowRight size={17} />
            </button>
          </div>
        </div>
      )}

      {/* STEP 4: View available appointment information */}
      {step === 4 && selectedCentre && (
        <div className="card">
          <h1 style={{ marginTop: 0, fontSize: '1.4rem' }}>Appointment details & screening check</h1>

          <div className="banner-info" style={{ fontSize: '0.86rem' }}>
            <div><strong>{selectedCentre.name}</strong> • Hours: {selectedCentre.operating_hours}</div>
            <div style={{ marginTop: 4 }}>
              Live slot feeds are not connected for this centre. Requesting a window creates a{' '}
              <strong>Pending confirmation</strong> visit — please confirm with the centre ({selectedCentre.contact_phone}).
            </div>
          </div>

          <div className="field">
            <label>Preferred Time Window</label>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              {slots.map((s) => (
                <button
                  type="button"
                  key={s}
                  className={`choice-card ${timeSlot === s ? 'selected' : ''}`}
                  onClick={() => setTimeSlot(s)}
                >
                  <strong>{s}</strong>
                </button>
              ))}
            </div>
          </div>

          <div className="field" style={{ marginTop: 14 }}>
            <label>Donation Type</label>
            <div className="radius-pills">
              {(meta?.blood_components || ['Whole Blood / RBC', 'Plasma', 'Platelets']).map((c) => (
                <button
                  type="button"
                  key={c}
                  className={`radius-pill ${donationType === c ? 'active' : ''}`}
                  onClick={() => setDonationType(c)}
                >
                  {c}
                </button>
              ))}
            </div>
          </div>

          {guidance && (
            <div style={{ marginTop: 14 }}>
              <button
                type="button"
                className="disclosure-btn"
                onClick={() => setShowEligibility((v) => !v)}
                aria-expanded={showEligibility}
              >
                <span>Check WHO / India NBTC Donor Eligibility Basics</span>
                {showEligibility ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
              </button>
              {showEligibility && (
                <div className="disclosure-panel">
                  <ul style={{ paddingLeft: 18, margin: '0 0 8px', fontSize: '0.85rem' }}>
                    {guidance.educational_eligibility.map((item, idx) => (
                      <li key={idx} style={{ marginBottom: 6 }}>
                        <strong>{item.criterion}:</strong> {item.guidance}
                      </li>
                    ))}
                  </ul>
                  <div style={{ fontSize: '0.78rem', color: 'var(--muted)' }}>
                    {guidance.disclaimer} (Reviewed: {guidance.reviewed_date})
                  </div>
                </div>
              )}
            </div>
          )}

          <div className="wizard-actions">
            <button type="button" className="btn btn-lg" onClick={() => setStep(3)}>
              <ArrowLeft size={17} /> Back
            </button>
            <button type="button" className="btn btn-primary btn-lg" style={{ flex: 1 }} onClick={() => setStep(5)}>
              Continue to Review <ArrowRight size={17} />
            </button>
          </div>
        </div>
      )}

      {/* STEP 5: Submit booking request */}
      {step === 5 && selectedCentre && (
        <form className="card" onSubmit={handleBookRequest}>
          <h1 style={{ marginTop: 0, fontSize: '1.4rem' }}>Review & submit booking request</h1>

          <div className="disclosure-panel" style={{ marginTop: 0, marginBottom: 14, display: 'flex', flexDirection: 'column', gap: 6 }}>
            <div><strong>Centre:</strong> {selectedCentre.name}</div>
            <div><strong>Date:</strong> <Calendar size={14} style={{ verticalAlign: 'middle' }} /> {preferredDate}</div>
            <div><strong>Time Window:</strong> {timeSlot}</div>
            <div><strong>Donation Type:</strong> {donationType}</div>
          </div>

          {!user ? (
            <div className="banner-warning">
              Please verify your phone number to submit your appointment request.
              <div style={{ marginTop: 10 }}>
                <button type="button" className="btn btn-primary" onClick={() => navigate('/auth')}>
                  Continue with Phone Number
                </button>
              </div>
            </div>
          ) : user.role !== 'Blood Donor' ? (
            <div className="banner-info">
              <div>Switch your account view to Voluntary Donor to book this centre visit.</div>
              <div style={{ marginTop: 10 }}>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={async () => {
                    if (user.has_donor_profile || user.donor_profile) {
                      try {
                        await switchJourney('Blood Donor');
                      } catch (err) {
                        setError(err.message);
                      }
                    } else {
                      navigate('/auth?mode=activate-donor');
                    }
                  }}
                >
                  {user.has_donor_profile || user.donor_profile ? 'Switch to Donor View' : 'Activate Donor Profile'}
                </button>
              </div>
            </div>
          ) : (
            <div className="field">
              <label>Optional Notes for the Centre</label>
              <textarea
                className="textarea"
                rows={2}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="e.g. First-time voluntary donor, available after 10 AM"
              />
            </div>
          )}

          <div className="wizard-actions">
            <button type="button" className="btn btn-lg" onClick={() => setStep(4)}>
              <ArrowLeft size={17} /> Back
            </button>
            {user?.role === 'Blood Donor' && (
              <button type="submit" className="btn btn-primary btn-lg" style={{ flex: 1 }} disabled={busy || isDeferred}>
                {busy ? 'Submitting Booking...' : 'Submit Booking Request'}
              </button>
            )}
          </div>
        </form>
      )}

      {/* STEP 6: Show confirmation or pending status */}
      {step === 6 && bookingResult && selectedCentre && (
        <div className="card card-accent">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, color: 'var(--success)', marginBottom: 10 }}>
            <CheckCircle2 size={28} />
            <div>
              <h1 style={{ margin: 0, fontSize: '1.35rem' }}>Appointment Request Recorded</h1>
              <div style={{ marginTop: 4 }}>
                <StatusBadge status={bookingResult.appointment?.status || 'Pending confirmation'} />
              </div>
            </div>
          </div>

          <p style={{ color: 'var(--text)', margin: '8px 0 14px' }}>{bookingResult.acknowledgement}</p>

          <div className="disclosure-panel" style={{ marginBottom: 16 }}>
            <div><strong>Centre:</strong> {selectedCentre.name}</div>
            <div><strong>Requested Date:</strong> {preferredDate} • {timeSlot}</div>
            <div><strong>Contact Centre:</strong> <a href={`tel:${selectedCentre.contact_phone}`}>{selectedCentre.contact_phone}</a></div>
          </div>

          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            <button type="button" className="btn btn-primary btn-lg" onClick={() => navigate('/my-donations')}>
              View in My Donations
            </button>
            <button type="button" className="btn btn-lg" onClick={() => navigate('/donor-dashboard')}>
              Back to Donor Home
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
