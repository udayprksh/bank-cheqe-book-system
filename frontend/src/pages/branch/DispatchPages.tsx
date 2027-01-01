/* Layout from the prototype. Dispatch data and receipt actions are connected in Phase 8. */
import { PageHead } from '../../components/PageHead'

function EmptyTable({ headings, text }: { headings: string[]; text: string }) {
  return (
    <div className="table-wrap">
      <table className="data-table">
        <thead>
          <tr>{headings.map((h) => <th key={h}>{h}</th>)}</tr>
        </thead>
        <tbody>
          <tr><td colSpan={headings.length}><div className="empty">{text}</div></td></tr>
        </tbody>
      </table>
    </div>
  )
}

export function DispatchesPage({ title, subtitle }: { title: string; subtitle: string }) {
  return (
    <>
      <PageHead title={title} subtitle={subtitle} />
      <section className="card card-pad">
        <EmptyTable
          headings={['Dispatch No.', 'Date', 'Mode', 'Courier', 'Tracking No.', 'Items', 'Status', 'Action']}
          text="No dispatches yet."
        />
      </section>
    </>
  )
}

export function ReceiptPage({ title, subtitle }: { title: string; subtitle: string }) {
  return (
    <>
      <PageHead title={title} subtitle={subtitle} />
      <section className="card card-pad">
        <div className="notice">
          Before confirming, verify the dispatch slip and physically count the cheque books received.
          Confirmation is recorded with the logged-in branch user and timestamp.
        </div>
        <EmptyTable
          headings={['Dispatch No.', 'Dispatch Date', 'Courier', 'Tracking No.', 'Books', 'Action']}
          text="No dispatches are awaiting receipt confirmation."
        />
        <div style={{ marginTop: 15 }}>
          <h2 className="section-title" style={{ fontSize: 13 }}>Previously Received</h2>
          <div className="small-note" style={{ marginTop: 8 }}>No receipts recorded yet.</div>
        </div>
      </section>
    </>
  )
}
