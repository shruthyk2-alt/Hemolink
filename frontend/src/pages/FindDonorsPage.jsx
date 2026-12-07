import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { CalendarHeart, ChevronDown, ChevronUp, Expand, List, Map, Phone, PlusCircle, Search } from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import LeafletMap from '../components/LeafletMap';
import { EmptyState, HeroBanner, LoadingState, MedicalDisclaimer, StatusBadge } from '../components/CommonUI';

const RADIUS_STEPS = [1, 3, 5, 10, 15];

export default function FindDonorsPage() {
  const { user, meta } = useAuth();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [activeTab, setActiveTab] = useState(searchParams.get('tab') === 'banks' ? 'banks' : 'donors');
  const [viewMode, setViewMode] = useState('list');
  const [showFilters, setShowFilters] = useState(false);

  const locMap = meta?.bengaluru_locations || {};
  const locKeys = Object.keys(locMap);

  const [selectedLoc, setSelectedLoc] = useState(searchParams.get('loc') || locKeys[0] || 'Ramaiah Memorial Hospital, MSR Nagar, Bengaluru');
  const [customMode, setCustomMode] = useState(Boolean(searchParams.get('lat')));
  const [lat, setLat] = useState(Number(searchParams.get('lat')) || 13.0285);
  const [lon, setLon] = useState(Number(searchParams.get('lon')) || 77.5697);

  const [bloodGroup, setBloodGroup] = useState(searchParams.get('bg') || 'B+');
  const [component, setComponent] = useState(searchParams.get('comp') || 'Whole Blood / RBC');
  const [radiusKm, setRadiusKm] = useState(Number(searchParams.get('r')) || 5);
  const [includeCooling, setIncludeCooling] = useState(false);

  const [results, setResults] = useState({ compatible_groups: [], matches: [], nearby_blood_banks: [] });
  const [loading, setLoading] = useState(true);
  const [expansionMsg, setExpansionMsg] = useState('');
  const [error, setError] = useState('');

  // Blood Centres directory tab
  const [bankQuery, setBankQuery] = useState('');
  const [verifiedOnly, setVerifiedOnly] = useState(false);
  const [bankBg, setBankBg] = useState('All');
  const [banks, setBanks] = useState([]);
  const [loadingBanks, setLoadingBanks] = useState(false);

  useEffect(() => {
    if (!customMode && locMap[selectedLoc]) {
      setLat(locMap[selectedLoc].lat);
      setLon(locMap[selectedLoc].lon);
    }
  }, [selectedLoc, customMode, meta]);

  const runSearch = async (targetRadius = radiusKm) => {
    setLoading(true);
    setError('');
    try {
      const res = await api.searchDonors({
        lat,
        lon,
        blood_group: bloodGroup,
        component,
        radius_km: targetRadius,
        include_cooling: includeCooling,
      });
      setResults(res);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    runSearch(radiusKm);
  }, [lat, lon, bloodGroup, component, radiusKm, includeCooling]);

  const loadBanks = async () => {
    setLoadingBanks(true);
    setError('');
    try {
      const res = await api.getBloodBanks({
        q: bankQuery,
        verified_only: verifiedOnly,
        blood_group: bankBg,
        lat,
        lon,
      });
      setBanks(res.blood_banks || []);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoadingBanks(false);
    }
  };

  useEffect(() => {
    if (activeTab === 'banks') loadBanks();
  }, [activeTab, verifiedOnly, bankBg, lat, lon]);

  const handleExpandRadius = () => {
    const nextR = RADIUS_STEPS.find((r) => r > radiusKm);
    if (!nextR) {
      setExpansionMsg('Already showing the maximum 15 km search radius.');
      return;
    }
    setRadiusKm(nextR);
    setExpansionMsg(`Expanded search to ${nextR} km.`);
  };

  const nextRadius = RADIUS_STEPS.find((r) => r > radiusKm);

  return (
    <div>
      <HeroBanner
        title={activeTab === 'donors' ? 'Find Matching Blood Donors' : 'Blood Donation Centres'}
        subtitle={
          activeTab === 'donors'
            ? 'Select blood group, hospital area, and distance radius'
            : 'Regional centres with hours and verified stock notes when available'
        }
      />

      <div className="tabs">
        <button className={`tab-btn ${activeTab === 'donors' ? 'active' : ''}`} onClick={() => setActiveTab('donors')}>
          Nearby Blood Donors
        </button>
        <button className={`tab-btn ${activeTab === 'banks' ? 'active' : ''}`} onClick={() => setActiveTab('banks')}>
          Blood Centres Directory
        </button>
      </div>

      {error && <div className="banner-error">{error}</div>}

      {activeTab === 'donors' && (
        <>
          {/* Clean Primary Search Card */}
          <div className="card card-accent">
            <div className="form-grid">
              <div className="field">
                <label>Treatment Hospital / Area</label>
                <select
                  className="select"
                  value={customMode ? '__CUSTOM__' : selectedLoc}
                  onChange={(e) => {
                    if (e.target.value === '__CUSTOM__') setCustomMode(true);
                    else {
                      setCustomMode(false);
                      setSelectedLoc(e.target.value);
                    }
                  }}
                >
                  {locKeys.map((k) => (
                    <option key={k} value={k}>{k}</option>
                  ))}
                  <option value="__CUSTOM__">Custom Location</option>
                </select>
              </div>
              <div className="field">
                <label>Blood Group</label>
                <select className="select" value={bloodGroup} onChange={(e) => setBloodGroup(e.target.value)}>
                  {(meta?.blood_groups || ['B+']).map((bg) => (
                    <option key={bg} value={bg}>{bg}</option>
                  ))}
                </select>
              </div>
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
              <div>
                <div style={{ fontSize: '0.83rem', fontWeight: 600, marginBottom: 6 }}>Distance Radius</div>
                <div className="radius-pills">
                  {RADIUS_STEPS.map((r) => (
                    <button
                      type="button"
                      key={r}
                      className={`radius-pill ${radiusKm === r ? 'active' : ''}`}
                      onClick={() => { setRadiusKm(r); setExpansionMsg(''); }}
                    >
                      {r} km
                    </button>
                  ))}
                </div>
              </div>

              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                <button type="button" className={`btn btn-sm ${viewMode === 'list' ? 'btn-primary' : ''}`} onClick={() => setViewMode('list')}>
                  <List size={15} /> List
                </button>
                <button type="button" className={`btn btn-sm ${viewMode === 'map' ? 'btn-primary' : ''}`} onClick={() => setViewMode('map')}>
                  <Map size={15} /> Map
                </button>
                {user?.role !== 'Blood Donor' && (
                  <button type="button" className="btn btn-sm btn-primary" onClick={() => navigate('/create-request')}>
                    <PlusCircle size={15} /> Start Request
                  </button>
                )}
              </div>
            </div>

            {/* Progressive Disclosure for Extra Filters */}
            <div style={{ marginTop: 12 }}>
              <button
                type="button"
                className="disclosure-btn"
                onClick={() => setShowFilters((v) => !v)}
                aria-expanded={showFilters}
              >
                <span>More search filters ({component})</span>
                {showFilters ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
              </button>

              {showFilters && (
                <div className="disclosure-panel">
                  <div className="field">
                    <label>Blood Component</label>
                    <select className="select" value={component} onChange={(e) => setComponent(e.target.value)}>
                      {(meta?.blood_components || ['Whole Blood / RBC']).map((c) => (
                        <option key={c} value={c}>{c}</option>
                      ))}
                    </select>
                  </div>
                  {customMode && (
                    <div className="form-grid">
                      <div className="field">
                        <label>Latitude</label>
                        <input className="input" type="number" step="0.0001" value={lat} onChange={(e) => setLat(Number(e.target.value))} />
                      </div>
                      <div className="field">
                        <label>Longitude</label>
                        <input className="input" type="number" step="0.0001" value={lon} onChange={(e) => setLon(Number(e.target.value))} />
                      </div>
                    </div>
                  )}
                  <label className="checkbox-row" style={{ marginBottom: 0 }}>
                    <input type="checkbox" checked={includeCooling} onChange={(e) => setIncludeCooling(e.target.checked)} />
                    Include donors currently in NBTC post-donation recovery interval
                  </label>
                </div>
              )}
            </div>
          </div>

          {expansionMsg && <div className="banner-info">{expansionMsg}</div>}

          {nextRadius && results.matches.length < 3 && (
            <div className="banner-warning" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
              <span>
                Only <strong>{results.matches.length}</strong> potential donor(s) within {radiusKm} km.
              </span>
              <button type="button" className="btn btn-sm btn-primary" onClick={handleExpandRadius}>
                <Expand size={14} /> Expand to {nextRadius} km
              </button>
            </div>
          )}

          {loading ? (
            <LoadingState label="Searching consenting nearby donors..." />
          ) : viewMode === 'map' ? (
            <div className="card">
              <h3 style={{ marginTop: 0 }}>Approximate Donor Zones ({results.matches.length})</h3>
              <LeafletMap
                centerLat={lat}
                centerLon={lon}
                locationLabel={selectedLoc}
                radiusKm={radiusKm}
                donors={results.matches}
                bloodBanks={results.nearby_blood_banks.slice(0, 6)}
                height={420}
              />
              <div style={{ fontSize: '0.82rem', color: 'var(--muted)', marginTop: 8 }}>
                Donors appear as approximate privacy zones (~280m offset). Exact home addresses are never shown.
              </div>
            </div>
          ) : (
            <div className="card">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8, marginBottom: 10 }}>
                <h3 style={{ margin: 0 }}>Potential Donors ({results.matches.length})</h3>
                <span style={{ fontSize: '0.82rem', color: 'var(--muted)' }}>
                  Compatible: {results.compatible_groups.join(', ')}
                </span>
              </div>

              {results.matches.length === 0 ? (
                <EmptyState
                  icon={Search}
                  title={`No donors found within ${radiusKm} km`}
                  description="Expand your search radius or call one of the blood centres below."
                  actionLabel={nextRadius ? `Expand to ${nextRadius} km` : undefined}
                  onAction={nextRadius ? handleExpandRadius : undefined}
                />
              ) : (
                <div className="grid-2">
                  {results.matches.map((m) => (
                    <div
                      key={m.donor_id}
                      style={{
                        padding: 15,
                        borderRadius: 12,
                        background: 'var(--bg)',
                        border: '1px solid var(--border)',
                        display: 'flex',
                        flexDirection: 'column',
                        gap: 8,
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                        <strong>{m.donor_name}</strong>
                        <span className="badge badge-red">{m.blood_group}</span>
                      </div>
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                        <span className={`badge ${m.compatibility_type === 'Exact' ? 'badge-green' : 'badge-amber'}`}>
                          {m.compatibility_type === 'Exact' ? 'Exact Match' : 'Compatible Match'}
                        </span>
                        <span className="badge badge-blue">~{m.distance_km} km</span>
                      </div>
                      <div style={{ fontSize: '0.85rem', color: 'var(--muted)' }}>Area: {m.area_name}</div>
                      <div style={{ fontSize: '0.86rem' }}>
                        {m.consent_contact_share ? (
                          <a href={`tel:${m.contact_display}`} className="btn btn-sm" style={{ marginTop: 2 }}>
                            <Phone size={14} /> {m.contact_display}
                          </a>
                        ) : (
                          <span style={{ color: 'var(--muted)' }}>Contact: {m.contact_display}</span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {results.nearby_blood_banks.length > 0 && (
            <div className="card">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
                <h3 style={{ margin: 0 }}>Nearby Blood Centres</h3>
                <button className="btn btn-sm" onClick={() => setActiveTab('banks')}>All Centres</button>
              </div>
              <div className="grid-2">
                {results.nearby_blood_banks.slice(0, 4).map((bb) => (
                  <div key={bb.id} style={{ padding: 14, borderRadius: 12, background: 'var(--bg)', border: '1px solid var(--border)' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                      <strong>{bb.name}</strong>
                      <StatusBadge status={bb.is_verified ? 'Verified' : 'Pending Verification'} />
                    </div>
                    <div style={{ fontSize: '0.84rem', color: 'var(--muted)', marginTop: 4 }}>
                      {bb.distance_km} km • {bb.operating_hours}
                    </div>
                    <div style={{ marginTop: 8, display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                      <a href={`tel:${bb.contact_phone}`} className="btn btn-sm">
                        <Phone size={14} /> {bb.contact_phone}
                      </a>
                      {user?.role === 'Blood Donor' && (
                        <button type="button" className="btn btn-sm btn-primary" onClick={() => navigate('/donate-blood')}>
                          <CalendarHeart size={14} /> Book Visit
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}

      {activeTab === 'banks' && (
        <>
          <div className="card">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                loadBanks();
              }}
              className="form-grid"
              style={{ alignItems: 'end' }}
            >
              <div className="field" style={{ marginBottom: 0 }}>
                <label>Search Centre or Area</label>
                <input className="input" value={bankQuery} onChange={(e) => setBankQuery(e.target.value)} placeholder="e.g. Ramaiah, Indiranagar..." />
              </div>
              <div className="field" style={{ marginBottom: 0 }}>
                <label>Stock Filter (reported)</label>
                <select className="select" value={bankBg} onChange={(e) => setBankBg(e.target.value)}>
                  <option value="All">All Centres</option>
                  {(meta?.blood_groups || ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']).map((bg) => (
                    <option key={bg} value={bg}>{bg}</option>
                  ))}
                </select>
              </div>
              <label className="checkbox-row">
                <input type="checkbox" checked={verifiedOnly} onChange={(e) => setVerifiedOnly(e.target.checked)} />
                Verified Only
              </label>
              <button className="btn btn-primary" type="submit">Apply</button>
            </form>
          </div>

          {loadingBanks ? (
            <LoadingState label="Loading blood centres..." />
          ) : (
            <div className="grid-split">
              <div className="card">
                <h3 style={{ marginTop: 0 }}>Centres ({banks.length})</h3>
                <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                  {banks.map((b) => (
                    <div key={b.id} style={{ padding: 14, borderRadius: 12, background: 'var(--bg)', border: '1px solid var(--border)' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
                        <div>
                          <strong>{b.name}</strong>{' '}
                          <StatusBadge status={b.is_verified ? 'Verified' : 'Pending Verification'} />
                        </div>
                        {b.distance_km != null && <span className="badge badge-blue">{b.distance_km} km</span>}
                      </div>
                      <div style={{ fontSize: '0.84rem', color: 'var(--muted)', marginTop: 4 }}>
                        {b.address} • {b.operating_hours}
                      </div>
                      <div style={{ fontSize: '0.82rem', marginTop: 6 }}>
                        <strong>Stock:</strong> {b.inventory_state}
                      </div>
                      <div style={{ marginTop: 8, display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                        <a href={`tel:${b.contact_phone}`} className="btn btn-sm">
                          <Phone size={14} /> {b.contact_phone}
                        </a>
                        {user?.role === 'Blood Donor' && (
                          <button type="button" className="btn btn-sm btn-primary" onClick={() => navigate('/donate-blood')}>
                            <CalendarHeart size={14} /> Request Visit
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="card">
                <h3 style={{ marginTop: 0 }}>Centres Map</h3>
                <LeafletMap bloodBanks={banks} showCenterPin={false} height={380} />
              </div>
            </div>
          )}
        </>
      )}

      <MedicalDisclaimer compact />
    </div>
  );
}
