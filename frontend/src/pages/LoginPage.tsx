import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Navigate } from 'react-router'
import { z } from 'zod'

import { homePath, useCurrentUser, useLogin } from '../hooks/useAuth'

const schema = z.object({
  username: z.string().trim().min(1, 'Enter your username').max(50),
  password: z.string().min(1, 'Enter your password').max(128),
})

export function LoginPage() {
  const { data: user } = useCurrentUser()
  const signIn = useLogin()
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema) })

  if (user) return <Navigate to={homePath(user.role)} replace />

  return (
    <main className="login-screen">
      <div>
        <div className="login-card">
          <div className="login-logo" aria-hidden="true">🏦</div>
          <h1>Cheque Book Management</h1>
          <p>Centralized cheque book request, printing and dispatch management system.</p>
          {signIn.isError && (
            <div className="notice warn" role="alert">{signIn.error.message}</div>
          )}
          <form noValidate onSubmit={handleSubmit((values) => signIn.mutate(values))}>
            <div className="field">
              <label htmlFor="username">Username <span className="req">*</span></label>
              <input id="username" autoComplete="username" placeholder="Enter username" {...register('username')} />
              {errors.username && <span className="field-error">{errors.username.message}</span>}
            </div>
            <div className="field">
              <label htmlFor="password">Password <span className="req">*</span></label>
              <input id="password" type="password" autoComplete="current-password" placeholder="Enter password" {...register('password')} />
              {errors.password && <span className="field-error">{errors.password.message}</span>}
            </div>
            <button className="btn btn-primary" type="submit" disabled={signIn.isPending}>
              {signIn.isPending ? 'Signing in…' : 'Sign in securely →'}
            </button>
          </form>
        </div>
      </div>
    </main>
  )
}
