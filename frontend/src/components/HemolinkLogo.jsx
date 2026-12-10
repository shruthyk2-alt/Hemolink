import React from 'react';

export function HemolinkLogo({ size = 32, showWordmark = true, subtitle = '' }) {
  return (
    <div style={{ display: 'inline-flex', alignItems: 'center', gap: 11 }}>
      <svg
        width={size}
        height={size}
        viewBox="0 0 48 48"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
      >
        <defs>
          <linearGradient id="hemolinkDropGrad" x1="12" y1="6" x2="36" y2="44" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#9A2D41" />
            <stop offset="100%" stopColor="#641B29" />
          </linearGradient>
        </defs>
        <path
          d="M24 3.5C24 3.5 8.5 20.5 8.5 30.8C8.5 39.1 15.44 45.5 24 45.5C32.56 45.5 39.5 39.1 39.5 30.8C39.5 20.5 24 3.5 24 3.5Z"
          fill="url(#hemolinkDropGrad)"
        />
        <path
          d="M24 6C24 6 37 21 37 30.8C37 37.8 31.3 43.4 24 43.8"
          stroke="#C29B59"
          strokeWidth="1"
          strokeOpacity="0.45"
        />
        <line x1="18" y1="32.2" x2="24" y2="22.8" stroke="#FAF8F6" strokeWidth="2.1" strokeLinecap="round" />
        <line x1="30" y1="32.2" x2="24" y2="22.8" stroke="#FAF8F6" strokeWidth="2.1" strokeLinecap="round" />
        <line x1="18" y1="32.2" x2="30" y2="32.2" stroke="#FAF8F6" strokeWidth="2.1" strokeLinecap="round" />
        <circle cx="24" cy="22.8" r="2.9" fill="#FAF8F6" />
        <circle cx="18" cy="32.2" r="2.5" fill="#FAF8F6" />
        <circle cx="30" cy="32.2" r="2.5" fill="#FAF8F6" />
      </svg>
      {showWordmark && (
        <div>
          <div
            style={{
              fontWeight: 700,
              fontSize: size * 0.54,
              letterSpacing: '0.09em',
              color: '#842536',
              lineHeight: 1.05,
            }}
          >
            HEMOLINK
          </div>
          {subtitle && (
            <div style={{ fontSize: '0.73rem', color: '#665F5B', marginTop: 3, letterSpacing: '0.01em' }}>
              {subtitle}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export function HemolinkHeroIllustration() {
  return (
    <svg
      viewBox="0 0 380 250"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      style={{ width: '100%', maxWidth: 356, height: 'auto' }}
      role="img"
      aria-label="HEMOLINK privacy-protected blood donation and care network"
    >
      <defs>
        <linearGradient id="linenCardBg" x1="10" y1="10" x2="370" y2="240" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#F9F4EF" />
          <stop offset="100%" stopColor="#F3E9E2" />
        </linearGradient>
        <linearGradient id="medallionDrop" x1="178" y1="98" x2="202" y2="148" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#9A2D41" />
          <stop offset="100%" stopColor="#641B29" />
        </linearGradient>
      </defs>

      {/* Outer boutique linen frame */}
      <rect x="8" y="8" width="364" height="234" rx="26" fill="url(#linenCardBg)" stroke="#E6DDD4" strokeWidth="1.2" />
      <rect x="16" y="16" width="348" height="218" rx="20" stroke="#C29B59" strokeOpacity="0.28" strokeWidth="1" />

      {/* Concentric proximity radar rings */}
      <circle cx="190" cy="125" r="88" stroke="#842536" strokeOpacity="0.13" strokeWidth="1.2" strokeDasharray="4 6" />
      <circle cx="190" cy="125" r="56" stroke="#C29B59" strokeOpacity="0.34" strokeWidth="1.2" />

      {/* Delicate curved network links */}
      <path d="M190 125 Q138 92 94 74" stroke="#842536" strokeWidth="1.6" strokeOpacity="0.35" strokeLinecap="round" />
      <path d="M190 125 Q242 92 286 74" stroke="#842536" strokeWidth="1.6" strokeOpacity="0.35" strokeLinecap="round" />
      <path d="M190 125 Q138 158 96 176" stroke="#27845B" strokeWidth="1.6" strokeOpacity="0.45" strokeLinecap="round" />
      <path d="M190 125 Q242 158 284 176" stroke="#27845B" strokeWidth="1.6" strokeOpacity="0.45" strokeLinecap="round" />

      {/* Center gold-ringed medallion */}
      <circle cx="190" cy="125" r="36" fill="#FFFFFF" stroke="#C29B59" strokeWidth="1.8" />
      <circle cx="190" cy="125" r="30" fill="#FAF8F6" stroke="#842536" strokeOpacity="0.16" strokeWidth="1" />
      <path
        d="M190 103C190 103 176 118.5 176 127.5C176 135.2 182.27 141.5 190 141.5C197.73 141.5 204 135.2 204 127.5C204 118.5 190 103 190 103Z"
        fill="url(#medallionDrop)"
      />
      <circle cx="190" cy="129" r="3.2" fill="#FAF8F6" />

      {/* Top Left: Hospital / Clinical Desk */}
      <circle cx="94" cy="74" r="21" fill="#FFFFFF" stroke="#E2D6CC" strokeWidth="1.4" />
      <path d="M94 65V83M85 74H103" stroke="#842536" strokeWidth="2.4" strokeLinecap="round" />

      {/* Top Right: Voluntary Donor */}
      <circle cx="286" cy="74" r="21" fill="#FFFFFF" stroke="#E2D6CC" strokeWidth="1.4" />
      <circle cx="286" cy="69" r="4.3" fill="#842536" />
      <path d="M277 82C277 77.5 280.8 75 286 75C291.2 75 295 77.5 295 82" stroke="#842536" strokeWidth="2" strokeLinecap="round" />

      {/* Bottom Left: Verified Consent */}
      <circle cx="96" cy="176" r="21" fill="#FFFFFF" stroke="#CFE3D9" strokeWidth="1.4" />
      <path d="M88.5 176L93.5 181L104 170.5" stroke="#27845B" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />

      {/* Bottom Right: Donor Care & Recovery */}
      <circle cx="284" cy="176" r="21" fill="#FFFFFF" stroke="#CFE3D9" strokeWidth="1.4" />
      <path
        d="M277.5 175.5C277.5 171.8 280.8 169.3 284 172.5C287.2 169.3 290.5 171.8 290.5 175.5C290.5 180 284 184.2 284 184.2C284 184.2 277.5 180 277.5 175.5Z"
        fill="#27845B"
      />
    </svg>
  );
}
