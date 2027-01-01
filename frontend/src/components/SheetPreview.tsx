/* The variable data on three-up stationery. On screen it sits on a scan of the sheet (styles.css);
   only the variable data is printed. Real print coordinates are measured on the bank's stationery. */
import { useState } from 'react'

import type { Leaf, Preview } from '../services/printApi'

const POSITIONS = ['TOP', 'MIDDLE', 'BOTTOM']

export function LeafView({ leaf }: { leaf: Leaf }) {
  return (
    <>
      <div className="leaf-address">
        {leaf.branch_address.map((line) => <div key={line}>{line}</div>)}
      </div>
      <div className="leaf-account"><span className="leaf-label">A/c: </span>{leaf.account_number}</div>
      <div className="leaf-customer">{leaf.customer_name}</div>
      <div className="leaf-bottom">
        <span>{leaf.cheque_number}</span>
        <span>{leaf.micr_code ?? 'MICR code not set'}</span>
        <span>{leaf.account_code ?? 'Account code not set'}</span>
        <span>{leaf.transaction_code ?? 'Transaction code not set'}</span>
      </div>
    </>
  )
}

export function SheetPreview({ preview }: { preview: Preview }) {
  const [index, setIndex] = useState(0)
  const sheet = preview.sheets[index]

  return (
    <div className="sheet-preview">
      <div className="inline-actions" style={{ justifyContent: 'center', marginBottom: 10 }}>
        <button type="button" className="btn btn-secondary btn-small" disabled={index === 0} onClick={() => setIndex(index - 1)}>
          Previous Sheet
        </button>
        <span className="small-note" aria-live="polite">
          Sheet {sheet.sheet_number} of {preview.sheets.length}
        </span>
        <button type="button" className="btn btn-secondary btn-small" disabled={index === preview.sheets.length - 1} onClick={() => setIndex(index + 1)}>
          Next Sheet
        </button>
      </div>
      <div className="sheet">
        {sheet.leaves.map((leaf, i) => (
          <div className="leaf" key={POSITIONS[i]} role="group" aria-label={`${POSITIONS[i]} leaf`}>
            <span className="leaf-watermark" aria-hidden="true">SAMPLE</span>
            {leaf ? <LeafView leaf={leaf} /> : <div className="leaf-blank">Blank position</div>}
          </div>
        ))}
      </div>
    </div>
  )
}
