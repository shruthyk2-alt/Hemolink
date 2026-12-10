import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CalendarCheck,
  CheckCircle2,
  CheckSquare,
  ChevronDown,
  ChevronUp,
  HeartPulse,
  Phone,
  PhoneCall,
  ShieldAlert,
  Square,
} from 'lucide-react';
import { api } from '../api/client';
import { LoadingState, MetricCard, StatusBadge } from './CommonUI';

const SYMPTOM_OPTIONS = [
  'Dizziness',
  'Faintness',
  'Bruising',
  'Continued Bleeding',
  'Weakness',
  'Chest Pain / Breathing Difficulty',
  'Persistent Fainting',
  'Other',
];

export default function AftercareSection() {
  const [tab, setTab] = useState('checklist');
  const [data, setData] = useState(null);
  const [symptomType, setSymptomType] = useState('Dizziness');
  const [severity, setSeverity] = useState('Mild');
  const [notes, setNotes] = useState('');
  const [followupNote, setFollowupNote] = useState('');
  const [lastReport, setLastReport] = useState(null);
  const [showSiteCare, setShowSiteCare] = useState(false);
  const [busyFollowup, setBusyFollowup] = useState(false);
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');

  const loadOverview = async () => {
    try {
      const res = await api.getAftercareOverview();
      setData(res);
    } catch (e) {
      setError(e.message);
    }
  };

  useEffect(() => {
    loadOverview();
  }, []);

  if (!data) {
    return error ? <div className="banner-error">{error}</div> : <LoadingState label="Loading HEMOLINK Aftercare..." />;
  }

  const handleToggleChecklist = async (item) => {
    setError('');
    try {
      await api.toggleAftercareChecklist({
        item_key: item.key,
        completed: !item.completed,
        donation_id: data.latest_donation?.id || null,
      });
      loadOverview();
    } catch (e) {
      setError(e.message);
    }
  };

  const handlePrefChange = async (field) => {
    setError('');
    setMsg('');
    const nextPrefs = { ...data.preferences, [field]: !data.preferences[field] };
    try {
      await api.updateAftercarePreferences(nextPrefs);
      setData({ ...data, preferences: nextPrefs });
      setMsg('Recovery preferences saved.');
    } catch (e) {
      setError(e.message);
    }
  };

  const handleReportSymptom = async (e) => {
    e.preventDefault();
    setError('');
    setMsg('');
    try {
      const res = await api.reportAftercareSymptom({
        symptom_type: symptomType,
        severity,
        notes,
        donation_id: data.latest_donation?.id || null,
      });
      setLastReport(res);
      setNotes('');
      if (res.followup) {
        setMsg(
          `Emergency follow-up alert logged for ${res.followup.hospital_name}. Call ${res.followup.hospital_phone} or 112 right away if symptoms persist.`
        );
      }
      loadOverview();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleRequestHospitalCall = async (reason) => {
    setError('');
    setMsg('');
    setBusyFollowup(true);
    try {
      const res = await api.requestHospitalFollowup({
        reason,
        notes: followupNote,
        donation_id: data.latest_donation?.id || null,
      });
      setFollowupNote('');
      setMsg(
        `Wellness follow-up logged for ${res.followup.hospital_name} (${res.followup.hospital_phone}). Once the hospital checks in, confirm your wellness status below.`
      );
      await loadOverview();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyFollowup(false);
    }
  };

  const handleConfirmHospitalCall = async (followupId, doingWell) => {
    setError('');
    setMsg('');
    setBusyFollowup(true);
    try {
      const res = await api.confirmHospitalFollowup(followupId, {
        doing_well: doingWell,
      });
      setMsg(
        doingWell
          ? `Confirmed: ${res.followup.hospital_name} wellness check complete — glad you are doing well!`
          : 'Urgent medical attention advised. Please call 112 or visit emergency care immediately.'
      );
      await loadOverview();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyFollowup(false);
    }
  };

  const completedCount = data.checklist.filter((c) => c.completed).length;
  const allStepsDone = completedCount === data.checklist.length;
  const elig = data.eligibility;
  const hosp = data.collecting_hospital || {
    hospital_name: 'Collecting Blood Centre',
    hospital_phone: '104 / 112',
  };
  const followups = data.followups || [];

  return (
    <div>
      <div className="card card-accent">
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, color: 'var(--primary)' }}>
          <HeartPulse size={24} />
          <div>
            <h2 style={{ margin: 0, fontSize: '1.3rem' }}>HEMOLINK AFTERCARE</h2>
            <div style={{ color: 'var(--muted)', fontSize: '0.88rem' }}>Calm recovery guidance after every donation.</div>
          </div>
        </div>
      </div>

      {msg && <div className="banner-success">{msg}</div>}
      {error && <div className="banner-error">{error}</div>}

      <div className="grid-3">
        <MetricCard label="Checklist" value={`${completedCount} / ${data.checklist.length}`} subtext="Recovery tasks" />
        <MetricCard
          label="Next Screening"
          value={elig.estimated_eligible_date || 'Ready'}
          subtext={elig.days_remaining > 0 ? `${elig.days_remaining} day(s) left` : `${elig.component} interval met`}
        />
        <MetricCard
          label="Verified Donations"
          value={data.history.length}
          subtext={data.latest_donation ? `Last: ${data.latest_donation.donation_date}` : 'None recorded'}
        />
      </div>

      <div className="banner-info" style={{ fontSize: '0.84rem' }}>
        <CalendarCheck size={15} style={{ verticalAlign: 'middle', marginRight: 6 }} />
        <strong>Eligibility Notice:</strong> {elig.note}
      </div>

      <div className="tabs">
        <button className={`tab-btn ${tab === 'checklist' ? 'active' : ''}`} onClick={() => setTab('checklist')}>
          Recovery Checklist
        </button>
        <button className={`tab-btn ${tab === 'symptoms' ? 'active' : ''}`} onClick={() => setTab('symptoms')}>
          Symptom Check
        </button>
        <button className={`tab-btn ${tab === 'guides' ? 'active' : ''}`} onClick={() => setTab('guides')}>
          Reminders & Guide
        </button>
      </div>

      {tab === 'checklist' && (
        <>
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Immediate Aftercare Checklist</h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {data.checklist.map((item) => (
                <button
                  type="button"
                  key={item.key}
                  onClick={() => handleToggleChecklist(item)}
                  style={{
                    display: 'flex',
                    alignItems: 'flex-start',
                    gap: 12,
                    padding: 13,
                    borderRadius: 12,
                    border: '1px solid var(--border)',
                    background: item.completed ? 'var(--success-bg)' : 'var(--bg)',
                    textAlign: 'left',
                    cursor: 'pointer',
                    fontFamily: 'inherit',
                  }}
                >
                  {item.completed ? (
                    <CheckSquare size={21} color="#27845B" style={{ flexShrink: 0, marginTop: 2 }} />
                  ) : (
                    <Square size={21} color="#5e5855" style={{ flexShrink: 0, marginTop: 2 }} />
                  )}
                  <div>
                    <div style={{ fontWeight: 700, color: 'var(--text)' }}>{item.title}</div>
                    <div style={{ fontSize: '0.85rem', color: 'var(--muted)', marginTop: 2 }}>{item.detail}</div>
                  </div>
                </button>
              ))}
            </div>

            <div style={{ marginTop: 14 }}>
              <button
                type="button"
                className="disclosure-btn"
                onClick={() => setShowSiteCare((v) => !v)}
                aria-expanded={showSiteCare}
              >
                <span>Donation-Site Bandage & Arm Care</span>
                {showSiteCare ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
              </button>
              {showSiteCare && (
                <div className="disclosure-panel">
                  <ul style={{ paddingLeft: 18, margin: 0, fontSize: '0.86rem' }}>
                    {data.site_care.map((tip, i) => (
                      <li key={i} style={{ marginBottom: 6 }}>{tip}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </div>

          {/* Hospital Wellness & Emergency Follow-Up Call (Directly after Aftercare Steps) */}
          <div className="card card-editorial">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 10 }}>
              <div>
                <div className="eyebrow-pill" style={{ marginBottom: 8 }}>Hospital Wellness Follow-Up</div>
                <h3 style={{ margin: '2px 0 4px', fontSize: '1.16rem' }}>
                  Emergency & Post-Donation Check-In Call
                </h3>
                <p style={{ margin: 0, fontSize: '0.88rem', color: 'var(--muted)' }}>
                  Collecting Centre: <strong style={{ color: 'var(--text)' }}>{hosp.hospital_name}</strong>
                  {hosp.donation_date ? ` (${hosp.donation_date})` : ''} • Desk:{' '}
                  <strong>{hosp.hospital_phone}</strong>
                </p>
              </div>
              {allStepsDone && <span className="badge badge-green">All 5 Aftercare Steps Complete</span>}
            </div>

            <p style={{ fontSize: '0.88rem', color: 'var(--text)', marginTop: 10, marginBottom: 12 }}>
              In case of any emergency or discomfort after completing aftercare, request a follow-up check-in call from{' '}
              <strong>{hosp.hospital_name}</strong> to confirm you are doing well, or call the hospital desk directly.
            </p>

            <div className="field" style={{ marginBottom: 10 }}>
              <label htmlFor="followup-note-input">Optional message for hospital donor-care desk</label>
              <input
                id="followup-note-input"
                className="input"
                value={followupNote}
                onChange={(e) => setFollowupNote(e.target.value)}
                placeholder="e.g. Feeling slightly lightheaded after getting home — please call."
              />
            </div>

            <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
              <button
                type="button"
                className="btn btn-primary"
                disabled={busyFollowup}
                onClick={() =>
                  handleRequestHospitalCall(
                    allStepsDone ? 'Post-Aftercare Emergency / Wellness Check-In' : 'Emergency Hospital Wellness Call Request'
                  )
                }
              >
                <PhoneCall size={16} /> Request Hospital Follow-Up Call
              </button>
              <a href={`tel:${hosp.hospital_phone}`} className="btn">
                <Phone size={16} /> Call {hosp.hospital_name}
              </a>
              <a href="tel:112" className="btn">
                <AlertTriangle size={16} color="#842536" /> Emergency (112)
              </a>
            </div>

            {followups.length > 0 && (
              <div style={{ marginTop: 16, paddingTop: 14, borderTop: '1px solid var(--border)' }}>
                <div style={{ fontSize: '0.82rem', fontWeight: 700, textTransform: 'uppercase', color: 'var(--muted)', marginBottom: 10 }}>
                  Hospital Follow-Up Call Log ({followups.length})
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                  {followups.slice(0, 5).map((f) => (
                    <div
                      key={f.id}
                      style={{
                        padding: 13,
                        borderRadius: 12,
                        background: 'var(--bg)',
                        border: '1px solid var(--border)',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
                        <div>
                          <strong>{f.hospital_name}</strong> • <span style={{ fontSize: '0.84rem', color: 'var(--muted)' }}>{f.trigger_reason}</span>
                        </div>
                        <StatusBadge status={f.status} />
                      </div>
                      {f.symptom_summary && (
                        <div style={{ fontSize: '0.84rem', color: 'var(--text)', marginTop: 4 }}>
                          Note: {f.symptom_summary}
                        </div>
                      )}
                      {f.donor_status_note && (
                        <div style={{ fontSize: '0.83rem', color: 'var(--muted)', marginTop: 4 }}>
                          {f.donor_status_note}
                        </div>
                      )}
                      {f.status === 'Pending Hospital Callback' && (
                        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 10 }}>
                          <button
                            type="button"
                            className="btn btn-sm btn-success"
                            disabled={busyFollowup}
                            onClick={() => handleConfirmHospitalCall(f.id, true)}
                          >
                            <CheckCircle2 size={14} /> Hospital Called — Doing Good
                          </button>
                          <button
                            type="button"
                            className="btn btn-sm"
                            disabled={busyFollowup}
                            onClick={() => handleConfirmHospitalCall(f.id, false)}
                          >
                            Still Unwell — Urgent Help
                          </button>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </>
      )}

      {tab === 'symptoms' && (
        <div className="card">
          <h3 style={{ marginTop: 0 }}>How Are You Feeling?</h3>
          <p style={{ fontSize: '0.86rem', color: 'var(--muted)', marginTop: 0 }}>
            Tap a symptom to view safe recovery guidance. Urgent or severe symptoms automatically log an emergency
            follow-up callback request to <strong>{hosp.hospital_name}</strong> ({hosp.hospital_phone}).
          </p>

          {lastReport && (
            <div className={lastReport.urgent_attention_advised ? 'banner-error' : 'banner-info'}>
              {lastReport.urgent_attention_advised && (
                <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontWeight: 800, marginBottom: 4 }}>
                  <ShieldAlert size={17} /> URGENT MEDICAL ATTENTION ADVISED
                </div>
              )}
              <div>{lastReport.guidance_shown}</div>
              {lastReport.followup && (
                <div style={{ marginTop: 8, paddingTop: 8, borderTop: '1px solid rgba(132,37,54,0.2)', fontSize: '0.84rem' }}>
                  <strong>Hospital Callback Alert Logged:</strong> {lastReport.followup.hospital_name} (
                  <a href={`tel:${lastReport.followup.hospital_phone}`}>{lastReport.followup.hospital_phone}</a>) — Status:{' '}
                  <strong>{lastReport.followup.status}</strong>.
                </div>
              )}
            </div>
          )}

          <form onSubmit={handleReportSymptom}>
            <div className="form-grid">
              <div className="field">
                <label>Symptom</label>
                <select className="select" value={symptomType} onChange={(e) => setSymptomType(e.target.value)}>
                  {SYMPTOM_OPTIONS.map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label>Severity</label>
                <select className="select" value={severity} onChange={(e) => setSeverity(e.target.value)}>
                  <option value="Mild">Mild</option>
                  <option value="Moderate">Moderate</option>
                  <option value="Severe">Severe</option>
                </select>
              </div>
            </div>
            <div className="field">
              <label>Optional Notes</label>
              <textarea
                className="textarea"
                rows={2}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="When did it start or how do you feel?"
              />
            </div>
            <button className="btn btn-primary btn-lg btn-block" type="submit">
              Get Safe Guidance & Log Symptom
            </button>
          </form>

          <div className="banner-warning" style={{ marginTop: 14, marginBottom: 0, fontSize: '0.82rem' }}>
            <AlertTriangle size={14} style={{ verticalAlign: 'middle', marginRight: 6 }} />
            <strong>Emergency Care (112):</strong> Call emergency care right away for severe symptoms, or contact{' '}
            <strong>{hosp.hospital_name}</strong> (<a href={`tel:${hosp.hospital_phone}`}>{hosp.hospital_phone}</a>).
          </div>
        </div>
      )}

      {tab === 'guides' && (
        <>
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Recovery Reminders</h3>
            <label className="checkbox-row">
              <input type="checkbox" checked={data.preferences.hydration_reminder} onChange={() => handlePrefChange('hydration_reminder')} />
              Hydration reminders (extra fluids for 24–48 hrs)
            </label>
            <label className="checkbox-row">
              <input type="checkbox" checked={data.preferences.rest_reminder} onChange={() => handlePrefChange('rest_reminder')} />
              Rest & avoid heavy lifting reminder
            </label>
            <label className="checkbox-row">
              <input type="checkbox" checked={data.preferences.site_check_reminder} onChange={() => handlePrefChange('site_check_reminder')} />
              Donation-site check reminder
            </label>
            <label className="checkbox-row">
              <input type="checkbox" checked={data.preferences.centre_instructions_reminder} onChange={() => handlePrefChange('centre_instructions_reminder')} />
              Follow donation-centre instructions reminder
            </label>
            <label className="checkbox-row">
              <input type="checkbox" checked={data.preferences.eligibility_reminder} onChange={() => handlePrefChange('eligibility_reminder')} />
              Next donation eligibility reminder
            </label>
            <label className="checkbox-row">
              <input type="checkbox" checked={data.preferences.is_first_time_donor} onChange={() => handlePrefChange('is_first_time_donor')} />
              Show First-Time Donor Recovery Guide
            </label>
          </div>

          {data.preferences.is_first_time_donor && (
            <div className="card">
              <h3 style={{ marginTop: 0 }}>First-Time Donor Recovery Guide</h3>
              <p style={{ fontSize: '0.9rem', color: 'var(--text)' }}>{data.first_time_guide.what_happens}</p>
              <div className="grid-3">
                <div style={{ background: 'var(--bg)', padding: 12, borderRadius: 12 }}>
                  <strong>Normal Reactions</strong>
                  <ul style={{ paddingLeft: 18, fontSize: '0.84rem', marginBottom: 0 }}>
                    {data.first_time_guide.common_reactions.map((x, i) => <li key={i}>{x}</li>)}
                  </ul>
                </div>
                <div style={{ background: 'var(--bg)', padding: 12, borderRadius: 12 }}>
                  <strong>Self-Care</strong>
                  <ul style={{ paddingLeft: 18, fontSize: '0.84rem', marginBottom: 0 }}>
                    {data.first_time_guide.self_care.map((x, i) => <li key={i}>{x}</li>)}
                  </ul>
                </div>
                <div style={{ background: 'var(--bg)', padding: 12, borderRadius: 12 }}>
                  <strong>What to Avoid Today</strong>
                  <ul style={{ paddingLeft: 18, fontSize: '0.84rem', marginBottom: 0 }}>
                    {data.first_time_guide.avoid.map((x, i) => <li key={i}>{x}</li>)}
                  </ul>
                </div>
              </div>
              <p style={{ fontSize: '0.85rem', color: 'var(--primary-dark)', marginBottom: 0 }}>
                <strong>When to seek assistance:</strong> {data.first_time_guide.when_to_seek_help}
              </p>
            </div>
          )}
        </>
      )}

      <div className="banner-warning" style={{ fontSize: '0.82rem', marginTop: 12 }}>
        <strong>Medical Content Guidance:</strong> {data.medical_review_note}
        {data.medical_guidance && (
          <div style={{ marginTop: 4, color: 'var(--muted)' }}>
            Sources: {(data.medical_guidance.sources || []).join(' • ')} (Reviewed: {data.medical_guidance.reviewed_date})
          </div>
        )}
      </div>
    </div>
  );
}
