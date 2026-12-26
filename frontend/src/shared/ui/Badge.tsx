import type { HTMLAttributes } from 'react'

type BadgeTone = 'neutral' | 'primary' | 'success' | 'warning' | 'error' | 'info'

export type BadgeProps = HTMLAttributes<HTMLSpanElement> & {
  tone?: BadgeTone
  size?: 'sm' | 'md'
}

const toneClasses: Record<BadgeTone, string> = {
  neutral: 'bg-surface-container text-on-surface',
  primary: 'bg-primary-container text-on-primary-container',
  success: 'bg-pastel-butter text-on-pastel-butter',
  warning: 'bg-warning text-on-warning',
  error: 'bg-error-container text-on-error-container',
  info: 'bg-pastel-aqua text-on-pastel-aqua',
}

const sizeClasses = {
  sm: 'px-2 py-0.5 text-xs',
  md: 'px-2.5 py-1 text-sm',
} satisfies Record<NonNullable<BadgeProps['size']>, string>

export function Badge({
  tone = 'neutral',
  size = 'md',
  className = '',
  ...props
}: BadgeProps) {
  const classes = [
    'inline-flex w-fit items-center rounded-pill font-semibold leading-5',
    toneClasses[tone],
    sizeClasses[size],
    className,
  ].filter(Boolean).join(' ')

  return <span {...props} className={classes} />
}
