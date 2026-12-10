import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { I18nProvider } from './context/I18nContext';
import Layout from './components/Layout';
import { LoadingState } from './components/CommonUI';
import LandingPage from './pages/LandingPage';
import AuthPage from './pages/AuthPage';
import UserDashboardPage from './pages/UserDashboardPage';
import DonorDashboardPage from './pages/DonorDashboardPage';
import DonorProfilePage from './pages/DonorProfilePage';
import ProfilePage from './pages/ProfilePage';
import FindDonorsPage from './pages/FindDonorsPage';
import DonateBloodPage from './pages/DonateBloodPage';
import MyDonationsPage from './pages/MyDonationsPage';
import AftercarePage from './pages/AftercarePage';
import CreateRequestPage from './pages/CreateRequestPage';
import RequestTrackingPage from './pages/RequestTrackingPage';
import NearbyRequestsPage from './pages/NearbyRequestsPage';
import NotificationsPage from './pages/NotificationsPage';
import LifePointsPage from './pages/LifePointsPage';
import CertificateVerifyPage from './pages/CertificateVerifyPage';
import MorePage from './pages/MorePage';

function AppRoutes() {
  const { loading } = useAuth();

  if (loading) {
    return (
      <Layout>
        <LoadingState label="Starting HEMOLINK..." />
      </Layout>
    );
  }

  return (
    <Layout>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/auth" element={<AuthPage />} />
        <Route path="/dashboard" element={<UserDashboardPage />} />
        <Route path="/donor-dashboard" element={<DonorDashboardPage />} />
        <Route path="/discover" element={<FindDonorsPage />} />
        <Route path="/find-donors" element={<FindDonorsPage />} />
        <Route path="/donate-blood" element={<DonateBloodPage />} />
        <Route path="/my-donations" element={<MyDonationsPage />} />
        <Route path="/aftercare" element={<AftercarePage />} />
        <Route path="/create-request" element={<CreateRequestPage />} />
        <Route path="/requests" element={<RequestTrackingPage />} />
        <Route path="/nearby-requests" element={<NearbyRequestsPage />} />
        <Route path="/notifications" element={<NotificationsPage />} />
        <Route path="/community" element={<LifePointsPage />} />
        <Route path="/lifepoints" element={<LifePointsPage />} />
        <Route path="/verify" element={<CertificateVerifyPage />} />
        <Route path="/verify/:certRef" element={<CertificateVerifyPage />} />
        <Route path="/profile" element={<ProfilePage />} />
        <Route path="/donor-profile" element={<DonorProfilePage />} />
        <Route path="/more" element={<MorePage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Layout>
  );
}

class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, message: '' };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, message: error?.message || 'Unexpected rendering error.' };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flow-container" style={{ paddingTop: 28 }}>
          <div className="card">
            <h2 style={{ marginTop: 0 }}>HEMOLINK encountered an issue</h2>
            <p style={{ color: 'var(--muted)' }}>{this.state.message}</p>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => {
                this.setState({ hasError: false, message: '' });
                window.location.href = '/';
              }}
            >
              Reload Opening Page
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

export default function App() {
  return (
    <I18nProvider>
      <BrowserRouter>
        <AuthProvider>
          <ErrorBoundary>
            <AppRoutes />
          </ErrorBoundary>
        </AuthProvider>
      </BrowserRouter>
    </I18nProvider>
  );
}
