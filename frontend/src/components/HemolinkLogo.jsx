import React from 'react';

export function HemolinkLogo({ size = 32, showWordmark = true, subtitle = '' }) {
  return (
    <div style={{ display: 'inline-flex', alignItems: 'center', gap: 10 }}>
      <svg
        width={size}
        height={size}
        viewBox="0 0 48 48"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
      >
        <path
          d="M24 4C24 4 9 20.5 9 30.5C9 38.5081 15.7157 45 24 45C32.2843 45 39 38.5081 39 30.5C39 20.5 24 4 24 4Z"
          fill="#842536"
        />
        <path
          d="M24 4C24 4 39 20.5 39 30.5C39 38.5081 32.2843 45 24 45V4Z"
          fill="#641B29"
          opacity="0.35"
        />
        <line x1="18" y1="32" x2="24" y2="23" stroke="#FAF8F6" strokeWidth="2.2" strokeLinecap="round" />
        <line x1="30" y1="32" x2="24" y2="23" stroke="#FAF8F6" strokeWidth="2.2" strokeLinecap="round" />
        <line x1="18" y1="32" x2="30" y2="32" stroke="#FAF8F6" strokeWidth="2.2" strokeLinecap="round" />
        <circle cx="24" cy="23" r="3" fill="#FAF8F6" />
        <circle cx="18" cy="32" r="2.6" fill="#FAF8F6" />
        <circle cx="30" cy="32" r="2.6" fill="#FAF8F6" />
      </svg>
      {showWordmark && (
        <div>
          <div style={{ fontWeight: 800, fontSize: size * 0.58, letterSpacing: '0.04em', color: '#842536', lineHeight: 1.1 }}>
            HEMOLINK
          </div>
          {subtitle && (
            <div style={{ fontSize: '0.74rem', color: '#777777', marginTop: 2 }}>{subtitle}</div>
          )}
        </div>
      )}
    </div>
  );
}

export function HemolinkHeroIllustration() {
  return (
    <svg
      viewBox="0 0 360 220"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      style={{ width: '100%', maxWidth: 340, height: 'auto' }}
      role="img"
      aria-label="Hyperlocal blood donor and hospital connection network"
    >
      <rect x="12" y="16" width="336" height="188" rx="24" fill="#F7E9EC" />
      <circle cx="180" cy="110" r="76" stroke="#842536" strokeOpacity="0.16" strokeWidth="2" strokeDasharray="5 5" />
      <circle cx="180" cy="110" r="46" stroke="#842536" strokeOpacity="0.28" strokeWidth="2" />

      <line x1="180" y1="110" x2="88" y2="66" stroke="#842536" strokeWidth="2" strokeOpacity="0.45" />
      <line x1="180" y1="110" x2="274" y2="66" stroke="#842536" strokeWidth="2" strokeOpacity="0.45" />
      <line x1="180" y1="110" x2="94" y2="158" stroke="#27845B" strokeWidth="2" strokeOpacity="0.55" />
      <line x1="180" y1="110" x2="268" y2="156" stroke="#27845B" strokeWidth="2" strokeOpacity="0.55" />

      {/* Center Drop */}
      <circle cx="180" cy="110" r="30" fill="#FFFFFF" stroke="#842536" strokeWidth="2.5" />
      <path
        d="M180 90C180 90 168 103.5 168 112C168 118.627 173.373 124 180 124C186.627 124 192 118.627 192 112C192 103.5 180 90 180 90Z"
        fill="#842536"
      />
      <circle cx="180" cy="113" r="3" fill="#FFFFFF" />

      {/* Connected Community & Hospital Nodes */}
      <circle cx="88" cy="66" r="18" fill="#FFFFFF" stroke="#842536" strokeWidth="2" />
      <path d="M88 58V74M80 66H96" stroke="#842536" strokeWidth="2.5" strokeLinecap="round" />

      <circle cx="274" cy="66" r="18" fill="#FFFFFF" stroke="#842536" strokeWidth="2" />
      <circle cx="274" cy="62" r="4" fill="#842536" />
      <path d="M266 74C266 70 269.5 68 274 68C278.5 68 282 70 282 74" stroke="#842536" strokeWidth="2" strokeLinecap="round" />

      <circle cx="94" cy="158" r="18" fill="#FFFFFF" stroke="#27845B" strokeWidth="2" />
      <path d="M87 158L92 163L102 153" stroke="#27845B" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />

      <circle cx="268" cy="156" r="18" fill="#FFFFFF" stroke="#27845B" strokeWidth="2" />
      <path d="M262 156C262 152.5 265 150 268 153C271 150 274 152.5 274 156C274 160 268 164 268 164C268 164 262 160 262 156Z" fill="#27845B" />
    </svg>
  );
}
