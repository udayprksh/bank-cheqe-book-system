import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'

import { PageHead } from '../../components/PageHead'
import { StatusBadge } from '../../components/StatusBadge'
import { fetchPrintQueue } from '../../services/printApi'

const HEADINGS = ['Request No.', 'Branch', 'Type', 'Sequence', 'Next Serial', 'Books × Leaves', 'Sheets', 'Action']

export function PrintQueuePage({ title, subtitle }: { title: string; subtitle: string }) {
  const { data, error } = useQuery({ queryKey: ['admin', 'print-queue'], queryFn: fetchPrintQueue })

  return (
    <>
      <PageHead title={title} subtitle={subtitle} />
      {error && <div className="notice warn" role="alert">{error.message}</div>}
      <div className="notice">
        Serials are assigned only when Print Once is confirmed. Opening or previewing a request allocates nothing.
      </div>
      <section className="card card-pad">
        <h2 className="section-title">Print-Ready Requests</h2>
        <div className="section-desc">{data?.length ?? '–'} request(s) approved and waiting, oldest first</div>
        {data && (
          <div className="table-wrap" style={{ marginTop: 12 }}>
            <table className="data-table">
              <thead>
                <tr>{HEADINGS.map((heading) => <th key={heading}>{heading}</th>)}</tr>
              </thead>
              <tbody>
                {data.map((item) => (
                  <tr key={item.id}>
                    <td><b>{item.request_no}</b></td>
                    <td>{item.branch_code}</td>
                    <td>{item.account_type}</td>
                    <td>
                      {item.sequence_group} {!item.sequence_active && <StatusBadge status="PAUSED" />}
                    </td>
                    <td>{item.next_serial}</td>
                    <td>{item.book_count} × {item.leaves_per_book}</td>
                    <td>{item.sheet_count}</td>
                    <td>
                      <Link className="btn btn-secondary btn-small" to={`/admin/print-queue/${item.id}`}>
                        View Details
                      </Link>
                    </td>
                  </tr>
                ))}
                {data.length === 0 && (
                  <tr>
                    <td colSpan={HEADINGS.length}>
                      <div className="empty">No approved requests are waiting to be printed.</div>
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </>
  )
}
