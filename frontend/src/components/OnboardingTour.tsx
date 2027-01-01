import { useEffect, useLayoutEffect, useRef, useState, type CSSProperties } from 'react'

import type { TourStep } from '../app/tourSteps'

const seenKey = (username: string) => `tour-seen:${username}`

// If the browser blocks storage, the tour is simply offered again.
function hasSeen(username: string) {
  try {
    return localStorage.getItem(seenKey(username)) !== null
  } catch {
    return false
  }
}

function markSeen(username: string) {
  try {
    localStorage.setItem(seenKey(username), '1')
  } catch {
    // Nothing to do.
  }
}

/** The offer for first-time users, and the tour itself. */
export function useTour(username: string, steps: TourStep[]) {
  const [seen, setSeen] = useState(() => hasSeen(username))
  const [running, setRunning] = useState<TourStep[] | null>(null)
  const returnTo = useRef<HTMLElement | null>(null)

  const dismiss = () => {
    markSeen(username)
    setSeen(true)
  }

  const start = () => {
    const present = steps.filter((step) => document.querySelector(step.target))
    if (present.length === 0) return
    returnTo.current = document.activeElement as HTMLElement | null
    setRunning(present)
  }

  const close = () => {
    dismiss()
    setRunning(null)
  }

  // After the page is usable again, put the keyboard back where it was.
  useEffect(() => {
    if (running || !returnTo.current) return
    const previous = returnTo.current.isConnected ? returnTo.current : null
    const fallback = document.querySelector<HTMLElement>('[data-tour="replay"]')
    ;(previous && previous !== document.body ? previous : fallback)?.focus()
    returnTo.current = null
  }, [running])

  return { offer: !seen && !running, running, start, close, dismiss }
}

export function TourOffer({ onStart, onDismiss }: { onStart: () => void; onDismiss: () => void }) {
  return (
    <section className="tour-offer no-print" aria-label="Guided tour">
      <b>New here?</b>
      <p>A short tour shows where everything is. It changes nothing.</p>
      <div className="inline-actions">
        <button type="button" className="btn btn-primary btn-small" onClick={onStart}>Start tour</button>
        <button type="button" className="btn btn-secondary btn-small" onClick={onDismiss}>Not now</button>
      </div>
    </section>
  )
}

const GAP = 12

/** Beside the element if there is room, else below or above it, always inside the window. */
function place(target: DOMRect, card: { width: number; height: number }) {
  const clamp = (value: number, max: number) => Math.max(GAP, Math.min(value, max))
  const maxLeft = window.innerWidth - card.width - GAP
  const maxTop = window.innerHeight - card.height - GAP
  if (target.width < window.innerWidth / 3 && target.right + GAP <= maxLeft && target.left < window.innerWidth / 3) {
    return { left: target.right + GAP, top: clamp(target.top, maxTop) }
  }
  const below = target.bottom + GAP
  const top = below <= maxTop ? below : target.top - card.height - GAP
  return { left: clamp(target.left, maxLeft), top: clamp(top, maxTop) }
}

/**
 * Highlights one element at a time. It only reads the page: it never clicks, navigates or submits.
 * The caller makes the page behind it inert.
 */
export function TourOverlay({ steps, onClose }: { steps: TourStep[]; onClose: () => void }) {
  const [index, setIndex] = useState(0)
  const [spot, setSpot] = useState<CSSProperties>({})
  const [position, setPosition] = useState<CSSProperties>({})
  const card = useRef<HTMLDivElement>(null)
  const next = useRef<HTMLButtonElement>(null)
  const step = steps[index]
  const last = index === steps.length - 1

  useLayoutEffect(() => {
    const element = document.querySelector(step.target)
    if (!element) return
    element.scrollIntoView?.({ block: 'nearest', inline: 'nearest' })
    const measure = () => {
      const box = element.getBoundingClientRect()
      setSpot({ left: box.left - 4, top: box.top - 4, width: box.width + 8, height: box.height + 8 })
      setPosition(place(box, card.current!.getBoundingClientRect()))
    }
    measure()
    window.addEventListener('resize', measure)
    window.addEventListener('scroll', measure, true)
    return () => {
      window.removeEventListener('resize', measure)
      window.removeEventListener('scroll', measure, true)
    }
  }, [step])

  useEffect(() => next.current?.focus(), [index])

  useEffect(() => {
    const key = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
      if (event.key === 'ArrowRight') setIndex((i) => Math.min(i + 1, steps.length - 1))
      if (event.key === 'ArrowLeft') setIndex((i) => Math.max(i - 1, 0))
    }
    window.addEventListener('keydown', key)
    return () => window.removeEventListener('keydown', key)
  }, [onClose, steps.length])

  return (
    <div className="tour no-print">
      <div className="tour-spot" style={spot} aria-hidden="true" />
      <div
        ref={card}
        className="tour-card"
        style={position}
        role="dialog"
        aria-modal="true"
        aria-labelledby="tour-title"
        aria-describedby="tour-text"
      >
        <div className="tour-head">
          <span className="small-note" aria-live="polite">Step {index + 1} of {steps.length}</span>
          <button type="button" className="close" aria-label="Close tour" onClick={onClose}>×</button>
        </div>
        <h2 className="section-title" id="tour-title">{step.title}</h2>
        <p id="tour-text">{step.text}</p>
        <div className="tour-actions">
          {!last && <button type="button" className="linklike" onClick={onClose}>Skip tour</button>}
          <div className="inline-actions">
            {index > 0 && (
              <button type="button" className="btn btn-secondary btn-small" onClick={() => setIndex(index - 1)}>Back</button>
            )}
            <button
              ref={next}
              type="button"
              className="btn btn-primary btn-small"
              onClick={() => (last ? onClose() : setIndex(index + 1))}
            >
              {last ? 'Finish' : 'Next'}
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}
