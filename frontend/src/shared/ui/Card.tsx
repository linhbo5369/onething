import type { HTMLAttributes } from 'react'

export type CardProps = HTMLAttributes<HTMLElement> & {
  as?: 'article' | 'div' | 'section'
  variant?: 'default' | 'outlined' | 'muted'
}

const variantClasses = {
  default: 'bg-surface-container-lowest',
  outlined: 'bg-surface-container-lowest',
  muted: 'bg-surface-container-low',
} satisfies Record<NonNullable<CardProps['variant']>, string>

export function Card({
  as: Component = 'div',
  variant = 'default',
  className = '',
  ...props
}: CardProps) {
  const classes = [
    'rounded-card p-5 text-on-surface sm:p-6',
    variantClasses[variant],
    className,
  ].filter(Boolean).join(' ')

  return <Component {...props} className={classes} />
}
