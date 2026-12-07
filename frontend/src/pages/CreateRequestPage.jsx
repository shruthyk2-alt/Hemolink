import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Expand,
  List,
  Map,
  Phone,
  Search,
} from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import LeafletMap from '../components/LeafletMap';
import { EmptyState, LoadingState, MedicalDisclaimer, StatusBadge } from '../components/CommonUI';

const STEP_LABELS = [
  'Blood group & component',
  'Required units',
  'Hospital or location',
  'Urgency & contact',
  'Review & submit',
  'Matching donors',
];

const RADIUS_STEPS = [1, 3, 5, 10, 15];

export default function CreateRequestPage() {
  const { user, meta, switchJourney } = useAuth();
  const navigate = useNavigate();
  const locMap = meta?.bengaluru_locations || {};
  const locKeys = Object.keys(locMap);

  const [step, setStep] = useState(1);

  // Step 1
  const [bloodGroup, setBloodGroup] = useState('B+');
  const [component, setComponent] = useState('Whole Blood / RBC');

  // Step 2
  const [units, setUnits] = useState(2);

  // Step 3
  const [preset, setPreset] = useState(locKeys[0] || '');
  const [hospitalName, setHospitalName] = useState('Ramaiah Memorial Hospital');
  const [locationLabel, setLocationLabel] = useState('Ramaiah Memorial Hospital, MSR Nagar, Bengaluru');
  const [lat, setLat] = useState(13.0285);
  const [lon, setLon] = useState(77.5697);
  const [showCoords, setShowCoords] = useState(false);

  // Step 4
  const [urgency, setUrgency] = useState('Urgent (Within 4 hrs)');
  const [requesterPhone, setRequesterPhone] = useState('');
  const [patientRef, setPatientRef] = useState('Emergency Case');
  const [notes, setNotes] = useState('');

  // Step 5 (progressive disclosure)
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [radiusKm, setRadiusKm] = useState(5);
  const [autoExpand, setAutoExpand] = useState(true);
  const [autoNotify, setAutoNotify] = useState(true);
  const [allowDuplicate, setAllowDuplicate] = useState(false);

  // Step 6 (live matches post-submit)
  const [created, setCreated] = useState(null);
  const [searchResults, setSearchResults] = useState({ matches: [], nearby_blood_banks: [], compatible_groups: [] });
  const [viewMode, setViewMode] = useState('list');
  const [busy, setBusy] = useState(false);
  const [expanding, setExpanding] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (user?.phone && !requesterPhone) {
      setRequesterPhone(user.phone);
    }
  }, [user, requesterPhone]);

  useEffect(() => {
    if (!preset && locKeys.length > 0) {
      setPreset(locKeys[0]);
    }
  }, [locKeys.length, preset]);

  useEffect(() => {
    if (preset && locMap[preset]) {
      setHospitalName(preset.split(',')[0]);
      setLocationLabel(preset);
      setLat(locMap[preset].lat);
      setLon(locMap[preset].lon);
    }
  }, [preset, meta]);

  if (!user) {
    return (
      <div className="flow-container">
        <div className="card">
          <h2 style={{ marginTop: 0 }}>Sign in to create a blood request</h2>
          <p style={{ color: 'var(--muted)' }}>
            Enter your mobile number so donors and hospital coordinators have verified contact details.
          </p>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            <button className="btn btn-primary btn-lg" onClick={() => navigate('/auth')}>
              Continue with Phone Number
            </button>
            <button className="btn btn-lg" onClick={() => navigate('/discover')}>
              Browse Donors First
            </button>
          </div>
        </div>
      </div>
    );
  }

  if (user.role === 'Blood Donor') {
    return (
      <div className="flow-container">
        <div className="card">
          <div className="banner-info" style={{ marginBottom: 14 }}>
            Your active view is currently <strong>Voluntary Blood Donor</strong>. Switch to Requester using this same
            verified account to create a blood request.
          </div>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            <button
              className="btn btn-primary btn-lg"
              onClick={async () => {
                try {
                  await switchJourney('Blood Requester');
                } catch (err) {
                  setError(err.message);
                }
              }}
            >
              Switch to Blood Requester
            </button>
            <button className="btn btn-lg" onClick={() => navigate('/donor-dashboard')}>
              Back to Donor Home
            </button>
          </div>
        </div>
      </div>
    );
  }

  const handleLookupAddress = async () => {
    if (!locationLabel || locationLabel.trim().length < 2) return;
    setError('');
    try {
      const res = await api.geoLookup(locationLabel);
      if (res.found) {
        setLat(res.lat);
        setLon(res.lon);
      } else {
        setError('Exact match not found in regional presets. Select a nearby hospital or adjust coordinates below.');
        setShowCoords(true);
      }
    } catch (e) {
      setError(e.message);
    }
  };

  const handleNext = () => {
    setError('');
    if (step === 2 && (Number(units) < 1 || Number(units) > 20)) {
      setError('Please select between 1 and 20 units.');
      return;
    }
    if (step === 3 && (!hospitalName.trim() || !locationLabel.trim())) {
      setError('Please choose or enter a hospital name and location.');
      return;
    }
    if (step === 4 && (!requesterPhone.trim() || requesterPhone.trim().length < 8)) {
      setError('Please enter a valid contact phone number.');
      return;
    }
    setStep((s) => Math.min(6, s + 1));
  };

  const fetchMatchingDonors = async (targetRadius) => {
    const s = await api.searchDonors({
      lat: Number(lat),
      lon: Number(lon),
      blood_group: bloodGroup,
      component,
      radius_km: targetRadius,
    });
    setSearchResults(s);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      const res = await api.createRequest({
        patient_reference: patientRef || 'Emergency Case',
        hospital_name: hospitalName.trim(),
        location_label: locationLabel.trim(),
        lat: Number(lat),
        lon: Number(lon),
        blood_group: bloodGroup,
        component,
        units_required: Number(units),
        urgency,
        search_radius_km: Number(radiusKm),
        auto_expand: autoExpand,
        notes,
        auto_notify: autoNotify,
        requester_phone: requesterPhone.trim(),
        allow_duplicate: allowDuplicate,
      });
      setCreated(res);
      const effectiveRadius = res.final_radius_km || radiusKm;
      setRadiusKm(effectiveRadius);
      await fetchMatchingDonors(effectiveRadius);
      setStep(6);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleExpandAfterSubmit = async () => {
    if (!created) return;
    setExpanding(true);
    setError('');
    try {
      const esc = await api.escalateRequest(created.request_id, { force: true, notify_new_matches: true });
      const nextR = esc.new_radius_km || radiusKm;
      setRadiusKm(nextR);
      await fetchMatchingDonors(nextR);
    } catch (err) {
      setError(err.message);
    } finally {
      setExpanding(false);
    }
  };

  const nextRadius = RADIUS_STEPS.find((r) => r > radiusKm);

  return (
    <div className="flow-container">
      {/* Clean 6-Step Progress Header */}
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

      {/* STEPS 1 TO 5 */}
      {step < 6 && (
        <form className="card" onSubmit={handleSubmit}>
          {/* STEP 1: Blood group & component */}
          {step === 1 && (
            <div>
              <h1 style={{ marginTop: 0, fontSize: '1.4rem' }}>Which blood group and component?</h1>
              <p style={{ color: 'var(--muted)', fontSize: '0.92rem', marginTop: 4 }}>
                Tap the blood group requested by the doctor or hospital.
              </p>

              <div className="field">
                <label>Blood Group</label>
                <div className="tile-grid-4">
                  {(meta?.blood_groups || ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']).map((bg) => (
                    <button
                      type="button"
                      key={bg}
                      className={`choice-card ${bloodGroup === bg ? 'selected' : ''}`}
                      style={{ textAlign: 'center', fontWeight: 800, fontSize: '1.15rem', padding: '14px 8px' }}
                      onClick={() => setBloodGroup(bg)}
                    >
                      {bg}
                    </button>
                  ))}
                </div>
              </div>

              <div className="field" style={{ marginTop: 18 }}>
                <label>Blood Component</label>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                  {(meta?.blood_components || ['Whole Blood / RBC', 'Platelets', 'Plasma']).map((comp) => (
                    <button
                      type="button"
                      key={comp}
                      className={`choice-card ${component === comp ? 'selected' : ''}`}
                      onClick={() => setComponent(comp)}
                    >
                      <strong>{comp}</strong>
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}

          {/* STEP 2: Required units */}
          {step === 2 && (
            <div>
              <h1 style={{ marginTop: 0, fontSize: '1.4rem' }}>How many units are required?</h1>
              <p style={{ color: 'var(--muted)', fontSize: '0.92rem', marginTop: 4 }}>
                Tap + or - to set the units requested by the hospital (1 to 20).
              </p>

              <div className="stepper-box" style={{ margin: '18px 0' }}>
                <button
                  type="button"
                  className="stepper-btn"
                  aria-label="Decrease units"
                  onClick={() => setUnits((u) => Math.max(1, Number(u) - 1))}
                  disabled={Number(units) <= 1}
                >
                  −
                </button>
                <div className="stepper-value">
                  {units} <span style={{ fontSize: '0.9rem', fontWeight: 600, color: 'var(--muted)' }}>unit{Number(units) > 1 ? 's' : ''}</span>
                </div>
                <button
                  type="button"
                  className="stepper-btn"
                  aria-label="Increase units"
                  onClick={() => setUnits((u) => Math.min(20, Number(u) + 1))}
                  disabled={Number(units) >= 20}
                >
                  +
                </button>
              </div>

              <div className="radius-pills" style={{ justifyContent: 'center' }}>
                {[1, 2, 3, 4, 6].map((presetUnit) => (
                  <button
                    type="button"
                    key={presetUnit}
                    className={`radius-pill ${Number(units) === presetUnit ? 'active' : ''}`}
                    onClick={() => setUnits(presetUnit)}
                  >
                    {presetUnit} {presetUnit === 1 ? 'Unit' : 'Units'}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* STEP 3: Hospital or treatment location */}
          {step === 3 && (
            <div>
              <h1 style={{ marginTop: 0, fontSize: '1.4rem' }}>Where is the patient being treated?</h1>
              <p style={{ color: 'var(--muted)', fontSize: '0.92rem', marginTop: 4 }}>
                Pick a nearby hospital or enter the treatment location so we match closest donors first.
              </p>

              <div className="field">
                <label>Hospital Preset</label>
                <select className="select" value={preset} onChange={(e) => setPreset(e.target.value)}>
                  {locKeys.map((k) => (
                    <option key={k} value={k}>{k}</option>
                  ))}
                  <option value="">Other Hospital / Custom Address</option>
                </select>
              </div>

              <div className="field">
                <label>Hospital Name</label>
                <input
                  className="input"
                  required
                  value={hospitalName}
                  onChange={(e) => setHospitalName(e.target.value)}
                  placeholder="e.g. Ramaiah Memorial Hospital"
                />
              </div>

              <div className="field">
                <label>Area / Address</label>
                <div style={{ display: 'flex', gap: 8 }}>
                  <input
                    className="input"
                    required
                    value={locationLabel}
                    onChange={(e) => setLocationLabel(e.target.value)}
                    placeholder="Hospital street, area, city"
                  />
                  <button type="button" className="btn" onClick={handleLookupAddress}>
                    Pin
                  </button>
                </div>
              </div>

              <button
                type="button"
                className="disclosure-btn"
                onClick={() => setShowCoords((v) => !v)}
                aria-expanded={showCoords}
              >
                <span>Adjust exact map coordinates (optional)</span>
                {showCoords ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
              </button>

              {showCoords && (
                <div className="disclosure-panel form-grid">
                  <div className="field" style={{ marginBottom: 0 }}>
                    <label>Latitude</label>
                    <input className="input" type="number" step="0.0001" value={lat} onChange={(e) => setLat(e.target.value)} />
                  </div>
                  <div className="field" style={{ marginBottom: 0 }}>
                    <label>Longitude</label>
                    <input className="input" type="number" step="0.0001" value={lon} onChange={(e) => setLon(e.target.value)} />
                  </div>
                </div>
              )}
            </div>
          )}

          {/* STEP 4: Urgency and contact details */}
          {step === 4 && (
            <div>
              <h1 style={{ marginTop: 0, fontSize: '1.4rem' }}>Urgency & contact details</h1>
              <p style={{ color: 'var(--muted)', fontSize: '0.92rem', marginTop: 4 }}>
                Tell donors how quickly blood is needed and how coordinators can reach you.
              </p>

              <div className="field">
                <label>Urgency Level</label>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                  {(meta?.urgency_levels || ['Critical (Immediate)', 'Urgent (Within 4 hrs)', 'Standard (Within 24 hrs)']).map((u) => (
                    <button
                      type="button"
                      key={u}
                      className={`choice-card ${urgency === u ? 'selected' : ''}`}
                      onClick={() => setUrgency(u)}
                    >
                      <strong>{u}</strong>
                    </button>
                  ))}
                </div>
              </div>

              <div className="field" style={{ marginTop: 16 }}>
                <label>Contact Phone Number</label>
                <input
                  className="input"
                  type="tel"
                  required
                  value={requesterPhone}
                  onChange={(e) => setRequesterPhone(e.target.value)}
                  placeholder="+91 98XXXXXXXX"
                />
              </div>

              <div className="field">
                <label>Short Reference (Ward or Case ID — no sensitive medical history)</label>
                <input
                  className="input"
                  value={patientRef}
                  onChange={(e) => setPatientRef(e.target.value)}
                  placeholder="e.g. Emergency Case / Ward-3"
                />
              </div>

              <div className="field" style={{ marginBottom: 0 }}>
                <label>Optional Note for Blood Bank / Donors</label>
                <textarea
                  className="textarea"
                  rows={2}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="e.g. Report to ground floor blood bank desk."
                />
              </div>
            </div>
          )}

          {/* STEP 5: Review and submit */}
          {step === 5 && (
            <div>
              <h1 style={{ marginTop: 0, fontSize: '1.4rem' }}>Review & submit request</h1>
              <p style={{ color: 'var(--muted)', fontSize: '0.92rem', marginTop: 4 }}>
                Confirm everything looks right before alerting matching donors.
              </p>

              <div className="disclosure-panel" style={{ marginTop: 0, marginBottom: 14, display: 'flex', flexDirection: 'column', gap: 10 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                  <div><strong>Blood Required:</strong> {bloodGroup} • {component} • {units} unit(s)</div>
                  <button type="button" className="btn btn-sm" onClick={() => setStep(1)}>Edit</button>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                  <div><strong>Hospital:</strong> {hospitalName} ({locationLabel})</div>
                  <button type="button" className="btn btn-sm" onClick={() => setStep(3)}>Edit</button>
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                  <div><strong>Urgency & Contact:</strong> {urgency} • {requesterPhone}</div>
                  <button type="button" className="btn btn-sm" onClick={() => setStep(4)}>Edit</button>
                </div>
              </div>

              <button
                type="button"
                className="disclosure-btn"
                onClick={() => setShowAdvanced((v) => !v)}
                aria-expanded={showAdvanced}
                style={{ marginBottom: 12 }}
              >
                <span>Search radius & alert preferences ({radiusKm} km)</span>
                {showAdvanced ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
              </button>

              {showAdvanced && (
                <div className="disclosure-panel" style={{ marginBottom: 14 }}>
                  <div className="field">
                    <label>Initial Search Radius</label>
                    <select className="select" value={radiusKm} onChange={(e) => setRadiusKm(Number(e.target.value))}>
                      {RADIUS_STEPS.map((r) => (
                        <option key={r} value={r}>{r} km</option>
                      ))}
                    </select>
                  </div>
                  <label className="checkbox-row">
                    <input type="checkbox" checked={autoExpand} onChange={(e) => setAutoExpand(e.target.checked)} />
                    Auto-expand radius (1→3→5→10→15 km) if few donors match
                  </label>
                  <label className="checkbox-row">
                    <input type="checkbox" checked={autoNotify} onChange={(e) => setAutoNotify(e.target.checked)} />
                    Notify nearby consenting donors immediately
                  </label>
                  <label className="checkbox-row">
                    <input type="checkbox" checked={allowDuplicate} onChange={(e) => setAllowDuplicate(e.target.checked)} />
                    Allow creating alongside another active request with same reference
                  </label>
                </div>
              )}

              <MedicalDisclaimer compact />
            </div>
          )}

          <div className="wizard-actions">
            {step > 1 ? (
              <button type="button" className="btn btn-lg" onClick={() => setStep((s) => s - 1)}>
                <ArrowLeft size={17} /> Back
              </button>
            ) : (
              <button type="button" className="btn btn-lg" onClick={() => navigate('/dashboard')}>
                Cancel
              </button>
            )}

            {step < 5 ? (
              <button type="button" className="btn btn-primary btn-lg" style={{ flex: 1 }} onClick={handleNext}>
                Continue <ArrowRight size={17} />
              </button>
            ) : (
              <button type="submit" className="btn btn-primary btn-lg" style={{ flex: 1 }} disabled={busy}>
                {busy ? 'Submitting Request...' : 'Submit Blood Request'}
              </button>
            )}
          </div>
        </form>
      )}

      {/* STEP 6: MATCHING DONORS (LIVE POST-SUBMIT) */}
      {step === 6 && created && (
        <div>
          <div className="card card-accent">
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, color: 'var(--success)', marginBottom: 6 }}>
              <CheckCircle2 size={26} />
              <h1 style={{ margin: 0, fontSize: '1.35rem' }}>Request #{created.request_id} Submitted</h1>
            </div>
            <p style={{ color: 'var(--muted)', margin: '4px 0 12px' }}>
              Showing <strong>{searchResults.matches.length}</strong> potential matching donor(s) within{' '}
              <strong>{radiusKm} km</strong> of <strong>{hospitalName}</strong>.{' '}
              ({created.notify_summary?.sent_in_app ?? 0} in-app, {created.notify_summary?.sent_sms ?? 0} SMS alert(s) dispatched).
            </p>

            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              <button type="button" className="btn btn-primary" onClick={() => navigate(`/requests?id=${created.request_id}`)}>
                Track Request Responses
              </button>
              <button type="button" className={`btn ${viewMode === 'list' ? 'btn-primary' : ''}`} onClick={() => setViewMode('list')}>
                <List size={16} /> List
              </button>
              <button type="button" className={`btn ${viewMode === 'map' ? 'btn-primary' : ''}`} onClick={() => setViewMode('map')}>
                <Map size={16} /> Map
              </button>
              {nextRadius && (
                <button type="button" className="btn" onClick={handleExpandAfterSubmit} disabled={expanding}>
                  <Expand size={16} /> {expanding ? 'Expanding...' : `Expand to ${nextRadius} km`}
                </button>
              )}
            </div>
          </div>

          {expanding ? (
            <LoadingState label="Expanding search radius and checking donors..." />
          ) : viewMode === 'map' ? (
            <div className="card">
              <h3 style={{ marginTop: 0 }}>Approximate Matching Donor Zones ({searchResults.matches.length})</h3>
              <LeafletMap
                centerLat={Number(lat)}
                centerLon={Number(lon)}
                locationLabel={hospitalName}
                radiusKm={Number(radiusKm)}
                donors={searchResults.matches}
                bloodBanks={(searchResults.nearby_blood_banks || []).slice(0, 5)}
                height={380}
              />
            </div>
          ) : searchResults.matches.length === 0 ? (
            <div className="card">
              <EmptyState
                icon={Search}
                title={`No matching donors within ${radiusKm} km`}
                description="Expand your search radius or contact nearby verified blood centres directly."
                actionLabel={nextRadius ? `Expand Search to ${nextRadius} km` : undefined}
                onAction={nextRadius ? handleExpandAfterSubmit : undefined}
                secondaryLabel="Open Donation Centres"
                onSecondary={() => navigate('/discover?tab=banks')}
              />
            </div>
          ) : (
            <div className="card">
              <h3 style={{ marginTop: 0 }}>Potential Matching Donors ({searchResults.matches.length})</h3>
              <p style={{ fontSize: '0.84rem', color: 'var(--muted)', marginTop: 0 }}>
                Preliminary blood-group match only. Hospital staff must perform final cross-matching and medical screening.
              </p>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {searchResults.matches.map((m) => (
                  <div key={m.donor_id} style={{ padding: 14, borderRadius: 12, background: 'var(--bg)', border: '1px solid var(--border)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
                      <div>
                        <strong>{m.donor_name}</strong>{' '}
                        <span className="badge badge-red">{m.blood_group}</span>{' '}
                        <span className="badge badge-blue">~{m.distance_km} km</span>
                      </div>
                      <StatusBadge status={m.compatibility_type === 'Exact' ? 'Verified' : 'Searching'} />
                    </div>
                    <div style={{ fontSize: '0.85rem', color: 'var(--muted)', marginTop: 4 }}>
                      Area: {m.area_name} • Contact:{' '}
                      {m.consent_contact_share ? (
                        <a href={`tel:${m.contact_display}`} style={{ fontWeight: 700 }}>
                          <Phone size={13} style={{ verticalAlign: 'middle' }} /> {m.contact_display}
                        </a>
                      ) : (
                        <span>Shared after donor accepts</span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {searchResults.nearby_blood_banks?.length > 0 && (
            <div className="card">
              <h3 style={{ marginTop: 0 }}>Nearby Blood Centres</h3>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {searchResults.nearby_blood_banks.slice(0, 3).map((bb) => (
                  <div key={bb.id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8, padding: 12, borderRadius: 12, background: 'var(--bg)' }}>
                    <div>
                      <strong>{bb.name}</strong>
                      <div style={{ fontSize: '0.84rem', color: 'var(--muted)' }}>{bb.distance_km} km • {bb.operating_hours}</div>
                    </div>
                    <a href={`tel:${bb.contact_phone}`} className="btn btn-sm">
                      <Phone size={14} /> {bb.contact_phone}
                    </a>
                  </div>
                ))}
              </div>
            </div>
          )}

          <MedicalDisclaimer compact />
        </div>
      )}
    </div>
  );
}
