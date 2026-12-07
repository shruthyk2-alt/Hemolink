import React, { useEffect, useState } from 'react';
import { Award, ChevronDown, ChevronUp, Download, ExternalLink, Printer } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { HeroBanner, LoadingState, MetricCard } from '../components/CommonUI';

export default function LifePointsPage() {
  const { user, meta } = useAuth();
  const navigate = useNavigate();
  const [community, setCommunity] = useState({ stats: {}, leaderboard: [] });
  const [mine, setMine] = useState(null);
  const [certMeta, setCertMeta] = useState(null);
  const [showLedger, setShowLedger] = useState(false);
  const [showBoard, setShowBoard] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    setLoading(true);
    Promise.all([
      api.getCommunityImpact().then(setCommunity),
      user ? api.getMyHemoPoints().then(setMine) : Promise.resolve(),
      user ? api.getCertificateMeta().then((res) => setCertMeta(res.certificate)) : Promise.resolve(),
    ])
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [user]);

  const handleDownloadCertificate = async () => {
    setError('');
    try {
      const htmlStr = await api.getCertificateHtml();
      const blob = new Blob([htmlStr], { type: 'text/html;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `HEMOLINK_Certificate_${user.full_name.replace(/\s+/g, '_')}.html`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(url), 100);
    } catch (e) {
      setError(e.message);
    }
  };

  const handlePrintPdf = async () => {
    setError('');
    try {
      const htmlStr = await api.getCertificateHtml();
      const win = window.open('', '_blank');
      if (!win) {
        setError('Please allow pop-ups to print or save your certificate as PDF.');
        return;
      }
      win.document.write(htmlStr);
      win.document.close();
      setTimeout(() => win.print(), 300);
    } catch (e) {
      setError(e.message);
    }
  };

  const stats = community.stats || {};
  const policyText = meta?.hemopoints_policy || meta?.lifepoints_policy;

  return (
    <div className="flow-container">
      <HeroBanner
        title="HemoPoints & Appreciation Certificates"
        subtitle="Non-monetary recognition for voluntary blood donors"
      />
      {error && <div className="banner-error">{error}</div>}

      {loading ? (
        <LoadingState label="Loading your HemoPoints & certificates..." />
      ) : (
        <>
          {user && mine && (
            <div className="card card-accent">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 12 }}>
                <div>
                  <div style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--primary)', textTransform: 'uppercase' }}>
                    {mine.tier.badge} {mine.tier.name}
                  </div>
                  <h2 style={{ margin: '4px 0', fontSize: '1.75rem' }}>{mine.total_points} HemoPoints (HP)</h2>
                  <div style={{ fontSize: '0.88rem', color: 'var(--muted)' }}>
                    <strong>{mine.total_donations}</strong> verified donation(s)
                    {mine.tier.next_tier_name && ` • ${mine.tier.points_to_next} HP to ${mine.tier.next_tier_name}`}
                  </div>
                  {certMeta && (
                    <div style={{ fontSize: '0.82rem', color: 'var(--muted)', marginTop: 4 }}>
                      Certificate ID: <code>{certMeta.certificate_ref}</code>
                    </div>
                  )}
                </div>
              </div>

              {mine.badges?.length > 0 && (
                <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 14 }}>
                  {mine.badges.map((b) => (
                    <span key={b.badge_code} className="badge badge-red" title={b.description}>
                      <Award size={13} /> {b.badge_name}
                    </span>
                  ))}
                </div>
              )}

              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 16 }}>
                <button className="btn btn-primary" onClick={handlePrintPdf}>
                  <Printer size={16} /> Print / Save PDF
                </button>
                <button className="btn" onClick={handleDownloadCertificate}>
                  <Download size={16} /> Download Certificate
                </button>
                {certMeta && (
                  <button className="btn" onClick={() => navigate(`/verify/${encodeURIComponent(certMeta.certificate_ref)}`)}>
                    <ExternalLink size={16} /> Verify QR Record
                  </button>
                )}
              </div>

              {mine.ledger?.length > 0 && (
                <div style={{ marginTop: 14 }}>
                  <button
                    type="button"
                    className="disclosure-btn"
                    onClick={() => setShowLedger((v) => !v)}
                    aria-expanded={showLedger}
                  >
                    <span>Activity History ({mine.ledger.length} entries)</span>
                    {showLedger ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                  </button>
                  {showLedger && (
                    <div className="disclosure-panel" style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                      {mine.ledger.map((l) => (
                        <div key={l.id} style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.86rem', borderBottom: '1px solid var(--border)', paddingBottom: 6 }}>
                          <span>{String(l.description || l.activity_type).replace(/\bLP\b/g, 'HP')}</span>
                          <strong>+{l.points} HP</strong>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}

          <div className="grid-2" style={{ marginBottom: 14 }}>
            <MetricCard label="Community Donations" value={stats.total_donations_logged ?? 0} subtext="Verified donations" />
            <MetricCard label="Voluntary Donors" value={stats.total_registered_donors ?? 0} subtext="Active network" />
          </div>

          <div className="card">
            <button
              type="button"
              className="disclosure-btn"
              onClick={() => setShowBoard((v) => !v)}
              aria-expanded={showBoard}
            >
              <span>Community Appreciation Board ({community.leaderboard?.length || 0} donors)</span>
              {showBoard ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
            </button>
            {showBoard && (
              <div style={{ marginTop: 12 }}>
                {community.leaderboard?.length === 0 ? (
                  <p style={{ color: 'var(--muted)' }}>No community entries yet.</p>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                    {community.leaderboard.map((row) => (
                      <div key={row.user_id} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: 10, borderRadius: 10, background: 'var(--bg)' }}>
                        <span>
                          <strong>#{row.rank}</strong> {row.full_name} ({row.blood_group}) • {row.tier_badge} {row.tier_name}
                        </span>
                        <strong>{row.total_points} HP</strong>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          {policyText && <div className="banner-info" style={{ fontSize: '0.83rem' }}>{policyText}</div>}
        </>
      )}
    </div>
  );
}
