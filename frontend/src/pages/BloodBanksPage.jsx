import React, { useEffect, useState } from 'react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import LeafletMap from '../components/LeafletMap';
import { HeroBanner, StatusBadge } from '../components/CommonUI';

export default function BloodBanksPage() {
  const { user, meta } = useAuth();
  const [query, setQuery] = useState('');
  const [verifiedOnly, setVerifiedOnly] = useState(false);
  const [bloodGroup, setBloodGroup] = useState('All');
  const [banks, setBanks] = useState([]);
  const [error, setError] = useState('');
  const [msg, setMsg] = useState('');

  // Institutional portal editor state
  const hosp = user?.hospital_profile;
  const [bankName, setBankName] = useState('');
  const [address, setAddress] = useState('');
  const [phone, setPhone] = useState('');
  const [hours, setHours] = useState('24x7 Emergency Blood Bank');
  const [invJson, setInvJson] = useState({ 'A+': 4, 'A-': 1, 'B+': 6, 'B-': 1, 'AB+': 2, 'AB-': 0, 'O+': 8, 'O-': 2 });

  const loadBanks = async () => {
    setError('');
    try {
      const res = await api.getBloodBanks({ q: query, verified_only: verifiedOnly, blood_group: bloodGroup });
      setBanks(res.blood_banks || []);
    } catch (e) {
      setError(e.message);
    }
  };

  useEffect(() => {
    loadBanks();
  }, [verifiedOnly, bloodGroup]);

  useEffect(() => {
    if (hosp) {
      setBankName(hosp.institution_name || '');
      setAddress(hosp.address || '');
      setPhone(user?.phone || '');
    }
  }, [hosp, user]);

  const handleSearch = (e) => {
    e.preventDefault();
    loadBanks();
  };

  const handleUpdateBank = async (e) => {
    e.preventDefault();
    setMsg('');
    setError('');
    try {
      await api.updateMyBloodBank({
        name: bankName,
        address,
        contact_phone: phone,
        operating_hours: hours,
        inventory: hosp?.is_verified ? invJson : null,
      });
      setMsg('Blood bank directory & stock updated.');
      loadBanks();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div>
      <HeroBanner
        title="Blood Bank Directory"
        subtitle="Verified institutions, distance sorting, and fresh blood stock transparency"
      />
      {msg && <div className="banner-success">{msg}</div>}
      {error && <div className="banner-error">{error}</div>}

      <div className="card">
        <form onSubmit={handleSearch} className="form-grid" style={{ alignItems: 'end' }}>
          <div className="field" style={{ marginBottom: 0 }}>
            <label>Search Name / Area</label>
            <input className="input" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="e.g. Ramaiah, Indiranagar..." />
          </div>
          <div className="field" style={{ marginBottom: 0 }}>
            <label>Filter Available Blood Group</label>
            <select className="select" value={bloodGroup} onChange={(e) => setBloodGroup(e.target.value)}>
              <option value="All">All Blood Groups</option>
              {(meta?.blood_groups || ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']).map((bg) => (
                <option key={bg} value={bg}>{bg}</option>
              ))}
            </select>
          </div>
          <label className="checkbox-row">
            <input type="checkbox" checked={verifiedOnly} onChange={(e) => setVerifiedOnly(e.target.checked)} />
            Verified Institutions Only
          </label>
          <button className="btn btn-primary" type="submit">Search Directory</button>
        </form>
      </div>

      <div className="grid-split">
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Registered Blood Banks ({banks.length})</h3>
          {banks.length === 0 ? (
            <p style={{ color: 'var(--muted)' }}>No blood banks matched your filters.</p>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              {banks.map((b) => (
                <div key={b.id} className="card" style={{ marginBottom: 0, background: '#fafafa' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 8 }}>
                    <div>
                      <strong>{b.name}</strong>{' '}
                      <StatusBadge status={b.is_verified ? 'Verified' : 'Pending Verification'} />
                    </div>
                    {b.distance_km !== null && b.distance_km !== undefined && (
                      <span className="badge badge-blue">{b.distance_km} km away</span>
                    )}
                  </div>
                  <div style={{ fontSize: '0.85rem', color: 'var(--muted)', marginTop: 4 }}>
                    {b.address} • Phone: <code>{b.contact_phone}</code> • {b.operating_hours}
                  </div>
                  <div style={{ fontSize: '0.82rem', marginTop: 6 }}>
                    <strong>Stock Status:</strong> {b.inventory_state}
                  </div>
                  {b.inventory && (
                    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginTop: 6 }}>
                      {Object.entries(b.inventory).map(([bg, cnt]) => (
                        <span key={bg} className={`badge ${cnt > 0 ? 'badge-green' : 'badge-gray'}`}>
                          {bg}: {cnt}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        <div>
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Blood Bank Locations Map</h3>
            <LeafletMap bloodBanks={banks} showCenterPin={false} height={360} />
          </div>

          {user?.role === 'Hospital / Blood Bank' && (
            <div className="card">
              <h3 style={{ marginTop: 0 }}>Manage Your Blood Bank Listing</h3>
              <form onSubmit={handleUpdateBank}>
                <div className="field">
                  <label>Blood Bank Name</label>
                  <input className="input" required value={bankName} onChange={(e) => setBankName(e.target.value)} />
                </div>
                <div className="field">
                  <label>Address</label>
                  <input className="input" required value={address} onChange={(e) => setAddress(e.target.value)} />
                </div>
                <div className="form-grid">
                  <div className="field">
                    <label>Contact Phone</label>
                    <input className="input" required value={phone} onChange={(e) => setPhone(e.target.value)} />
                  </div>
                  <div className="field">
                    <label>Operating Hours</label>
                    <input className="input" required value={hours} onChange={(e) => setHours(e.target.value)} />
                  </div>
                </div>
                {hosp?.is_verified && (
                  <>
                    <div style={{ fontSize: '0.83rem', fontWeight: 600, margin: '8px 0 4px' }}>Publish Verified Stock (Units)</div>
                    <div className="grid-4" style={{ gridTemplateColumns: 'repeat(4, 1fr)', gap: 8 }}>
                      {Object.keys(invJson).map((bg) => (
                        <div key={bg} className="field" style={{ marginBottom: 4 }}>
                          <label>{bg}</label>
                          <input
                            className="input"
                            type="number"
                            min={0}
                            value={invJson[bg]}
                            onChange={(e) => setInvJson({ ...invJson, [bg]: Number(e.target.value) })}
                          />
                        </div>
                      ))}
                    </div>
                  </>
                )}
                <button className="btn btn-primary btn-block" type="submit" style={{ marginTop: 8 }}>
                  Update Blood Bank Info
                </button>
              </form>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
