import type { Screen } from '../app/navigation'
import { PageHead } from '../components/PageHead'

export function PlaceholderPage({ screen }: { screen: Screen }) {
  return (
    <>
      <PageHead title={screen.title} subtitle={screen.subtitle} />
      <section className="card">
        <div className="empty">This screen is built in Phase {screen.phase}.</div>
      </section>
    </>
  )
}
