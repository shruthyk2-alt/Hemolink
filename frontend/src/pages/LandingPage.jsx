import React from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, HeartPulse, Lock, ShieldCheck, Smartphone } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { HemolinkHeroIllustration, HemolinkLogo } from '../components/HemolinkLogo';
import { MedicalDisclaimer } from '../components/CommonUI';

export default function LandingPage() {
  const { user } = useAuth();
  const navigate = useNavigate();

  const homePath = user?.role === 'Blood Donor' ? '/donor-dashboard' : '/dashboard';

  if (user) {
    const isDonor = user.role === 'Blood Donor';
    return (
      <div className="flow-container">
        <div className="action-hero">
          <div style={{ fontSize: '0.76rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.12em', opacity: 0.88 }}>
            Welcome back
          </div>
          <h1 style={{ fontSize: '1.75rem', marginTop: 6 }}>{user.full_name}</h1>
          <p>
            {isDonor
              ? 'Manage your voluntary donation visits, nearby urgent requests, and post-donation care.'
              : 'Start a guided blood request, view nearby matching donors, and coordinate calmly.'}
          </p>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginTop: 20 }}>
            <button className="btn btn-lg btn-hero" onClick={() => navigate(homePath)}>
              Open My Dashboard <ArrowRight size={18} />
            </button>
            <button
              className="btn btn-lg btn-hero-ghost"
              onClick={() => navigate(isDonor ? '/donate-blood' : '/create-request')}
            >
              {isDonor ? 'Donate Blood' : 'Create Blood Request'}
            </button>
          </div>
        </div>
        <MedicalDisclaimer compact />
      </div>
    );
  }

  return (
    <div style={{ maxWidth: 860, margin: '14px auto 0' }}>
      <div className="card card-editorial" style={{ padding: '36px 32px' }}>
        <div className="grid-split" style={{ alignItems: 'center', gap: 32 }}>
          <div>
            <div style={{ marginBottom: 14 }}>
              <span className="eyebrow-pill">Voluntary Blood Care Network</span>
            </div>

            <HemolinkLogo size={40} />

            <h1 style={{ fontSize: '2.15rem', fontWeight: 600, margin: '20px 0 14px', lineHeight: 1.15, color: 'var(--text)' }}>
              Connecting lives, one donation at a time.
            </h1>

            <p style={{ color: 'var(--muted)', fontSize: '0.99rem', margin: '0 0 26px', lineHeight: 1.65 }}>
              A calm, privacy-first platform bringing urgent blood requests, voluntary donors, planned centre visits, and
              WHO-aligned post-donation recovery into one place.
            </p>

            <button
              type="button"
              className="btn btn-primary btn-lg btn-block"
              style={{ maxWidth: 320 }}
              onClick={() => navigate('/auth')}
            >
              <Smartphone size={18} /> Get Started <ArrowRight size={18} />
            </button>

            <div style={{ marginTop: 15, display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap', fontSize: '0.88rem', color: 'var(--muted)' }}>
              <span>Already registered?</span>
              <button
                type="button"
                onClick={() => navigate('/auth?mode=signin')}
                style={{
                  background: 'none',
                  border: 'none',
                  color: 'var(--primary)',
                  fontWeight: 700,
                  cursor: 'pointer',
                  padding: 0,
                  textDecoration: 'underline',
                  fontFamily: 'inherit',
                  fontSize: '0.88rem',
                }}
              >
                Continue with phone number
              </button>
              <span aria-hidden="true">•</span>
              <button
                type="button"
                onClick={() => navigate('/auth?demo=1')}
                style={{
                  background: 'none',
                  border: 'none',
                  color: 'var(--success)',
                  fontWeight: 700,
                  cursor: 'pointer',
                  padding: 0,
                  textDecoration: 'underline',
                  fontFamily: 'inherit',
                  fontSize: '0.88rem',
                }}
              >
                Try Demo
              </button>
            </div>

            <div className="trust-strip">
              <span className="trust-item">
                <Lock size={14} color="#842536" /> Consent-first privacy
              </span>
              <span className="trust-item">
                <ShieldCheck size={14} color="#27845B" /> NBTC / WHO aligned
              </span>
              <span className="trust-item">
                <HeartPulse size={14} color="#842536" /> Guided aftercare
              </span>
            </div>
          </div>

          <div style={{ display: 'flex', justifyContent: 'center' }}>
            <HemolinkHeroIllustration />
          </div>
        </div>
      </div>

      <MedicalDisclaimer compact />
    </div>
  );
}
