import React, { useEffect, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Droplets,
  HeartHandshake,
  Plus,
  RefreshCw,
  ShieldCheck,
  Smartphone,
} from 'lucide-react';
import { api } from '../api/client';
import { useAuth } from '../context/AuthContext';
import { HemolinkLogo } from '../components/HemolinkLogo';

const COUNTRY_CODES = [
  { code: '+91', label: 'India (+91)' },
  { code: '+1', label: 'US / Canada (+1)' },
  { code: '+44', label: 'UK (+44)' },
  { code: '+65', label: 'Singapore (+65)' },
  { code: '+971', label: 'UAE (+971)' },
];

const DEMO_ACCOUNTS = [
  { label: 'Blood Requester Demo (Ananya)', email: 'requester@lifelink.demo', target: '/dashboard' },
  { label: 'Voluntary Donor Demo (Rohan, B+)', email: 'donor@lifelink.demo', target: '/donor-dashboard' },
];

function formatPhoneDisplay(countryCode, digits) {
  if (countryCode === '+91' && digits.length === 10) {
    return `${countryCode} ${digits.slice(0, 5)} ${digits.slice(5)}`;
  }
  return `${countryCode} ${digits}`;
}

export default function AuthPage() {
  const [searchParams] = useSearchParams();
  const {
    user,
    meta,
    login,
    verifyOtpAndSignIn,
    registerWithPhone,
    recoverAccount,
    switchJourney,
    updatePreferences,
    logout,
  } = useAuth();
  const navigate = useNavigate();

  const activateDonorMode = searchParams.get('mode') === 'activate-donor' && Boolean(user);

  // Stage flow: 'phone' -> 'otp' -> 'role' -> 'profile'
  // Phone authentication ALWAYS occurs before role selection.
  const [stage, setStage] = useState(activateDonorMode ? 'profile' : 'phone');
  const [existingPendingUser, setExistingPendingUser] = useState(null);
  const [isRecovery, setIsRecovery] = useState(false);
  const [showAdvancedSignIn, setShowAdvancedSignIn] = useState(false);
  const [error, setError] = useState('');
  const [infoMsg, setInfoMsg] = useState('');
  const [busy, setBusy] = useState(false);

  // Phone + 6-box OTP state
  const [countryCode, setCountryCode] = useState('+91');
  const [phoneDigits, setPhoneDigits] = useState('');
  const [otpDigits, setOtpDigits] = useState(['', '', '', '', '', '']);
  const otpRefs = useRef([]);
  const [otpMeta, setOtpMeta] = useState(null);
  const [cooldown, setCooldown] = useState(0);
  const [newRecoveryPw, setNewRecoveryPw] = useState('');

  // Post-OTP role selection & profile setup state (ONLY after OTP verification)
  const [role, setRole] = useState(activateDonorMode ? 'Blood Donor' : 'Blood Donor');
  const [profileStep, setProfileStep] = useState(1);
  const [fullName, setFullName] = useState(user?.full_name || '');
  const [email, setEmail] = useState(user?.email && !user.email.endsWith('.local') ? user.email : '');

  // Donor profile fields
  const locMap = meta?.bengaluru_locations || {};
  const locKeys = Object.keys(locMap);
  const [bloodGroup, setBloodGroup] = useState('B+');
  const [donorSex, setDonorSex] = useState('Unspecified');
  const [areaName, setAreaName] = useState('MSR Nagar / Mathikere');
  const [lat, setLat] = useState(13.0285);
  const [lon, setLon] = useState(77.5697);
  const [isAvailable, setIsAvailable] = useState(true);
  const [consentDiscovery, setConsentDiscovery] = useState(true);
  const [consentContactShare, setConsentContactShare] = useState(false);

  // Optional Email/Demo login
  const [loginEmail, setLoginEmail] = useState('');
  const [loginPassword, setLoginPassword] = useState('');

  useEffect(() => {
    if (cooldown <= 0) return;
    const t = setTimeout(() => setCooldown((c) => c - 1), 1000);
    return () => clearTimeout(t);
  }, [cooldown]);

  useEffect(() => {
    if (stage === 'otp') {
      setTimeout(() => otpRefs.current[0]?.focus(), 50);
    }
  }, [stage]);

  useEffect(() => {
    if (activateDonorMode && user) {
      setRole('Blood Donor');
      setStage('profile');
      setFullName(user.full_name || '');
      setProfileStep(1);
    }
  }, [activateDonorMode, user]);

  const cleanDigits = phoneDigits.replace(/\D/g, '');
  const fullPhone = `${countryCode}${cleanDigits}`;
  const otpCode = otpDigits.join('');

  const routeByRole = (u) => {
    if (u.role === 'Blood Donor') navigate('/donor-dashboard');
    else navigate('/dashboard');
  };

  const validateEnteredPhone = () => {
    if (!cleanDigits) {
      return 'Please enter your mobile number.';
    }
    if (countryCode === '+91') {
      if (cleanDigits.length !== 10) {
        return 'Please enter a valid 10-digit Indian mobile number.';
      }
      if (!/^[6-9]\d{9}$/.test(cleanDigits)) {
        return 'Indian mobile numbers should start with 6, 7, 8, or 9.';
      }
    } else if (cleanDigits.length < 7 || cleanDigits.length > 13) {
      return 'Please enter a valid mobile number (7–13 digits after country code).';
    }
    return '';
  };

  const handleSendOtp = async (e) => {
    if (e) e.preventDefault();
    setError('');
    setInfoMsg('');
    const validationErr = validateEnteredPhone();
    if (validationErr) {
      setError(validationErr);
      return;
    }

    setBusy(true);
    try {
      const res = await api.requestOtp(fullPhone, isRecovery ? 'recovery' : 'auth');
      setOtpMeta(res);
      setOtpDigits(['', '', '', '', '', '']);
      setCooldown(res.cooldown_seconds || 30);
      setStage('otp');
      setInfoMsg('');
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleOtpDigitChange = (idx, value) => {
    const digit = value.replace(/\D/g, '').slice(-1);
    const next = [...otpDigits];
    next[idx] = digit;
    setOtpDigits(next);
    setError('');
    if (digit && idx < 5) {
      otpRefs.current[idx + 1]?.focus();
    }
  };

  const handleOtpKeyDown = (idx, e) => {
    if (e.key === 'Backspace') {
      if (otpDigits[idx]) {
        const next = [...otpDigits];
        next[idx] = '';
        setOtpDigits(next);
      } else if (idx > 0) {
        const next = [...otpDigits];
        next[idx - 1] = '';
        setOtpDigits(next);
        otpRefs.current[idx - 1]?.focus();
      }
      e.preventDefault();
    } else if (e.key === 'ArrowLeft' && idx > 0) {
      otpRefs.current[idx - 1]?.focus();
    } else if (e.key === 'ArrowRight' && idx < 5) {
      otpRefs.current[idx + 1]?.focus();
    }
  };

  const handleOtpPaste = (e) => {
    const pasted = (e.clipboardData?.getData('text') || '').replace(/\D/g, '').slice(0, 6);
    if (!pasted) return;
    e.preventDefault();
    const next = ['', '', '', '', '', ''];
    for (let i = 0; i < pasted.length; i += 1) {
      next[i] = pasted[i];
    }
    setOtpDigits(next);
    setError('');
    const focusIdx = Math.min(pasted.length, 5);
    otpRefs.current[focusIdx]?.focus();
  };

  const handleVerifyOtp = async (e) => {
    e.preventDefault();
    setError('');
    if (otpCode.length !== 6) {
      setError('Please enter all 6 digits of the verification code.');
      return;
    }

    setBusy(true);
    try {
      if (isRecovery) {
        const u = await recoverAccount({
          phone: fullPhone,
          otp_code: otpCode,
          new_password: newRecoveryPw || null,
        });
        routeByRole(u);
        return;
      }

      const res = await verifyOtpAndSignIn(fullPhone, otpCode);
      if (!res.needs_registration && res.user) {
        if (res.needs_role_selection || !res.user.role) {
          setExistingPendingUser(res.user);
          setStage('role');
        } else {
          routeByRole(res.user);
        }
      } else {
        setExistingPendingUser(null);
        setStage('role');
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleSelectPostOtpRole = async (selectedRole) => {
    setError('');
    setRole(selectedRole);

    if (existingPendingUser) {
      // Existing verified user without a role yet
      if (selectedRole === 'Blood Requester' || existingPendingUser.has_donor_profile) {
        setBusy(true);
        try {
          const updated = await switchJourney(selectedRole);
          routeByRole(updated);
        } catch (err) {
          setError(err.message);
        } finally {
          setBusy(false);
        }
        return;
      }
    }

    setProfileStep(1);
    setStage('profile');
  };

  const handleCompleteProfile = async (e) => {
    e.preventDefault();
    setError('');
    if (!activateDonorMode && (!fullName.trim() || fullName.trim().length < 2)) {
      setError('Please enter your full name (at least 2 characters).');
      return;
    }

    setBusy(true);
    try {
      const donorData =
        role === 'Blood Donor'
          ? {
              blood_group: bloodGroup,
              donor_sex: donorSex,
              area_name: areaName,
              lat: Number(lat),
              lon: Number(lon),
              is_available: isAvailable,
              consent_discovery: consentDiscovery,
              consent_contact_share: consentContactShare,
              notify_in_app: true,
              notify_sms: true,
            }
          : null;

      if (activateDonorMode || existingPendingUser) {
        if (fullName.trim() && fullName.trim().length >= 2 && user && fullName.trim() !== user.full_name) {
          await updatePreferences({ full_name: fullName.trim() });
        }
        const updated = await switchJourney(role, donorData);
        routeByRole(updated);
        return;
      }

      const payload = {
        full_name: fullName.trim(),
        phone: fullPhone,
        otp_code: otpCode,
        role,
        email: email.trim() || null,
        donor_data: donorData,
      };
      const u = await registerWithPhone(payload);
      routeByRole(u);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleDemoLogin = async (demo) => {
    setError('');
    setBusy(true);
    try {
      await login(demo.email, 'Lifelink@2026');
      navigate(demo.target);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const handleEmailLogin = async (e) => {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      const u = await login(loginEmail, loginPassword);
      routeByRole(u);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  // Signed-in user visiting /auth normally (not mid-role-selection or activating donor)
  if (user && stage === 'phone') {
    return (
      <div className="flow-container">
        <div className="card">
          <HemolinkLogo size={32} />
          <h2 style={{ marginTop: 16, marginBottom: 6 }}>Signed in as {user.full_name}</h2>
          <p style={{ color: 'var(--muted)', marginTop: 0 }}>
            Active view: <strong>{user.role === 'Blood Donor' ? 'Voluntary Donor' : 'Blood Requester'}</strong> ({user.phone})
          </p>
          <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
            <button className="btn btn-primary btn-lg" onClick={() => routeByRole(user)}>
              Open My Dashboard <ArrowRight size={17} />
            </button>
            <button
              className="btn btn-lg"
              onClick={() => {
                logout();
                setStage('phone');
              }}
            >
              Use Another Number
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div style={{ maxWidth: stage === 'role' ? 780 : 560, margin: '10px auto 0' }}>
      <div style={{ marginBottom: 14 }}>
        <HemolinkLogo size={32} subtitle="Connecting lives, one donation at a time." />
      </div>

      {error && <div className="banner-error" role="alert">{error}</div>}
      {infoMsg && <div className="banner-info">{infoMsg}</div>}

      {/* STAGE 1: PHONE NUMBER AUTHENTICATION */}
      {stage === 'phone' && (
        <div className="card" style={{ borderTop: '4px solid var(--primary)' }}>
          <h1 style={{ marginTop: 0, marginBottom: 6, fontSize: '1.45rem' }}>
            {isRecovery ? 'Recover Your Account' : 'Continue with Phone Number'}
          </h1>
          <p style={{ color: 'var(--muted)', fontSize: '0.93rem', marginTop: 0 }}>
            {isRecovery
              ? 'Enter your registered phone number to verify ownership.'
              : 'Enter your mobile number. We will send a 6-digit verification code to confirm it is you.'}
          </p>

          <form onSubmit={handleSendOtp} noValidate>
            <div className="form-grid" style={{ gridTemplateColumns: '160px 1fr' }}>
              <div className="field">
                <label htmlFor="country-code">Country Code</label>
                <select
                  id="country-code"
                  className="select"
                  value={countryCode}
                  onChange={(e) => {
                    setCountryCode(e.target.value);
                    setError('');
                  }}
                >
                  {COUNTRY_CODES.map((c) => (
                    <option key={c.code} value={c.code}>{c.label}</option>
                  ))}
                </select>
              </div>
              <div className="field">
                <label htmlFor="phone-input">
                  Mobile Number {countryCode === '+91' ? '(10 digits)' : ''}
                </label>
                <input
                  id="phone-input"
                  className="input"
                  type="tel"
                  inputMode="numeric"
                  maxLength={countryCode === '+91' ? 10 : 13}
                  value={cleanDigits}
                  onChange={(e) => {
                    setPhoneDigits(e.target.value.replace(/\D/g, ''));
                    setError('');
                  }}
                  placeholder={countryCode === '+91' ? '9876543210' : 'Mobile number'}
                />
              </div>
            </div>

            <button className="btn btn-primary btn-lg btn-block" type="submit" disabled={busy}>
              <Smartphone size={18} /> {busy ? 'Sending 6-Digit OTP...' : 'Continue'}
            </button>
          </form>

          <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 14, flexWrap: 'wrap', gap: 8 }}>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => {
                setIsRecovery(!isRecovery);
                setError('');
              }}
            >
              {isRecovery ? 'Back to Phone Sign-In' : 'Account Recovery'}
            </button>
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => setShowAdvancedSignIn((v) => !v)}
            >
              Demo / Email Sign-In {showAdvancedSignIn ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
            </button>
          </div>

          {showAdvancedSignIn && (
            <div className="disclosure-panel" style={{ marginTop: 14 }}>
              <div style={{ fontSize: '0.84rem', marginBottom: 10 }}>
                <strong>Quick Demo Access:</strong> Pre-seeded demo profiles (Password: <code>Lifelink@2026</code>).
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8, marginBottom: 14 }}>
                {DEMO_ACCOUNTS.map((d) => (
                  <button
                    key={d.email}
                    type="button"
                    className="menu-row"
                    style={{ minHeight: 44, padding: '8px 14px' }}
                    disabled={busy}
                    onClick={() => handleDemoLogin(d)}
                  >
                    <span style={{ fontSize: '0.88rem', fontWeight: 600 }}>{d.label}</span>
                    <span className="badge badge-red">Open Demo</span>
                  </button>
                ))}
              </div>

              <form onSubmit={handleEmailLogin}>
                <div style={{ fontWeight: 600, fontSize: '0.85rem', marginBottom: 8 }}>Email & Password Sign-In</div>
                <div className="form-grid">
                  <input
                    className="input"
                    type="email"
                    required
                    value={loginEmail}
                    onChange={(e) => setLoginEmail(e.target.value)}
                    placeholder="Email"
                  />
                  <input
                    className="input"
                    type="password"
                    required
                    value={loginPassword}
                    onChange={(e) => setLoginPassword(e.target.value)}
                    placeholder="Password"
                  />
                </div>
                <button className="btn btn-sm" type="submit" disabled={busy} style={{ marginTop: 8 }}>
                  Sign In with Email
                </button>
              </form>
            </div>
          )}
        </div>
      )}

      {/* STAGE 2: SEPARATE 6-BOX OTP VERIFICATION SCREEN */}
      {stage === 'otp' && (
        <div className="card" style={{ borderTop: '4px solid var(--primary)' }}>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => {
              setStage('phone');
              setError('');
            }}
            style={{ marginBottom: 14 }}
          >
            <ArrowLeft size={15} /> Change Phone Number
          </button>

          <h1 style={{ marginTop: 0, marginBottom: 6, fontSize: '1.45rem' }}>Verify Your Phone Number</h1>
          <p style={{ color: 'var(--muted)', fontSize: '0.94rem', marginTop: 0 }}>
            Enter the 6-digit verification code sent to{' '}
            <strong style={{ color: 'var(--text)' }}>{formatPhoneDisplay(countryCode, cleanDigits)}</strong>.
          </p>

          {otpMeta?.is_demo_otp ? (
            <div className="banner-warning" style={{ fontSize: '0.85rem' }}>
              <strong>Development / Demo OTP Mode:</strong> No live SMS provider is configured in this environment, so no
              real SMS was sent. Enter test code <strong style={{ fontSize: '1rem' }}>{otpMeta.demo_otp_code}</strong> below.
            </div>
          ) : (
            <div className="banner-info" style={{ fontSize: '0.85rem' }}>
              OTP dispatched via <strong>{otpMeta?.delivery_mode || 'SMS Gateway'}</strong>.
            </div>
          )}

          <form onSubmit={handleVerifyOtp}>
            <label htmlFor="otp-box-0" style={{ display: 'block', fontSize: '0.86rem', fontWeight: 700 }}>
              6-Digit Verification Code
            </label>
            <div className="otp-grid" onPaste={handleOtpPaste}>
              {otpDigits.map((digit, idx) => (
                <input
                  key={idx}
                  id={`otp-box-${idx}`}
                  ref={(el) => {
                    otpRefs.current[idx] = el;
                  }}
                  type="text"
                  inputMode="numeric"
                  maxLength={1}
                  autoComplete={idx === 0 ? 'one-time-code' : 'off'}
                  aria-label={`OTP digit ${idx + 1} of 6`}
                  className={`otp-box ${digit ? 'filled' : ''}`}
                  value={digit}
                  onChange={(e) => handleOtpDigitChange(idx, e.target.value)}
                  onKeyDown={(e) => handleOtpKeyDown(idx, e)}
                />
              ))}
            </div>

            {isRecovery && (
              <div className="field">
                <label htmlFor="recovery-pw">Optional New Backup Password</label>
                <input
                  id="recovery-pw"
                  className="input"
                  type="password"
                  minLength={6}
                  value={newRecoveryPw}
                  onChange={(e) => setNewRecoveryPw(e.target.value)}
                  placeholder="Leave blank to sign in directly"
                />
              </div>
            )}

            <button
              className="btn btn-primary btn-lg btn-block"
              type="submit"
              disabled={busy || otpCode.length < 6}
            >
              {busy ? 'Verifying OTP...' : 'Verify OTP'}
            </button>
          </form>

          <div style={{ marginTop: 14, display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
            <span style={{ fontSize: '0.84rem', color: 'var(--muted)' }}>
              {cooldown > 0 ? `You can request another code in ${cooldown}s` : 'Did not receive the code?'}
            </span>
            <button
              type="button"
              className="btn btn-sm"
              disabled={cooldown > 0 || busy}
              onClick={() => handleSendOtp()}
            >
              <RefreshCw size={14} /> {cooldown > 0 ? `Resend OTP (${cooldown}s)` : 'Resend OTP'}
            </button>
          </div>
        </div>
      )}

      {/* STAGE 3: ROLE SELECTION ONLY AFTER SUCCESSFUL OTP VERIFICATION */}
      {stage === 'role' && (
        <div className="card" style={{ borderTop: '4px solid var(--primary)' }}>
          <div style={{ display: 'inline-flex', alignItems: 'center', gap: 6, color: 'var(--success)', fontWeight: 700, fontSize: '0.86rem', marginBottom: 8 }}>
            <CheckCircle2 size={17} /> Verified {formatPhoneDisplay(countryCode, cleanDigits)}
          </div>
          <h1 style={{ marginTop: 0, marginBottom: 6, fontSize: '1.5rem' }}>
            How would you like to use HEMOLINK today?
          </h1>
          <p style={{ color: 'var(--muted)', fontSize: '0.94rem', marginTop: 0, marginBottom: 20 }}>
            Select one option to continue. Your single verified account lets you switch between either option anytime later.
          </p>

          <div className="role-cards-grid">
            {/* Option 1: I Need Blood */}
            <button
              type="button"
              className="role-option-card requester"
              disabled={busy}
              onClick={() => handleSelectPostOtpRole('Blood Requester')}
            >
              <div>
                <div className="role-icon-badge requester">
                  <Droplets size={26} />
                  <Plus
                    size={13}
                    strokeWidth={3}
                    style={{
                      position: 'absolute',
                      top: 6,
                      right: 6,
                      background: '#842536',
                      color: '#fff',
                      borderRadius: '999px',
                      padding: 1,
                    }}
                  />
                </div>
                <h2 style={{ margin: '14px 0 6px', fontSize: '1.22rem', color: 'var(--text)' }}>I Need Blood</h2>
                <p style={{ margin: 0, fontSize: '0.9rem', color: 'var(--muted)', lineHeight: 1.5 }}>
                  Find nearby voluntary blood donors and get help with an urgent blood requirement.
                </p>
              </div>
              <span className="btn btn-primary btn-block" style={{ pointerEvents: 'none' }}>
                Continue as Requester <ArrowRight size={17} />
              </span>
            </button>

            {/* Option 2: I Want to Donate Blood */}
            <button
              type="button"
              className="role-option-card donor"
              disabled={busy}
              onClick={() => handleSelectPostOtpRole('Blood Donor')}
            >
              <div>
                <div className="role-icon-badge donor">
                  <HeartHandshake size={26} />
                </div>
                <h2 style={{ margin: '14px 0 6px', fontSize: '1.22rem', color: 'var(--text)' }}>I Want to Donate Blood</h2>
                <p style={{ margin: 0, fontSize: '0.9rem', color: 'var(--muted)', lineHeight: 1.5 }}>
                  Register as a voluntary donor, respond to requests and help save lives.
                </p>
              </div>
              <span className="btn btn-success btn-block" style={{ pointerEvents: 'none' }}>
                Continue as Donor <ArrowRight size={17} />
              </span>
            </button>
          </div>
        </div>
      )}

      {/* STAGE 4: GUIDED PROFILE COMPLETION AFTER ROLE SELECTION */}
      {stage === 'profile' && (
        <div className="card" style={{ borderTop: '4px solid var(--primary)' }}>
          <div className="wizard-steps">
            <div className="wizard-step-bar done" />
            {role === 'Blood Donor' && (
              <div className={`wizard-step-bar ${profileStep >= 2 ? 'done' : ''}`} />
            )}
          </div>

          <h2 style={{ marginTop: 0, marginBottom: 4 }}>
            {role === 'Blood Requester' && 'Complete Your Requester Profile'}
            {role === 'Blood Donor' &&
              (profileStep === 1
                ? activateDonorMode
                  ? 'Step 1 of 2: Activate Donor Profile'
                  : 'Step 1 of 2: Your Donor Details'
                : 'Step 2 of 2: Area & Consent')}
          </h2>
          <p style={{ color: 'var(--muted)', fontSize: '0.9rem', marginTop: 0 }}>
            {activateDonorMode
              ? 'Add your donor details on your existing phone account — no duplicate account needed.'
              : 'Just the essential details to personalize your dashboard.'}
          </p>

          <form onSubmit={handleCompleteProfile}>
            {(role === 'Blood Requester' || profileStep === 1) && !activateDonorMode && (
              <>
                <div className="field">
                  <label>Your Full Name</label>
                  <input
                    className="input"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="e.g. Priya Nair"
                  />
                </div>
                <div className="field">
                  <label>Email Address (optional)</label>
                  <input
                    className="input"
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="name@example.com"
                  />
                </div>
              </>
            )}

            {role === 'Blood Donor' && profileStep === 1 && (
              <>
                <div className="field">
                  <label>Tap Your Blood Group (self-reported until centre check)</label>
                  <div className="tile-grid-4">
                    {(meta?.blood_groups || ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']).map((bg) => (
                      <button
                        type="button"
                        key={bg}
                        className={`choice-card ${bloodGroup === bg ? 'selected' : ''}`}
                        style={{ textAlign: 'center', fontWeight: 800, fontSize: '1.05rem', padding: '12px 6px' }}
                        onClick={() => setBloodGroup(bg)}
                      >
                        {bg}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="field">
                  <label>NBTC Recovery Interval Option (optional)</label>
                  <select className="select" value={donorSex} onChange={(e) => setDonorSex(e.target.value)}>
                    <option value="Unspecified">Prefer not to say (conservative 120-day reminder)</option>
                    <option value="Male">Male (90-day NBTC whole blood interval)</option>
                    <option value="Female">Female (120-day NBTC whole blood interval)</option>
                  </select>
                </div>
              </>
            )}

            {role === 'Blood Donor' && profileStep === 2 && (
              <>
                <div className="field">
                  <label>Select Neighbourhood</label>
                  <select
                    className="select"
                    defaultValue=""
                    onChange={(e) => {
                      const info = locMap[e.target.value];
                      if (info) {
                        setAreaName(info.area);
                        setLat(info.lat);
                        setLon(info.lon);
                      }
                    }}
                  >
                    <option value="">-- Choose Bengaluru Area --</option>
                    {locKeys.map((k) => (
                      <option key={k} value={k}>{k}</option>
                    ))}
                  </select>
                </div>
                <div className="field">
                  <label>General Locality Name (exact address stays private)</label>
                  <input className="input" required value={areaName} onChange={(e) => setAreaName(e.target.value)} />
                </div>
                <label className="checkbox-row">
                  <input type="checkbox" checked={isAvailable} onChange={(e) => setIsAvailable(e.target.checked)} />
                  Currently available for donation requests
                </label>
                <label className="checkbox-row">
                  <input type="checkbox" checked={consentDiscovery} onChange={(e) => setConsentDiscovery(e.target.checked)} />
                  Allow approximate zone (~300m privacy offset) in donor discovery
                </label>
                <label className="checkbox-row">
                  <input type="checkbox" checked={consentContactShare} onChange={(e) => setConsentContactShare(e.target.checked)} />
                  Share my phone number only when I accept a request
                </label>
              </>
            )}

            <div className="wizard-actions">
              <button
                type="button"
                className="btn btn-lg"
                onClick={() => {
                  if (profileStep > 1) setProfileStep(profileStep - 1);
                  else if (activateDonorMode) navigate('/more');
                  else setStage('role');
                }}
              >
                <ArrowLeft size={16} /> Back
              </button>

              {role === 'Blood Donor' && profileStep === 1 ? (
                <button
                  type="button"
                  className="btn btn-primary btn-lg"
                  style={{ flex: 1 }}
                  onClick={() => {
                    if (!activateDonorMode && (!fullName.trim() || fullName.trim().length < 2)) {
                      setError('Please enter your full name.');
                      return;
                    }
                    setError('');
                    setProfileStep(2);
                  }}
                >
                  Continue <ArrowRight size={16} />
                </button>
              ) : (
                <button className="btn btn-primary btn-lg" type="submit" disabled={busy} style={{ flex: 1 }}>
                  <ShieldCheck size={17} /> {busy ? 'Saving Account...' : 'Finish & Open Dashboard'}
                </button>
              )}
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
