'use client'

import { useTranslations } from 'next-intl'
import { useEffect, useRef } from 'react'
import { useQuery } from '@tanstack/react-query'
import { QRCodeSVG } from 'qrcode.react'
import { Download, Share2, Copy } from 'lucide-react'
import { api } from '@/lib/api'
import type { Restaurant } from '@opendine/types'
import { APP_NAME, storefrontUrl } from '@/lib/siteUrl'

export default function TakeawayQRPage() {
  const t = useTranslations('takeaway')
  const svgRef = useRef<SVGSVGElement>(null)

  const { data: restaurants, isLoading } = useQuery<Restaurant[]>({
    queryKey: ['my-restaurants', 'takeaway'],
    // Narrowed to this product. Unfiltered, `[0]` of the result is whichever
    // restaurant sorts first by name across BOTH products, so an owner of a
    // bar and a restaurant saw the wrong one's name, slug and QR link here.
    queryFn: () =>
      api
        .get('/restaurants/me', { params: { restaurant_type: 'takeaway' } })
        .then(r => r.data),
  })
  const restaurant = restaurants?.[0]
  const slug = restaurant?.slug ?? ''
  const publicUrl = storefrontUrl(slug)

  // Mark QR as downloaded in localStorage so onboarding step 2 completes
  useEffect(() => {
    if (slug) localStorage.setItem('qr_visited', 'true')
  }, [slug])

  function downloadQR() {
    const svg = svgRef.current
    if (!svg) return

    const serializer = new XMLSerializer()
    const svgStr = serializer.serializeToString(svg)

    const W = 800
    const H = 1130
    const QR = 460
    const qrX = (W - QR) / 2
    const qrY = 310

    const canvas = document.createElement('canvas')
    canvas.width = W
    canvas.height = H
    const ctx = canvas.getContext('2d')!

    const img = new Image()
    img.onload = () => {
      // ── background ──────────────────────────────────────────────────────────
      ctx.fillStyle = '#ffffff'
      ctx.fillRect(0, 0, W, H)

      // ── orange header ───────────────────────────────────────────────────────
      ctx.fillStyle = '#f97316'
      ctx.fillRect(0, 0, W, 150)

      ctx.fillStyle = '#ffffff'
      ctx.font = 'bold 56px system-ui, sans-serif'
      ctx.textAlign = 'center'
      ctx.fillText(APP_NAME, W / 2, 98)

      // ── restaurant name ─────────────────────────────────────────────────────
      ctx.fillStyle = '#1c1917'
      ctx.font = 'bold 40px system-ui, sans-serif'
      ctx.textAlign = 'center'
      ctx.fillText((restaurant?.name ?? '').toUpperCase(), W / 2, 220)

      ctx.fillStyle = '#78716c'
      ctx.font = '26px system-ui, sans-serif'
      // Pickup only: the diner pays at the bar when collecting, never on the phone.
      ctx.fillText(t('qrPosterTagline'), W / 2, 268)

      // ── QR card ─────────────────────────────────────────────────────────────
      const pad = 24
      ctx.fillStyle = '#fff7ed'
      _roundRect(ctx, qrX - pad, qrY - pad, QR + pad * 2, QR + pad * 2, 28)
      ctx.fill()

      ctx.drawImage(img, qrX, qrY, QR, QR)

      // ── URL ─────────────────────────────────────────────────────────────────
      ctx.fillStyle = '#a8a29e'
      ctx.font = '22px system-ui, sans-serif'
      ctx.textAlign = 'center'
      ctx.fillText(publicUrl, W / 2, qrY + QR + 68)

      // ── orange footer ────────────────────────────────────────────────────────
      ctx.fillStyle = '#f97316'
      ctx.fillRect(0, H - 90, W, 90)

      ctx.fillStyle = '#ffffff'
      ctx.font = '22px system-ui, sans-serif'
      ctx.textAlign = 'center'
      ctx.fillText(publicUrl.replace(/^https?:\/\//, ''), W / 2, H - 32)

      // ── download ─────────────────────────────────────────────────────────────
      const a = document.createElement('a')
      a.download = `qr-orders-${slug}.png`
      a.href = canvas.toDataURL('image/png')
      a.click()
      localStorage.setItem('qr_downloaded', 'true')
    }
    img.src = 'data:image/svg+xml;base64,' + btoa(unescape(encodeURIComponent(svgStr)))
  }

  function _roundRect(
    ctx: CanvasRenderingContext2D,
    x: number, y: number, w: number, h: number, r: number,
  ) {
    ctx.beginPath()
    ctx.moveTo(x + r, y)
    ctx.lineTo(x + w - r, y)
    ctx.quadraticCurveTo(x + w, y, x + w, y + r)
    ctx.lineTo(x + w, y + h - r)
    ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h)
    ctx.lineTo(x + r, y + h)
    ctx.quadraticCurveTo(x, y + h, x, y + h - r)
    ctx.lineTo(x, y + r)
    ctx.quadraticCurveTo(x, y, x + r, y)
    ctx.closePath()
  }

  function copyLink() {
    navigator.clipboard.writeText(publicUrl)
    localStorage.setItem('qr_downloaded', 'true')
  }

  function shareLink() {
    if (navigator.share) {
      navigator.share({ url: publicUrl, title: t('qrShareTitle', { name: restaurant?.name ?? '' }) })
      localStorage.setItem('qr_downloaded', 'true')
    }
  }

  if (isLoading) {
    return (
      <div className="p-4 flex items-center justify-center min-h-[60vh]">
        <div className="w-48 h-48 bg-stone-100 rounded-2xl animate-pulse" />
      </div>
    )
  }

  return (
    <div className="p-4 space-y-6">
      <div className="mt-2">
        <h1 className="text-lg font-bold text-stone-900">{t('qrPageTitle')}</h1>
        <p className="text-xs text-stone-400">{t('qrPrintHint')}</p>
      </div>

      {/* QR card */}
      <div className="bg-white rounded-3xl border border-stone-100 shadow-sm p-6 flex flex-col items-center gap-4">
        <div className="bg-white p-3 rounded-2xl border-2 border-orange-100">
          <QRCodeSVG
            ref={svgRef}
            value={publicUrl}
            size={200}
            fgColor="#1C1917"
            bgColor="#ffffff"
            level="M"
          />
        </div>

        <div className="text-center">
          <p className="font-bold text-stone-900 capitalize">{restaurant?.name}</p>
          <p className="text-xs text-stone-400 mt-0.5 break-all">{publicUrl}</p>
        </div>

        <div className="w-full space-y-2">
          <button
            onClick={downloadQR}
            className="w-full bg-orange-500 hover:bg-orange-600 text-white font-bold rounded-full py-3 text-sm flex items-center justify-center gap-2 transition-colors"
          >
            <Download size={15} /> {t('qrDownloadPng')}
          </button>
          <div className="flex gap-2">
            <button
              onClick={copyLink}
              className="flex-1 border border-stone-200 text-stone-600 rounded-full py-2.5 text-sm font-medium flex items-center justify-center gap-1.5"
            >
              <Copy size={13} /> {t('qrCopyLink')}
            </button>
            {typeof navigator !== 'undefined' && 'share' in navigator && (
              <button
                onClick={shareLink}
                className="flex-1 border border-stone-200 text-stone-600 rounded-full py-2.5 text-sm font-medium flex items-center justify-center gap-1.5"
              >
                <Share2 size={13} /> {t('qrShare')}
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Instructions */}
      <div className="bg-orange-50 rounded-2xl p-4 space-y-2">
        <p className="text-xs font-semibold text-orange-700">{t('qrHowToTitle')}</p>
        <ol className="text-xs text-orange-600 space-y-1 list-decimal list-inside leading-relaxed">
          <li>{t('qrHowTo1')}</li>
          <li>{t('qrHowTo2')}</li>
          <li>{t('qrHowTo3')}</li>
          <li>{t('qrHowTo4')}</li>
        </ol>
      </div>
    </div>
  )
}
