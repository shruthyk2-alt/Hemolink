import React from 'react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import AftercareSection from '../components/AftercareSection';

export default function AftercarePage() {
  const { user } = useAuth();
  const navigate = useNavigate();

  if (!user || user.role !== 'Blood Donor') {
    return (
      <div className="card">
        <h2 style={{ marginTop: 0 }}>HEMOLINK AFTERCARE</h2>
        <p style={{ color: 'var(--muted)' }}>
          Post-donation aftercare checklists, recovery reminders, and symptom support are available for signed-in Voluntary Blood Donors.
        </p>
        <button className="btn btn-primary" onClick={() => navigate('/auth')}>Sign In</button>
      </div>
    );
  }

  return <AftercareSection />;
}
