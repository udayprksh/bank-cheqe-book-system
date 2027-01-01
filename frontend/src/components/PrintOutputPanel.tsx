/* The restricted output. The server gives it out once, so it lives only in this component:
   leaving the page discards it. */
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'

import { releaseOutput, type PrintJob } from '../services/printApi'
import { LeafView } from './SheetPreview'

export function PrintOutputPanel({ job }: { job: PrintJob }) {
  const client = useQueryClient()
  const [printed, setPrinted] = useState(false)
  const release = useMutation({
    mutationFn: () => releaseOutput(job.request_id, job.version),
    // Holds the full account number: do not keep it after the page is left.
    gcTime: 0,
    onSettled: () => client.invalidateQueries({ queryKey: ['admin'] }),
  })
  const output = release.data

  useEffect(() => {
    if (!output) return
    const warn = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [output])

  return (
    <section className="card card-pad" style={{ marginTop: 16 }}>
      <h2 className="section-title">Print Output</h2>
      {release.error && <div className="notice warn" role="alert">{release.error.message}</div>}
      {!output && job.output_released_at && (
        <div className="notice warn">
          The output was already released and cannot be shown again. If it was not printed correctly, record
          the outcome as failed or uncertain.
        </div>
      )}
      {!output && !job.output_released_at && (
        <>
          <div className="notice">
            The output is shown once and holds the full account number. Have the stationery loaded first:
            leaving or reloading the page discards it.
          </div>
          <button type="button" className="btn btn-primary" disabled={release.isPending} onClick={() => release.mutate()}>
            Show Print Output
          </button>
        </>
      )}
      {output && (
        <>
          <div className="notice warn">
            Test output only: the layout is not calibrated. Print now, then record the outcome below.
          </div>
          <button
            type="button"
            className="btn btn-success"
            disabled={printed}
            onClick={() => {
              setPrinted(true)
              window.print()
            }}
          >
            Print Now
          </button>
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
