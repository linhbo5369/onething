import type { SuccessCriterion } from '../api/types'

export type CriteriaListItem = Pick<SuccessCriterion, 'criterion_id' | 'description' | 'required'>

export type CriteriaListProps = {
  criteria: readonly CriteriaListItem[]
  title?: string
  className?: string
  showRequired?: boolean
}

export function CriteriaList({
  criteria,
  title = 'Success criteria',
  className = '',
  showRequired = true,
}: CriteriaListProps) {
  const classes = ['grid gap-3', className].filter(Boolean).join(' ')

  return (
    <section className={classes} aria-label={title}>
      <h2 className="font-display text-lg font-semibold text-on-surface">{title}</h2>
      {criteria.length > 0 ? (
        <ul className="grid gap-2">
          {criteria.map(criterion => (
            <li
              key={criterion.criterion_id}
              className="flex items-start gap-3 rounded-lg bg-surface-container-lowest px-4 py-3 text-on-surface"
            >
              <span
                aria-hidden="true"
                className="mt-1.5 size-2 shrink-0 rounded-full bg-secondary"
              />
              <span className="min-w-0 flex-1">{criterion.description}</span>
              {showRequired && (
                <span className="shrink-0 text-xs font-medium text-on-surface-variant">
                  {criterion.required ? 'Required' : 'Optional'}
                </span>
              )}
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-on-surface-variant">No success criteria provided.</p>
      )}
    </section>
  )
}
