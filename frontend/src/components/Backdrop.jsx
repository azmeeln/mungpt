/**
 * Fixed atmospheric background shared by every route.
 * Layered so the clinic photograph reads as ambient depth rather than a pasted image:
 * blurred photo → colour wash → page content.
 */
export function Backdrop() {
  return (
    <div className="app-backdrop" aria-hidden="true">
      <div className="app-backdrop__photo" />
      <div className="app-backdrop__wash" />
    </div>
  )
}
