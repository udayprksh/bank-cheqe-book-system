import { PageHead } from '../../components/PageHead'

const LIST = { lineHeight: 2, color: '#425b78', fontSize: 12 }

export function HelpPage({ title, subtitle }: { title: string; subtitle: string }) {
  return (
    <>
      <PageHead title={title} subtitle={subtitle} />
      <div className="grid-2">
        <section className="card card-pad">
          <h2 className="section-title">Branch User Workflow</h2>
          <ol style={LIST}>
            <li>Verify the account and eligibility in CBS, then submit a new cheque book request.</li>
            <li>Track the request from Request History.</li>
            <li>If Head Office returns it, correct and resubmit it.</li>
            <li>Wait for Head Office to review, print and verify.</li>
            <li>View dispatch details when cheque books are sent.</li>
            <li>Confirm physical receipt at the branch, or report a discrepancy.</li>
          </ol>
        </section>
        <section className="card card-pad">
          <h2 className="section-title">Head Office Workflow</h2>
          <ol style={LIST}>
            <li>Review submitted requests and approve, return or reject them.</li>
            <li>The first print assigns serial numbers and reserves them for the request.</li>
            <li>If the printer fails, print again with the same numbers.</li>
            <li>Check the printed cheque books, then pass them. This locks the numbers.</li>
            <li>Cancel a print with wrong details. Its numbers are blocked and a new request is needed.</li>
            <li>Dispatch verified books and record the handover.</li>
          </ol>
        </section>
      </div>
    </>
  )
}
