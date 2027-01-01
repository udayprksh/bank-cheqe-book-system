import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link } from 'react-router'
import { z } from 'zod'

import type { Product, RequestDetail, RequestInput } from '../services/branchApi'

const PRINTABLE = /^[^\x00-\x1f\x7f]*$/

// Mirrors the API rules for early feedback; the API is what enforces them.
const schema = (accountRequired: boolean) =>
  z.object({
    customer_name: z.string().trim().min(1, 'Enter the customer name').max(120).regex(PRINTABLE, 'Remove unsupported characters'),
    account_number: z
      .string()
      .trim()
      .refine((v) => (v === '' && !accountRequired) || /^[0-9]{6,20}$/.test(v), 'Enter 6 to 20 digits'),
    account_type: z.string().min(1, 'Select a product code'),
    leaves_per_book: z.string().min(1, 'Select the number of leaves'),
    book_count: z
      .number('Enter 1 to 20 books')
      .int('Enter 1 to 20 books')
      .min(1, 'Enter 1 to 20 books')
      .max(20, 'Enter 1 to 20 books'),
    remarks: z.string().max(500),
    authorization_reference: z.string().max(100),
    cbs_verified: z.boolean().refine(Boolean, 'Confirm the CBS verification before submitting'),
  })

type Values = z.infer<ReturnType<typeof schema>>

interface Props {
  products: Product[]
  branchLabel: string
  /** Present when correcting a returned request. */
  existing?: RequestDetail
  submitting: boolean
  error?: string
  onSubmit: (input: RequestInput) => void
}

export function RequestForm({ products, branchLabel, existing, submitting, error, onSubmit }: Props) {
  const {
    register,
    handleSubmit,
    watch,
    setValue,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema(!existing)),
    defaultValues: {
      customer_name: existing?.customer_name ?? '',
      account_number: '',
      account_type: existing?.account_type ?? '',
      leaves_per_book: existing ? String(existing.leaves_per_book) : '',
      book_count: existing?.book_count ?? 1,
      remarks: existing?.remarks ?? '',
      authorization_reference: existing?.authorization_reference ?? '',
      // Always asked again: a correction needs a fresh check.
      cbs_verified: false,
    },
  })
  const leaves = products.find((p) => p.code === watch('account_type'))?.leaves

  const send = handleSubmit((values) =>
    onSubmit({
      ...values,
      account_number: values.account_number || null,
      leaves_per_book: Number(values.leaves_per_book),
    }),
  )

  const fieldError = (name: keyof Values) =>
    errors[name] && <span className="field-error">{errors[name].message}</span>

  return (
    <section className="card card-pad">
      <div className="notice">Please verify the customer account details and product selection before submitting.</div>
      {error && <div className="notice warn" role="alert">{error}</div>}
      <form noValidate onSubmit={send}>
        <div className="form-grid">
          <div className="field">
            <label htmlFor="customer_name">Customer Name <span className="req">*</span></label>
            <input id="customer_name" maxLength={120} placeholder="Enter customer full name" {...register('customer_name')} />
            {fieldError('customer_name')}
          </div>
          <div className="field">
            <label htmlFor="account_number">Account Number {!existing && <span className="req">*</span>}</label>
            <input
              id="account_number"
              inputMode="numeric"
              autoComplete="off"
              maxLength={20}
              placeholder={existing ? `Unchanged (${existing.masked_account_no})` : 'Enter account number'}
              {...register('account_number')}
            />
            <span className="help">
              {existing ? 'Leave blank to keep the current account number.' : 'Digits only. Account number is masked in list views.'}
            </span>
            {fieldError('account_number')}
          </div>
          <div className="field">
            <label htmlFor="account_type">Account Product Code <span className="req">*</span></label>
            <select
              id="account_type"
              {...register('account_type', { onChange: () => setValue('leaves_per_book', '') })}
            >
              <option value="">Select product code</option>
              {products.map((p) => (
                <option key={p.code} value={p.code}>{p.code} – {p.name}</option>
              ))}
            </select>
            {fieldError('account_type')}
          </div>
          <div className="field">
            <label htmlFor="leaves_per_book">Number of Leaves <span className="req">*</span></label>
            <select id="leaves_per_book" disabled={!leaves} {...register('leaves_per_book')}>
              <option value="">{leaves ? 'Select leaves' : 'Select product code first'}</option>
              {leaves?.map((n) => (
                <option key={n} value={n}>{n} leaves</option>
              ))}
            </select>
            <span className="help">Available options: 20, 25, 50 and 100 leaves.</span>
            {fieldError('leaves_per_book')}
          </div>
          <div className="field">
            <label htmlFor="book_count">Number of Cheque Books <span className="req">*</span></label>
            <input id="book_count" type="number" min={1} max={20} {...register('book_count', { valueAsNumber: true })} />
            <span className="help">Default is 1.</span>
            {fieldError('book_count')}
          </div>
          <div className="field">
            <label htmlFor="branch">Branch</label>
            <input id="branch" value={branchLabel} disabled readOnly />
          </div>
          <div className="field full">
            <label htmlFor="authorization_reference">Customer Authorization Reference</label>
            <input id="authorization_reference" maxLength={100} placeholder="Optional reference" {...register('authorization_reference')} />
          </div>
          <div className="field full">
            <label htmlFor="remarks">Remarks</label>
            <textarea id="remarks" maxLength={500} placeholder="Optional remarks" {...register('remarks')} />
          </div>
          <div className="field full">
            <label>
              <input type="checkbox" style={{ width: 'auto', marginRight: 8 }} {...register('cbs_verified')} />
              I have manually verified the account details and cheque book eligibility in CBS.{' '}
              <span className="req">*</span>
            </label>
            {fieldError('cbs_verified')}
          </div>
        </div>
        <div className="form-actions">
          <Link className="btn btn-secondary" to={existing ? '/branch/history' : '/branch/dashboard'}>Cancel</Link>
          <button className="btn btn-primary" type="submit" disabled={submitting}>
            {submitting ? 'Submitting…' : existing ? 'Resubmit Request →' : 'Submit Request →'}
          </button>
        </div>
      </form>
    </section>
  )
}
