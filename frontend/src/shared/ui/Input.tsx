import { forwardRef, useId } from 'react'
import type { InputHTMLAttributes } from 'react'

type InputProps = Omit<InputHTMLAttributes<HTMLInputElement>, 'size'> & {
  label?: string
  hint?: string
  error?: string
  inputSize?: 'sm' | 'md' | 'lg'
}

const sizeClasses = {
  sm: 'min-h-9 px-3 text-sm',
  md: 'min-h-11 px-3.5 text-base',
  lg: 'min-h-12 px-4 text-base',
} satisfies Record<NonNullable<InputProps['inputSize']>, string>

export const Input = forwardRef<HTMLInputElement, InputProps>(function Input(
  {
    label,
    hint,
    error,
    inputSize = 'md',
    id: providedId,
    className = '',
    'aria-describedby': describedBy,
    'aria-invalid': ariaInvalid,
    ...props
  },
  ref,
) {
  const generatedId = useId()
  const id = providedId ?? generatedId
  const hintId = hint ? `${id}-hint` : undefined
  const errorId = error ? `${id}-error` : undefined
  const descriptionIds = [describedBy, hintId, errorId].filter(Boolean).join(' ') || undefined

  const inputClasses = [
    'w-full rounded-lg border bg-surface-container-lowest text-on-surface placeholder:text-on-surface-variant transition-colors duration-200 focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-secondary disabled:cursor-not-allowed disabled:bg-surface-container-low disabled:opacity-60',
    error ? 'border-error' : 'border-outline-variant',
    sizeClasses[inputSize],
    className,
  ].filter(Boolean).join(' ')

  return (
    <div className="grid gap-1.5">
      {label && <label htmlFor={id} className="text-sm font-semibold text-on-surface">{label}</label>}
      <input
        {...props}
        ref={ref}
        id={id}
        className={inputClasses}
        aria-describedby={descriptionIds}
        aria-invalid={ariaInvalid ?? (error ? true : undefined)}
      />
      {hint && <p id={hintId} className="text-sm text-on-surface-variant">{hint}</p>}
      {error && <p id={errorId} className="text-sm text-error" role="alert">{error}</p>}
    </div>
  )
})
