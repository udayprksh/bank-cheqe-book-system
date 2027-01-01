import { useQuery } from '@tanstack/react-query'
import { useState } from 'react'
import { Link } from 'react-router'

import { formatDateTime } from '../../components/format'
import { CheckIcon, PrintIcon, ViewIcon } from '../../components/ActionIcons'
import { Modal } from '../../components/Modal'
import { PageHead } from '../../components/PageHead'
import { OutputSheets, usePrintRelease } from '../../components/PrintOutputPanel'
import { StatusBadge } from '../../components/StatusBadge'
import { VerificationForm } from '../../components/VerificationForm'
import { fetchPrintJobs, type PrintJob } from '../../services/printApi'

const serials = (job: PrintJob) =>
  `${job.sequence_group} ${job.books[0].serial_start}–${job.books[job.books.length - 1].serial_end}`
const printable = (job: PrintJob) => job.status === 'PRINT_ATTEMPT_CONSUMED' && !job.outcome
// A job recorded as printed before reprinting existed can still be passed or cancelled.
const verifiable = (job: PrintJob) =>
  (printable(job) && job.print_count > 0) || job.status === 'PRINTED_PENDING_VERIFICATION'

const HEADINGS = ['Print Job', 'Request No.', 'Branch', 'Serials', 'Authorized', 'Status', 'Action']

export function VerificationPage({ title, subtitle }: { title: string; subtitle: string }) {
  const { data, error } = useQuery({ queryKey: ['admin', 'print-jobs'], queryFn: fetchPrintJobs })
  const [printing, setPrinting] = useState<PrintJob | null>(null)
  const [verifying, setVerifying] = useState<number | null>(null)
  const release = usePrintRelease()
  // Read from the list, so the popup sees the current version of the job.
  const checked = data?.find((job) => job.request_id === verifying)

  return (
    <>
      <PageHead title={title} subtitle={subtitle} />
      {error && <div className="notice warn" role="alert">{error.message}</div>}
      <section className="card card-pad">
        <h2 className="section-title">Print Jobs</h2>
        <div className="section-desc">Every request that has serials assigned for printing, newest first</div>
        {data && (
          <div className="table-wrap" style={{ marginTop: 12 }}>
            <table className="data-table">
              <thead>
                <tr>{HEADINGS.map((heading) => <th key={heading}>{heading}</th>)}</tr>
              </thead>
              <tbody>
                {data.map((job) => (
                  <tr key={job.job_number}>
                    <td><b>{job.job_number}</b></td>
                    <td>{job.request_no}</td>
                    <td>{job.branch_code}</td>
                    <td>{serials(job)}</td>
                    <td>{formatDateTime(job.authorized_at)}</td>
                    <td><StatusBadge status={job.status} /></td>
                    <td>
                      <div className="inline-actions" style={{ flexWrap: 'nowrap' }}>
                        {printable(job) && (
                          <button type="button" className="btn btn-secondary btn-small" title="Print" aria-label={`Print ${job.job_number}`} disabled={release.isPending} onClick={() => setPrinting(job)}>
                            <PrintIcon />
                          </button>
                        )}
                        {verifiable(job) && (
                          <button type="button" className="btn btn-success btn-small" title="Verify" aria-label={`Verify ${job.job_number}`} onClick={() => setVerifying(job.request_id)}>
                            <CheckIcon />
                          </button>
                        )}
                        <Link className="btn btn-secondary btn-small" title="Open Job" aria-label={`Open ${job.job_number}`} to={`/admin/verify/${job.request_id}`}>
                          <ViewIcon />
                        </Link>
                      </div>
                    </td>
                  </tr>
                ))}
                {data.length === 0 && (
                  <tr>
                    <td colSpan={HEADINGS.length}><div className="empty">No print jobs yet.</div></td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {release.error && <div className="notice warn" role="alert">{release.error.message}</div>}
      {release.data && (
        <section className="card card-pad" style={{ marginTop: 16 }}>
          <div className="toolbar" style={{ marginTop: 0 }}>
            <h2 className="section-title">{release.data.job_number}</h2>
            <button type="button" className="btn btn-secondary btn-small" onClick={() => release.reset()}>Close Output</button>
          </div>
          <OutputSheets output={release.data} />
        </section>
      )}
      {printing && (
        <Modal
          title={`Print ${printing.job_number}`}
          onClose={() => setPrinting(null)}
          footer={
            <>
              <button type="button" className="btn btn-secondary" onClick={() => setPrinting(null)}>Back</button>
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => {
                  release.mutate(printing)
                  setPrinting(null)
                }}
              >
                Print
              </button>
            </>
          }
        >
          <div className="notice">
            Cheque numbers {serials(printing)} for {printing.customer_name}.{' '}
            {printing.print_count === 0
              ? 'Load the stationery first. The output holds the full account number.'
              : `Printed ${printing.print_count} time(s) already. Destroy any bad sheets first.`}
          </div>
        </Modal>
      )}
      {checked && verifiable(checked) && (
        <VerificationForm key={checked.job_number} job={checked} onClose={() => setVerifying(null)} />
      )}
    </>
  )
}
