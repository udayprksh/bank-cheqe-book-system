import { keepPreviousData, useInfiniteQuery } from '@tanstack/react-query'
import { useState } from 'react'

import { formatDateTime, statusText } from '../../components/format'
import { PageHead } from '../../components/PageHead'
import { fetchAudit } from '../../services/auditApi'

const HEADINGS = ['Date & Time', 'User', 'Action', 'Module', 'Record ID', 'Remarks']

export function AuditPage({ title, subtitle }: { title: string; subtitle: string }) {
  const [search, setSearch] = useState('')
  const { data, error, hasNextPage, fetchNextPage, isFetchingNextPage } = useInfiniteQuery({
    queryKey: ['admin', 'audit', search],
    queryFn: ({ pageParam }) => fetchAudit(search, pageParam),
    initialPageParam: undefined as number | undefined,
    getNextPageParam: (last) => (last.has_more ? last.entries[last.entries.length - 1].id : undefined),
    placeholderData: keepPreviousData,
    // Every action adds events, so a cached list is out of date.
    staleTime: 0,
  })
  const entries = data?.pages.flatMap((page) => page.entries)

  return (
    <>
      <PageHead title={title} subtitle={subtitle} />
      {error && <div className="notice warn" role="alert">{error.message}</div>}
      <section className="card card-pad">
        <div className="toolbar" style={{ marginTop: 0 }}>
          <div>
            <h2 className="section-title">System Audit Trail</h2>
            <div className="section-desc">
              {data ? `${data.pages[0].total} recorded event(s) · newest first` : 'Loading…'}
            </div>
          </div>
          <div className="filter-row">
            <input
              className="filter-input"
              aria-label="Search audit history"
              placeholder="Search action / module / user…"
              maxLength={100}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
        </div>
        {entries && (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>{HEADINGS.map((heading) => <th key={heading}>{heading}</th>)}</tr>
              </thead>
              <tbody>
                {entries.map((entry) => (
                  <tr key={entry.id}>
                    <td>{formatDateTime(entry.occurred_at)}</td>
                    <td>{entry.user}</td>
                    <td><b>{statusText(entry.action)}</b></td>
                    <td>{entry.module}</td>
                    <td>{entry.record_id ?? '—'}</td>
                    <td style={{ whiteSpace: 'normal', minWidth: 200 }}>
                      {entry.remarks ?? (entry.details ? '' : '—')}
                      {entry.details && <div className="small-note">{entry.details}</div>}
                    </td>
                  </tr>
                ))}
                {entries.length === 0 && (
                  <tr><td colSpan={HEADINGS.length}><div className="empty">No matching events.</div></td></tr>
                )}
              </tbody>
            </table>
          </div>
        )}
        {hasNextPage && (
          <button type="button" className="btn btn-secondary" style={{ marginTop: 12 }} disabled={isFetchingNextPage} onClick={() => fetchNextPage()}>
            Show older events
          </button>
        )}
        <div className="small-note" style={{ marginTop: 10 }}>
          Audit records are append-only. They cannot be edited or deleted.
        </div>
      </section>
    </>
  )
}
