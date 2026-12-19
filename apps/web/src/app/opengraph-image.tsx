import { ImageResponse } from 'next/og'

import { APP_NAME } from '@/lib/siteUrl'

export const alt = APP_NAME
export const size = { width: 1200, height: 630 }
export const contentType = 'image/png'

/** Default share card: the mark and the product name on the page background. */
export default function OpenGraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: '100%',
          height: '100%',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          gap: 40,
          background: '#faf7f2',
        }}
      >
        <svg width="160" height="160" viewBox="0 0 32 32">
          <rect width="32" height="32" rx="8" fill="#d4501a" />
          <circle cx="16" cy="16" r="9" fill="none" stroke="#fff" strokeWidth="2.5" />
          <circle cx="16" cy="16" r="4" fill="#fff" />
        </svg>
        <div style={{ display: 'flex', flexDirection: 'column' }}>
          <div style={{ fontSize: 96, fontWeight: 800, color: '#1a1614', letterSpacing: -2 }}>{APP_NAME}</div>
          <div style={{ fontSize: 36, color: '#4b423c' }}>Reservations, takeaway and staff tools</div>
        </div>
      </div>
    ),
    size,
  )
}
