import React, { useState } from 'react';
import { ChevronDown, ChevronUp, ShieldCheck } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export const STATUS_DISPLAY = {
  Open: 'Request submitted',
  Searching: 'Searching for donors',
  'Responses Received': 'Responses received',
  'Donor Coordination': 'Donation coordination',
  Fulfilled: 'Fulfilment confirmed',
  Closed: 'Request closed',
};

export function HeroBanner({ title, subtitle, kicker = 'HEMOLINK' }) {
  return (
    <div className="hero-banner">
      <div className="hero-kicker">{kicker}</div>
      <h1 className="hero-title">{title}</h1>
      {subtitle && <p className="hero-sub">{subtitle}</p>}
    </div>
  );
}

export function MetricCard({ label, value, subtext }) {
  return (
    <div className="metric-card">
      <div className="metric-label">{label}</div>
      <div className="metric-value">{value}</div>
      {subtext && <div className="metric-sub">{subtext}</div>}
    </div>
  );
}

export function StatusBadge({ status, friendly = false }) {
  const map = {
    Open: 'badge-blue',
    Searching: 'badge-amber',
    'Responses Received': 'badge-blue',
    'Donor Coordination': 'badge-amber',
    Fulfilled: 'badge-green',
    Closed: 'badge-gray',
    Verified: 'badge-green',
    'Pending Verification': 'badge-amber',
    Unverified: 'badge-gray',
    Interested: 'badge-green',
    Declined: 'badge-gray',
    Delivered: 'badge-green',
    'Delivered (Mock)': 'badge-green',
    'Retried & Delivered': 'badge-green',
    Sent: 'badge-green',
    Failed: 'badge-red',
    Resolved: 'badge-green',
    Dismissed: 'badge-gray',
    'Pending confirmation': 'badge-amber',
    Confirmed: 'badge-green',
    Rescheduled: 'badge-blue',
    Cancelled: 'badge-gray',
    Completed: 'badge-green',
    'Pending Hospital Callback': 'badge-amber',
    'Confirmed — Donor Doing Well': 'badge-green',
    'Urgent Attention Advised': 'badge-red',
  };
  const label = friendly ? STATUS_DISPLAY[status] || status : status;
  return <span className={`badge ${map[status] || 'badge-gray'}`}>{label}</span>;
}

export function LoadingState({ label = 'Loading...' }) {
  return (
    <div className="card">
      <div className="loading-box" role="status" aria-live="polite">
        <span className="spinner" aria-hidden="true" />
        <span>{label}</span>
      </div>
    </div>
  );
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  actionLabel,
  onAction,
  secondaryLabel,
  onSecondary,
}) {
  return (
    <div className="empty-state">
      {Icon && <Icon size={28} color="#842536" aria-hidden="true" />}
      <h3>{title}</h3>
      {description && <p>{description}</p>}
      {(actionLabel || secondaryLabel) && (
        <div style={{ display: 'flex', gap: 10, justifyContent: 'center', flexWrap: 'wrap' }}>
          {actionLabel && onAction && (
            <button type="button" className="btn btn-primary" onClick={onAction}>
              {actionLabel}
            </button>
          )}
          {secondaryLabel && onSecondary && (
            <button type="button" className="btn" onClick={onSecondary}>
              {secondaryLabel}
            </button>
          )}
        </div>
      )}
    </div>
  );
}

export function MedicalDisclaimer({ compact = false }) {
  const { meta } = useAuth();
  const [open, setOpen] = useState(false);
  if (!meta?.medical_disclaimer) return null;

  if (compact) {
    return (
      <div style={{ marginTop: 12 }}>
        <button
          type="button"
          className="disclosure-btn"
          onClick={() => setOpen((v) => !v)}
          aria-expanded={open}
        >
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: 8 }}>
            <ShieldCheck size={16} color="#842536" />
            Medical & Privacy Safety Notice
          </span>
          {open ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
        </button>
        {open && (
          <div className="disclosure-panel" style={{ fontSize: '0.84rem', color: 'var(--text)' }}>
            {meta.medical_disclaimer}
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="banner-warning">
      <strong>Medical Safety Notice:</strong> {meta.medical_disclaimer}
    </div>
  );
}

export function DemoNotice({ compact = false }) {
  const { meta } = useAuth();
  if (!meta?.demo_data_notice) return null;
  if (compact) {
    return (
      <div style={{ fontSize: '0.8rem', color: 'var(--muted)', marginBottom: 12 }}>
        {meta.demo_data_notice}
      </div>
    );
  }
  return <div className="banner-info">{meta.demo_data_notice}</div>;
}

export function SimpleBarChart({ title, data, labelKey, valueKey, color = '#842536' }) {
  const maxVal = Math.max(1, ...data.map((d) => Number(d[valueKey] || 0)));
  return (
    <div className="card">
      <h3 style={{ marginTop: 0, marginBottom: 14, fontSize: '1rem' }}>{title}</h3>
      {data.length === 0 ? (
        <div style={{ color: 'var(--muted)', fontSize: '0.9rem' }}>No data available yet.</div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {data.map((item, idx) => {
            const val = Number(item[valueKey] || 0);
            const pct = Math.round((val / maxVal) * 100);
            return (
              <div key={idx}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.85rem', marginBottom: 4 }}>
                  <span style={{ fontWeight: 600 }}>{item[labelKey]}</span>
                  <span style={{ fontWeight: 700 }}>{val}</span>
                </div>
                <div className="progress-track" style={{ height: 9, margin: 0 }}>
                  <div className="progress-fill" style={{ width: `${pct}%`, background: color }} />
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
