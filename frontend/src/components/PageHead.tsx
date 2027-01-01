import type { ReactNode } from 'react'

export function PageHead({ title, subtitle, actions }: { title: string; subtitle: string; actions?: ReactNode }) {
  return (
    <div className="page-head">
      <div>
        <div className="crumb">Home &nbsp;›&nbsp; {title}</div>
        <h1 className="page-title">{title}</h1>
        <div className="page-sub">{subtitle}</div>
      </div>
      <div className="head-actions">{actions}</div>
    </div>
  )
}
