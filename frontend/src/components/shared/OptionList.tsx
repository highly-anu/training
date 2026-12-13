import type { ReactNode } from 'react'
import { cn } from '@/lib/utils'

export interface ListedOption {
  id: string
  label: string
  description?: string | null
  /** Said after the label, quietly ("(default)"). */
  note?: string
}

/**
 * One question and its options: native radios, or checkboxes where several
 * may be chosen, each with a line on what follows from it. The legend is the
 * question, so the group is announced with it (frontend-design §13.16).
 */
export function OptionList({
  name, legend, options, chosen, multi = false, onPick, legendClassName, className, children,
}: {
  name: string
  legend: ReactNode
  options: ListedOption[]
  chosen: string[]
  multi?: boolean
  onPick: (id: string) => void
  legendClassName?: string
  className?: string
  /** Under the options, inside the group. */
  children?: ReactNode
}) {
  return (
    <fieldset className={cn('space-y-1 pt-1', className)}>
      <legend className={cn('text-muted-foreground', legendClassName)}>{legend}</legend>
      {options.map((o) => (
        <label key={o.id} className="flex items-start gap-2">
          <input
            type={multi ? 'checkbox' : 'radio'}
            name={name}
            className="mt-1"
            checked={chosen.includes(o.id)}
            onChange={() => onPick(o.id)}
            // A radio cannot be unpicked by its own change event: a second press clears it.
            onClick={multi ? undefined : () => { if (chosen.includes(o.id)) onPick(o.id) }}
          />
          <span>
            {o.label}{o.note && <span className="text-muted-foreground"> {o.note}</span>}
            {o.description && <span className="block text-xs text-muted-foreground">{o.description}</span>}
          </span>
        </label>
      ))}
      {children}
    </fieldset>
  )
}
