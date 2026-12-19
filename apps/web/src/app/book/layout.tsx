// Minimal wrapper for the public booking widget.
// /book/* is already outside the (dashboard) route group so no sidebar appears.
// This layout just scopes the public booking chrome without duplicating <html>/<body>.
export default function BookLayout({ children }: { children: React.ReactNode }) {
  return <>{children}</>
}
