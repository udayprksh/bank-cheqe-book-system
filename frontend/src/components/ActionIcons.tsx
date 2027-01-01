/* Small icons for table actions. Each button that uses one carries its own label. */
import type { ReactNode } from 'react'

const icon = (shape: ReactNode) => (
  <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {shape}
  </svg>
)

export const PrintIcon = () => icon(<><path d="M6 9V3h12v6M6 18H4a1 1 0 0 1-1-1v-6a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v6a1 1 0 0 1-1 1h-2M6 14h12v7H6z" /></>)
export const CheckIcon = () => icon(<><path d="M20 6 9 17l-5-5" /></>)
export const ViewIcon = () => icon(<><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z" /><circle cx="12" cy="12" r="3" /></>)
