import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Award, Camera, CheckCircle2, Download, ExternalLink, Printer, X } from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { readPhotoAsDataUrl } from '../utils/imageUpload';
import { downloadCertificateFile, openPrintCertificateWindow } from '../utils/certificateActions';

export default function MarkDonationDoneCard({
  appointments = [],
  onCompleted,
  compact = false,
}) {
  const { user, meta } = useAuth();
  const navigate = useNavigate();

  const activeAppointments = appointments.filter((a) => !['Cancelled', 'Completed'].includes(a.status));
  const components = meta?.blood_components || ['Whole Blood / RBC', 'Plasma', 'Platelets'];

  const [expanded, setExpanded] = useState(!compact);
  const [selectedApptId, setSelectedApptId] = useState('');
  const [centreName, setCentreName] = useState('');
  const [component, setComponent] = useState('Whole Blood / RBC');
  const [notes, setNotes] = useState('');
  const [photoData, setPhotoData] = useState('');
  const [photoCaption, setPhotoCaption] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [completionResult, setCompletionResult] = useState(null);

  useEffect(() => {
    if (activeAppointments.length > 0 && !selectedApptId) {
      setSelectedApptId(String(activeAppointments[0].id));
      setCentreName(activeAppointments[0].centre_name || '');
      setComponent(activeAppointments[0].donation_type || 'Whole Blood / RBC');
    }
  }, [activeAppointments.length]);

  const handleSelectAppt = (val) => {
    setSelectedApptId(val);
    if (!val) {
      return;
    }
    const found = activeAppointments.find((a) => String(a.id) === val);
    if (found) {
      setCentreName(found.centre_name || '');
      setComponent(found.donation_type || 'Whole Blood / RBC');
    }
  };

  const handlePhotoPick = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError('');
    try {
      const dataUrl = await readPhotoAsDataUrl(file);
      setPhotoData(dataUrl);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      const payload = {
        appointment_id: selectedApptId ? Number(selectedApptId) : null,
        centre_name: centreName.trim() || undefined,
        component,
        notes: notes.trim(),
        photo_data: photoData || undefined,
        photo_caption: photoCaption.trim() || undefined,
      };
      const res = selectedApptId
        ? await api.completeAppointmentDonation(Number(selectedApptId), payload)
        : await api.markDonationDone(payload);
      setCompletionResult(res);
      setPhotoData('');
      setPhotoCaption('');
      setNotes('');
      setSelectedApptId('');
      if (onCompleted) {
        await onCompleted(res);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const cert = completionResult?.certificate;

  return (
    <div className="card card-accent">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
          <CheckCircle2 size={22} color="#27845B" />
          <div>
            <h3 style={{ margin: 0, fontSize: '1.08rem' }}>Just Donated? Mark Blood Donation Done</h3>
            <div style={{ fontSize: '0.84rem', color: 'var(--muted)', marginTop: 2 }}>
              Earn <strong>+10 HemoPoints (HP)</strong>, receive your <strong>Certificate of Appreciation</strong>, and optionally upload a photo to Community.
            </div>
          </div>
        </div>

        {compact && !completionResult && (
          <button
            type="button"
            className={`btn btn-sm ${expanded ? '' : 'btn-success'}`}
            onClick={() => setExpanded((v) => !v)}
          >
            {expanded ? 'Hide Form' : 'Blood Donation Done'}
          </button>
        )}
      </div>

      {error && <div className="banner-error" style={{ marginTop: 12 }}>{error}</div>}

      {completionResult && (
        <div className="banner-success" style={{ marginTop: 12, padding: 14 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 700, fontSize: '0.98rem' }}>
            <Award size={18} />
            <span>{completionResult.message}</span>
          </div>
          <div style={{ fontSize: '0.86rem', marginTop: 6 }}>
            Updated Balance: <strong>{completionResult.total_points} HP</strong> ({completionResult.tier?.badge} {completionResult.tier?.name})
            {cert && (
              <>
                {' '}• Certificate ID: <code>{cert.certificate_ref}</code>
              </>
            )}
            {completionResult.community_post && ' • Photo shared to Community!'}
          </div>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 12 }}>
            <button
              type="button"
              className="btn btn-sm btn-primary"
              onClick={() => openPrintCertificateWindow().catch((err) => setError(err.message))}
            >
              <Printer size={15} /> Print / Save Certificate PDF
            </button>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => downloadCertificateFile(user?.full_name).catch((err) => setError(err.message))}
            >
              <Download size={15} /> Download Certificate
            </button>
            {cert && (
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => navigate(`/verify/${encodeURIComponent(cert.certificate_ref)}`)}
              >
                <ExternalLink size={15} /> Verify QR
              </button>
            )}
            <button type="button" className="btn btn-sm" onClick={() => navigate('/community')}>
              <Camera size={15} /> Community & Photos
            </button>
            <button type="button" className="btn btn-sm" onClick={() => navigate('/aftercare')}>
              Open Aftercare
            </button>
          </div>
        </div>
      )}

      {expanded && (
        <form onSubmit={handleSubmit} style={{ marginTop: 14, paddingTop: 14, borderTop: '1px solid var(--border)' }}>
          <div className="form-grid">
            {activeAppointments.length > 0 && (
              <div className="field">
                <label>Link Scheduled Visit (optional)</label>
                <select
                  className="select"
                  value={selectedApptId}
                  onChange={(e) => handleSelectAppt(e.target.value)}
                >
                  <option value="">Walk-in / Blood Request Donation (No appointment)</option>
                  {activeAppointments.map((a) => (
                    <option key={a.id} value={String(a.id)}>
                      #{a.id} — {a.centre_name} ({a.preferred_date})
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div className="field">
              <label>Hospital / Blood Donation Centre</label>
              <input
                className="input"
                placeholder="e.g. St. John's Medical College Blood Bank"
                value={centreName}
                onChange={(e) => setCentreName(e.target.value)}
                required={!selectedApptId}
              />
            </div>

            <div className="field">
              <label>Donation Type / Component</label>
              <select className="select" value={component} onChange={(e) => setComponent(e.target.value)}>
                {components.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="field">
            <label>Notes (optional)</label>
            <input
              className="input"
              placeholder="Any short note about your donation experience"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
          </div>

          <div
            style={{
              padding: 12,
              borderRadius: 12,
              background: 'var(--bg)',
              border: '1px dashed var(--border)',
              marginBottom: 14,
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8 }}>
              <label style={{ fontWeight: 700, fontSize: '0.88rem', display: 'flex', alignItems: 'center', gap: 6, margin: 0 }}>
                <Camera size={16} color="#842536" /> Share a Photo in Community (optional)
              </label>
              <input
                type="file"
                accept="image/png,image/jpeg,image/webp,image/gif"
                onChange={handlePhotoPick}
                style={{ fontSize: '0.84rem' }}
              />
            </div>
            {photoData && (
              <div style={{ marginTop: 10 }}>
                <div style={{ position: 'relative', display: 'inline-block' }}>
                  <img
                    src={photoData}
                    alt="Selected donation preview"
                    style={{ maxHeight: 150, borderRadius: 10, border: '1px solid var(--border)', display: 'block' }}
                  />
                  <button
                    type="button"
                    aria-label="Remove photo"
                    onClick={() => setPhotoData('')}
                    style={{
                      position: 'absolute',
                      top: 6,
                      right: 6,
                      width: 24,
                      height: 24,
                      borderRadius: 999,
                      border: 'none',
                      background: 'rgba(37,37,37,0.78)',
                      color: '#fff',
                      cursor: 'pointer',
                      display: 'inline-flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                    }}
                  >
                    <X size={14} />
                  </button>
                </div>
                <input
                  className="input"
                  style={{ marginTop: 8 }}
                  placeholder="Write a short caption for the Community photo wall..."
                  value={photoCaption}
                  onChange={(e) => setPhotoCaption(e.target.value)}
                  maxLength={280}
                />
              </div>
            )}
          </div>

          <button className="btn btn-success btn-lg" type="submit" disabled={busy}>
            <CheckCircle2 size={18} />
            {busy ? 'Recording Donation...' : 'Blood Donation Done (+10 HP & Certificate)'}
          </button>
        </form>
      )}
    </div>
  );
}
