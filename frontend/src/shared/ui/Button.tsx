import type { ButtonHTMLAttributes } from 'react'

type ButtonVariant =
  | 'primary'
  | 'secondary'
  | 'outline'
  | 'ghost'
  | 'danger'
  | 'pastel'

type ButtonSize = 'sm' | 'md' | 'lg'

export type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant
  size?: ButtonSize
  fullWidth?: boolean
}

const variantClasses: Record<ButtonVariant, string> = {
  primary:
    'border-transparent bg-primary text-on-primary hover:bg-on-surface-variant',
  secondary:
    'border-transparent bg-secondary text-on-secondary hover:bg-tertiary',
  outline:
    'border-outline-variant bg-transparent text-on-surface hover:bg-surface-container-low',
  ghost:
    'border-transparent bg-transparent text-on-surface hover:bg-surface-container-low',
  danger:
    'border-transparent bg-error text-on-error hover:bg-on-error-container',
  pastel:
    'border-transparent bg-pastel-aqua text-on-pastel-aqua hover:bg-tertiary-container',
}

const sizeClasses: Record<ButtonSize, string> = {
  sm: 'min-h-9 px-3 text-sm',
  md: 'min-h-11 px-4 text-base',
  lg: 'min-h-12 px-6 text-base',
}

export function Button({
  variant = 'primary',
  size = 'md',
  fullWidth = false,
  className = '',
  type = 'button',
  disabled,
  ...props
}: ButtonProps) {
  const classes = [
    'inline-flex items-center justify-center gap-2 rounded-pill border font-semibold transition-colors duration-200 cursor-pointer focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-secondary disabled:cursor-not-allowed disabled:opacity-50',
    variantClasses[variant],
    sizeClasses[size],
    fullWidth ? 'w-full' : '',
    className,
  ].filter(Boolean).join(' ')

  return (
    <button
      {...props}
      type={type}
      disabled={disabled}
      className={classes}
    />
  )
}