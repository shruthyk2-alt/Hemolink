import React, { useEffect, useState } from 'react';
import { Award, Camera, ChevronDown, ChevronUp, Download, ExternalLink, ImagePlus, Printer, Trash2, X } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { HeroBanner, LoadingState, MetricCard } from '../components/CommonUI';
import { readPhotoAsDataUrl } from '../utils/imageUpload';
import { downloadCertificateFile, openPrintCertificateWindow } from '../utils/certificateActions';

export default function LifePointsPage() {
  const { user, meta } = useAuth();
  const navigate = useNavigate();
  const [community, setCommunity] = useState({ stats: {}, leaderboard: [] });
  const [posts, setPosts] = useState([]);
  const [mine, setMine] = useState(null);
  const [certMeta, setCertMeta] = useState(null);
  const [showLedger, setShowLedger] = useState(false);
  const [showBoard, setShowBoard] = useState(false);
  const [photoData, setPhotoData] = useState('');
  const [caption, setCaption] = useState('');
  const [centreName, setCentreName] = useState('');
  const [posting, setPosting] = useState(false);
  const [postMsg, setPostMsg] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadCommunity = async (silent = false) => {
    if (!silent) setLoading(true);
    try {
      const [commRes, postsRes, myRes, certRes] = await Promise.all([
        api.getCommunityImpact(),
        api.listCommunityPosts(),
        user ? api.getMyHemoPoints() : Promise.resolve(null),
        user ? api.getCertificateMeta() : Promise.resolve(null),
      ]);
      setCommunity(commRes);
      setPosts(postsRes.posts || []);
      if (myRes) setMine(myRes);
      if (certRes) setCertMeta(certRes.certificate);
    } catch (e) {
      setError(e.message);
    } finally {
      if (!silent) setLoading(false);
    }
  };

  useEffect(() => {
    loadCommunity();
  }, [user]);

  const handleDownloadCertificate = async () => {
    setError('');
    try {
      await downloadCertificateFile(user.full_name);
    } catch (e) {
      setError(e.message);
    }
  };

  const handlePrintPdf = async () => {
    setError('');
    try {
      await openPrintCertificateWindow();
    } catch (e) {
      setError(e.message);
    }
  };

  const handlePickPhoto = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setError('');
    setPostMsg('');
    try {
      const dataUrl = await readPhotoAsDataUrl(file);
      setPhotoData(dataUrl);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleCreatePost = async (e) => {
    e.preventDefault();
    if (!photoData) {
      setError('Please choose a photo before sharing.');
      return;
    }
    setError('');
    setPostMsg('');
    setPosting(true);
    try {
      const res = await api.createCommunityPost({
        image_data: photoData,
        caption: caption.trim() || 'Proudly donated blood with HEMOLINK!',
        centre_name: centreName.trim(),
      });
      setPhotoData('');
      setCaption('');
      setCentreName('');
      setPostMsg(res.message || 'Photo shared to HEMOLINK Community!');
      await loadCommunity(true);
    } catch (err) {
      setError(err.message);
    } finally {
      setPosting(false);
    }
  };

  const handleDeletePost = async (postId) => {
    setError('');
    setPostMsg('');
    try {
      await api.deleteCommunityPost(postId);
      setPostMsg('Photo removed from Community.');
      await loadCommunity(true);
    } catch (err) {
      setError(err.message);
    }
  };

  const stats = community.stats || {};
  const policyText = meta?.hemopoints_policy || meta?.lifepoints_policy;

  return (
    <div className="flow-container">
      <HeroBanner
        title="HEMOLINK Community, HemoPoints & Certificates"
        subtitle="Share your blood donation moments, celebrate donors, and access your verifiable QR certificate"
      />
      {postMsg && <div className="banner-success">{postMsg}</div>}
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

          {/* Community Photo Wall Upload & Gallery */}
          <div className="card">
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8, marginBottom: 10 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                <Camera size={21} color="#842536" />
                <div>
                  <h3 style={{ margin: 0 }}>Community Photo Wall</h3>
                  <div style={{ fontSize: '0.84rem', color: 'var(--muted)' }}>
                    Upload a photo after donating blood to inspire other voluntary donors.
                  </div>
                </div>
              </div>
              <span className="badge badge-blue">{posts.length} photo(s)</span>
            </div>

            {user ? (
              <form
                onSubmit={handleCreatePost}
                style={{
                  padding: 14,
                  borderRadius: 12,
                  background: 'var(--bg)',
                  border: '1px solid var(--border)',
                  marginBottom: 16,
                }}
              >
                <div className="form-grid">
                  <div className="field">
                    <label>Choose Photo (PNG, JPG, WEBP, GIF)</label>
                    <input
                      type="file"
                      accept="image/png,image/jpeg,image/webp,image/gif"
                      onChange={handlePickPhoto}
                      className="input"
                      style={{ paddingTop: 9 }}
                    />
                  </div>
                  <div className="field">
                    <label>Donation Centre / Hospital (optional)</label>
                    <input
                      className="input"
                      placeholder="e.g. Ramaiah Memorial Blood Bank"
                      value={centreName}
                      onChange={(e) => setCentreName(e.target.value)}
                      maxLength={120}
                    />
                  </div>
                </div>

                <div className="field">
                  <label>Caption</label>
                  <input
                    className="input"
                    placeholder="Share a short message about your donation..."
                    value={caption}
                    onChange={(e) => setCaption(e.target.value)}
                    maxLength={280}
                  />
                </div>

                {photoData && (
                  <div style={{ marginBottom: 12 }}>
                    <div style={{ position: 'relative', display: 'inline-block' }}>
                      <img
                        src={photoData}
                        alt="Upload preview"
                        style={{ maxHeight: 190, borderRadius: 12, border: '1px solid var(--border)', display: 'block' }}
                      />
                      <button
                        type="button"
                        aria-label="Clear selected photo"
                        onClick={() => setPhotoData('')}
                        style={{
                          position: 'absolute',
                          top: 6,
                          right: 6,
                          width: 26,
                          height: 26,
                          borderRadius: 999,
                          border: 'none',
                          background: 'rgba(37,37,37,0.8)',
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
                  </div>
                )}

                <button className="btn btn-primary" type="submit" disabled={posting || !photoData}>
                  <ImagePlus size={16} />
                  {posting ? 'Uploading Photo...' : 'Upload Photo to Community'}
                </button>
              </form>
            ) : (
              <div className="banner-info" style={{ marginBottom: 14 }}>
                Sign in with your phone number to upload your donation photo to the community wall.
              </div>
            )}

            {posts.length === 0 ? (
              <p style={{ color: 'var(--muted)', marginBottom: 0 }}>
                No community photos yet — be the first to share a photo after donating blood!
              </p>
            ) : (
              <div className="grid-2">
                {posts.map((post) => (
                  <div
                    key={post.id}
                    style={{
                      borderRadius: 14,
                      overflow: 'hidden',
                      border: '1px solid var(--border)',
                      background: 'var(--bg)',
                      display: 'flex',
                      flexDirection: 'column',
                    }}
                  >
                    <img
                      src={post.image_data}
                      alt={post.caption}
                      style={{ width: '100%', height: 210, objectFit: 'cover', display: 'block' }}
                    />
                    <div style={{ padding: 12, flex: 1, display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 6 }}>
                      <div>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                          <strong style={{ fontSize: '0.94rem' }}>{post.full_name}</strong>
                          {post.blood_group && <span className="badge badge-red">{post.blood_group}</span>}
                        </div>
                        <p style={{ margin: '6px 0 4px', fontSize: '0.88rem' }}>{post.caption}</p>
                        {post.centre_name && (
                          <div style={{ fontSize: '0.8rem', color: 'var(--muted)' }}>
                            Centre: {post.centre_name}
                          </div>
                        )}
                      </div>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 4 }}>
                        <span style={{ fontSize: '0.76rem', color: 'var(--muted)' }}>{post.created_at}</span>
                        {user?.id === post.user_id && (
                          <button
                            type="button"
                            className="btn btn-sm"
                            onClick={() => handleDeletePost(post.id)}
                            aria-label="Delete photo"
                          >
                            <Trash2 size={14} /> Remove
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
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
