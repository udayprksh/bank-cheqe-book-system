import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { useState, type ReactNode } from 'react'
import { Link, useParams } from 'react-router'

import { PRODUCT_NAMES } from '../../components/format'
import { PageHead } from '../../components/PageHead'
import { PrintOnceButton } from '../../components/PrintOnceButton'
import { SheetPreview } from '../../components/SheetPreview'
import { StatusBadge } from '../../components/StatusBadge'
import { fetchPreview, fetchPrintJob, type JobDetails } from '../../services/printApi'

function Item({ label, children, wide }: { label: string; children: ReactNode; wide?: boolean }) {
  return (
    <div className="detail-item" style={wide ? { gridColumn: '1 / -1' } : undefined}>
      <div className="detail-label">{label}</div>
      <div className="detail-value">{children}</div>
    </div>
  )
}

const MISSING = 'Not configured'

function Details({ job }: { job: JobDetails }) {
  return (
    <section className="card card-pad">
      <h2 className="section-title">Print Details</h2>
      <div className="detail-list" style={{ marginTop: 12 }}>
        <Item label="Request Number">{job.request_no}</Item>
        <Item label="Product">{job.account_type} – {PRODUCT_NAMES[job.account_type]}</Item>
        <Item label="Customer Name">{job.customer_name}</Item>
        <Item label="Account Number">{job.masked_account_no}</Item>
        <Item label="Branch">{job.branch_code} – {job.branch_name}</Item>
        <Item label="Branch Address">{job.branch_address.join(', ')}</Item>
        <Item label="Books × Leaves">{job.book_count} × {job.leaves_per_book}</Item>
        <Item label="Physical Sheets">{job.sheet_count} ({job.sheets_per_book} per book)</Item>
        <Item label="Sequence / Next Serial">
          {job.sequence_group} · {job.next_serial}{' '}
          {!job.sequence_active && <StatusBadge status="PAUSED" />}
        </Item>
        <Item label="MICR Code">{job.micr_code ?? MISSING}</Item>
        <Item label="Account Code">{job.account_code ?? MISSING}</Item>
        <Item label="Transaction Code">{job.transaction_code ?? MISSING}</Item>
        <Item label="Print Template" wide>
          {job.template.code} version {job.template.version}{' '}
          <StatusBadge status={job.template.calibration_status} />
        </Item>
      </div>
    </section>
  )
}

export function PrintJobPage() {
  const id = Number(useParams().id)
  const [book, setBook] = useState(1)
  const job = useQuery({ queryKey: ['admin', 'print-queue', id], queryFn: () => fetchPrintJob(id) })
  const preview = useQuery({
    queryKey: ['admin', 'print-queue', id, 'preview', book],
    queryFn: () => fetchPreview(id, book),
    placeholderData: keepPreviousData,
  })
  const failure = job.error ?? preview.error

  return (
    <>
      <PageHead
        title="Print Job Details"
        subtitle="Check the print data and layout before printing."
        actions={<Link className="btn btn-secondary" to="/admin/print-queue">Back to Print Queue</Link>}
      />
      {failure && <div className="notice warn" role="alert">{failure.message}</div>}
      {job.data && (
        <>
          {!job.data.production_output_enabled && (
            <div className="notice warn">
              <b>Production printing is disabled.</b>
              <ul style={{ margin: '6px 0 0', paddingLeft: 18 }}>
                {job.data.production_blockers.map((blocker) => <li key={blocker}>{blocker}</li>)}
              </ul>
            </div>
          )}
          <Details job={job.data} />
          <PrintOnceButton job={job.data} />
        </>
      )}
      {preview.data && (
        <section className="card card-pad" style={{ marginTop: 16 }}>
          <div className="toolbar" style={{ marginTop: 0 }}>
            <div>
              <h2 className="section-title">Sample Preview</h2>
              <div className="section-desc">
                Sample numbers, masked account. Schematic layout, not to scale. Not for printing.
              </div>
            </div>
            <label className="small-note">
              Book{' '}
              <select value={book} onChange={(e) => setBook(Number(e.target.value))}>
                {Array.from({ length: preview.data.book_count }, (_, i) => (
                  <option key={i + 1} value={i + 1}>{i + 1}</option>
                ))}
              </select>
            </label>
          </div>
          <SheetPreview key={preview.data.book_sequence} preview={preview.data} />
        </section>
      )}
    </>
  )
}
