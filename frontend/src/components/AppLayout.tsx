import { useQueryClient } from '@tanstack/react-query'
import { useEffect } from 'react'
import { NavLink, Outlet, useLocation } from 'react-router'

import { navigation } from '../app/navigation'
import { tourSteps } from '../app/tourSteps'
import { CURRENT_USER, homePath, useLogout } from '../hooks/useAuth'
import type { CurrentUser } from '../services/authApi'
import { TourOffer, TourOverlay, useTour } from './OnboardingTour'

export function AppLayout({ user }: { user: CurrentUser }) {
  const signOut = useLogout()
  const client = useQueryClient()
  const { pathname } = useLocation()
  const steps = tourSteps[user.role]
  const tour = useTour(user.username, steps)

  // Notice an expired or revoked session as soon as the user moves to another screen.
  useEffect(() => {
    void client.invalidateQueries({ queryKey: CURRENT_USER })
  }, [client, pathname])

  const branch = user.branch ? `${user.branch.code} – ${user.branch.name}` : null
  const scope = branch ?? 'Head Office · Global Access'

  return (
    <>
      <div className="app" inert={tour.running !== null}>
        <header className="topbar">
          <div className="brand">
            <div className="brandmark" aria-hidden="true">🏦</div>
            <div>
              <div className="brand-title">Cheque Book Management System</div>
              <div className="brand-sub">Centralized Cheque Book Request &amp; Printing System</div>
            </div>
          </div>
          <div className="top-right">
            <div className="top-pill">⌖ &nbsp; {branch ? `Branch: ${branch}` : scope}</div>
            <div className="user-chip">
              <div className="avatar" aria-hidden="true">{user.role === 'ADMIN' ? 'A' : 'B'}</div>
              <div className="user-text">
                <div style={{ fontWeight: 700, fontSize: 12 }}>{user.full_name}</div>
                <div style={{ fontSize: 10, color: '#c7d9ef' }}>{scope}</div>
              </div>
            </div>
            <button className="logout" type="button" data-tour="replay" onClick={tour.start}>
              Take the tour
            </button>
            <button className="logout" type="button" onClick={() => signOut.mutate()} disabled={signOut.isPending}>
              ↪ Logout
            </button>
          </div>
        </header>
        <div className="layout">
          <aside className="sidebar">
            <nav aria-label="Main">
              {navigation[user.role].map((group) => (
                <div key={group.label}>
                  <div className="side-label">{group.label}</div>
                  {group.items.map((item) => (
                    <NavLink key={item.path} to={item.path} className="nav-btn">
                      <span className="nav-icon" aria-hidden="true">{item.icon}</span>
                      <span>{item.label}</span>
                    </NavLink>
                  ))}
                </div>
              ))}
            </nav>
            <div className="sidebar-note">
              🔒 <b>Secure workspace</b>
              <br />
              Access is restricted to the logged-in user's role and branch scope.
            </div>
          </aside>
          <main className="main">
            {signOut.isError && (
              <div className="notice warn" role="alert">Logout failed: {signOut.error.message}</div>
            )}
            <Outlet />
          </main>
        </div>
        <footer className="footer">
          <span>© 2026 Bank Cheque Book Management System. All rights reserved.</span>
          <span>Version 1.0.0 &nbsp;·&nbsp; {branch ?? 'Head Office'} &nbsp;·&nbsp; Help &amp; Support</span>
        </footer>
      </div>
      {tour.offer && pathname === homePath(user.role) && (
        <TourOffer onStart={tour.start} onDismiss={tour.dismiss} />
      )}
      {tour.running && <TourOverlay steps={tour.running} onClose={tour.close} />}
    </>
  )
}
