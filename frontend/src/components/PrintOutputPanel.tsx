/* The restricted output. It lives only in this component: leaving the page discards it, and
   Print fetches it again with the same serials. The server counts each fetch. */
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef } from 'react'

import { releaseOutput, type PrintJob, type PrintOutput } from '../services/printApi'
import { LeafView } from './SheetPreview'

export function PrintOutputPanel({ job }: { job: PrintJob }) {
  const client = useQueryClient()
  const release = useMutation({
    mutationFn: () => releaseOutput(job.request_id, job.version),
    // Holds the full account number: do not keep it after the page is left.
    gcTime: 0,
    onSettled: () => client.invalidateQueries({ queryKey: ['admin'] }),
  })
  const output = release.data
  // The dialog opens once for each release, after the sheets are on the page.
  const printed = useRef<PrintOutput>(undefined)

  useEffect(() => {
    if (!output || printed.current === output) return
    printed.current = output
    window.print()
  }, [output])

  return (
    <section className="card card-pad" style={{ marginTop: 16 }}>
      <h2 className="section-title">Print Cheques</h2>
      {release.error && <div className="notice warn" role="alert">{release.error.message}</div>}
      <div className="notice">
        {job.print_count === 0
          ? 'Load the stationery first. The output holds the full account number.'
          : `Printed ${job.print_count} time(s). Printing again uses the same cheque numbers. Destroy any bad sheets first.`}
      </div>
      <button type="button" className="btn btn-primary" disabled={release.isPending} onClick={() => release.mutate()}>
        {job.print_count === 0 ? 'Print' : 'Print Again'}
      </button>
      {output && (
        <>
          <div className="notice warn" style={{ marginTop: 12 }}>
            Test output only: the layout is not calibrated. When the cheques are correct, pass them below.
          </div>
          <div className="print-output" style={{ marginTop: 12 }}>
            {output.books.flatMap((sheets, book) =>
              sheets.map((sheet) => (
                <div className="sheet" key={`${book}-${sheet.sheet_number}`}>
                  {sheet.leaves.map((leaf, i) => (
                    <div className="leaf" key={i}>
                      {output.test_only && <span className="leaf-watermark">TEST ONLY</span>}
                      {leaf && <LeafView leaf={leaf} />}
                    </div>
                  ))}
                </div>
              )),
            )}
          </div>
        </>
      )}
    </section>
  )
}
