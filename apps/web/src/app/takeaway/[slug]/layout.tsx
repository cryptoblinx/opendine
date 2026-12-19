import { APP_NAME, PRIVACY_URL, TERMS_URL } from '@/lib/siteUrl'

const linkClass = 'text-[11px] text-stone-400 hover:text-stone-600 underline'

export default function TakeawayLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="min-h-screen bg-gray-50">
      {children}
      <footer className="max-w-lg mx-auto px-4 py-6 border-t border-stone-100 flex flex-wrap gap-x-4 gap-y-1 justify-center">
        {PRIVACY_URL && (
          <a href={PRIVACY_URL} className={linkClass}>
            Privacy
          </a>
        )}
        {TERMS_URL && (
          <a href={TERMS_URL} className={linkClass}>
            Terms
          </a>
        )}
        <span className="text-[11px] text-stone-300">{APP_NAME}</span>
      </footer>
    </div>
  )
}
