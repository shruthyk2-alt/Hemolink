import React from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowRight, ShieldCheck, Smartphone } from 'lucide-react';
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
          <div style={{ fontSize: '0.78rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: 1, opacity: 0.88 }}>
            Welcome back
          </div>
          <h1 style={{ fontSize: '1.65rem', marginTop: 4 }}>{user.full_name}</h1>
          <p>
            {isDonor
              ? 'Ready to book a donation visit, respond to nearby blood needs, or check your recovery care.'
              : 'Need blood for a patient? Start a guided request or check active donor responses.'}
          </p>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginTop: 18 }}>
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
    <div style={{ maxWidth: 820, margin: '12px auto 0' }}>
      <div className="card" style={{ padding: '32px 26px', borderTop: '4px solid var(--primary)' }}>
        <div className="grid-split" style={{ alignItems: 'center', gap: 28 }}>
          <div>
            <HemolinkLogo size={42} />

            <h1 style={{ fontSize: '2rem', fontWeight: 800, margin: '18px 0 12px', lineHeight: 1.18, color: 'var(--text)' }}>
              Connecting lives, one donation at a time.
            </h1>

            <p style={{ color: 'var(--muted)', fontSize: '0.98rem', margin: '0 0 24px', lineHeight: 1.6 }}>
              HEMOLINK brings urgent blood requests, voluntary donors, planned centre visits, and post-donation recovery
              together in one trusted healthcare platform.
            </p>

            <button
              type="button"
              className="btn btn-primary btn-lg btn-block"
              style={{ maxWidth: 320 }}
              onClick={() => navigate('/auth')}
            >
              <Smartphone size={18} /> Get Started <ArrowRight size={18} />
            </button>

            <div style={{ marginTop: 14, display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', fontSize: '0.88rem', color: 'var(--muted)' }}>
              <span>Already have an account?</span>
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
            </div>

            <div style={{ marginTop: 20, paddingTop: 14, borderTop: '1px solid var(--border)', display: 'flex', alignItems: 'center', gap: 8, fontSize: '0.82rem', color: 'var(--muted)' }}>
              <ShieldCheck size={16} color="#27845B" style={{ flexShrink: 0 }} />
              <span>One verified mobile account lets you request blood or donate whenever needed.</span>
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
