import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { CheckCircle2, Search, ShieldAlert } from 'lucide-react';
import { api } from '../api/client';
import { HeroBanner } from '../components/CommonUI';

export default function CertificateVerifyPage() {
  const { certRef } = useParams();
  const navigate = useNavigate();
  const [inputRef, setInputRef] = useState(certRef || '');
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const runVerify = async (code) => {
    if (!code || !code.trim()) return;
    setLoading(true);
    setError('');
    setResult(null);
    try {
      const res = await api.verifyCertificate(code.trim());
      setResult(res.certificate);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (certRef) {
      setInputRef(certRef);
      runVerify(certRef);
    }
  }, [certRef]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!inputRef.trim()) return;
    navigate(`/verify/${encodeURIComponent(inputRef.trim())}`);
  };

  return (
    <div style={{ maxWidth: 640, margin: '0 auto' }}>
      <HeroBanner
        title="Certificate Verification"
        subtitle="Verify the authenticity of a HEMOLINK Certificate of Appreciation"
      />

      <div className="card">
        <form onSubmit={handleSubmit} style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <input
            className="input"
            style={{ flex: 1, minWidth: 220 }}
            value={inputRef}
            onChange={(e) => setInputRef(e.target.value)}
            placeholder="Enter Certificate ID (e.g. HEMO-CERT-...)"
          />
          <button className="btn btn-primary" type="submit" disabled={loading}>
            <Search size={16} /> {loading ? 'Checking...' : 'Verify'}
          </button>
        </form>
      </div>

      {error && (
        <div className="card" style={{ borderLeft: '4px solid var(--primary)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: 'var(--primary)', fontWeight: 700 }}>
            <ShieldAlert size={20} /> Verification Failed
          </div>
          <p style={{ marginBottom: 0, color: 'var(--muted)' }}>{error}</p>
        </div>
      )}

      {result && (
        <div className="card card-accent">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, color: 'var(--success)', marginBottom: 10 }}>
            <CheckCircle2 size={24} />
            <h3 style={{ margin: 0 }}>Authentic HEMOLINK Recognition Record</h3>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8, fontSize: '0.94rem' }}>
            <div><strong>Certificate ID:</strong> <code>{result.certificate_ref}</code></div>
            <div><strong>Recipient:</strong> {result.recipient_name}</div>
            <div><strong>Recognition Tier:</strong> {result.recognition_tier}</div>
            <div><strong>HemoPoints (HP):</strong> {result.hemopoints} HP (non-monetary)</div>
            <div><strong>Verified Contributions:</strong> {result.verified_donations}</div>
            {result.last_donation_date && (
              <div><strong>Last Verified Donation:</strong> {result.last_donation_date}</div>
            )}
            <div><strong>Issued Date:</strong> {result.issued_date}</div>
          </div>
          <div className="banner-info" style={{ marginTop: 14, marginBottom: 0, fontSize: '0.82rem' }}>
            Personal phone numbers and residential details are protected and never exposed in certificate verification.
          </div>
        </div>
      )}
    </div>
  );
}
