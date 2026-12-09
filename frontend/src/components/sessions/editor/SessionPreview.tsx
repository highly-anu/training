import type { useDraftPreview } from '@/hooks/useDraftPreview'
import { EQUIPMENT_LABELS } from '@/lib/gen/clientVocab'
import { modalityHex } from '@/lib/modalityColors'
import { WorkoutBlocks } from '@/components/blocks/WorkoutBlocks'
import { FailedState } from '@/components/shared/states'

/** A session draft as the app will draw it, and its weeks: the server's words only. */
export function SessionPreview({ reading }: { reading: ReturnType<typeof useDraftPreview> }) {
  const { blank, preview, shown, modality } = reading
  return (
    <section aria-label="Preview" className="flex flex-col gap-3">
      <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">As it will be shown</h3>
      {blank && <p className="text-sm text-muted-foreground">Add an exercise and the session appears here as the app draws it.</p>}
      {!blank && preview.isError && <FailedState size="compact" title="Could not read the draft" error={preview.error} onRetry={() => preview.refetch()} />}
      {shown?.session && (
        <>
          <p className="text-sm text-muted-foreground">
            About {shown.session.minutes} min
            {shown.session.equipment.length > 0 && ` · ${shown.session.equipment.map((e) => EQUIPMENT_LABELS[e as keyof typeof EQUIPMENT_LABELS] ?? e).join(', ')}`}
          </p>
          <WorkoutBlocks blocks={shown.session.preview} accent={modalityHex(modality)} />
          {shown.session.forecast.length > 0 && (
            <div className="flex flex-col gap-2">
              <h4 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Week by week</h4>
              {shown.session.forecast.map((f) => (
                <div key={f.role} className="text-sm">
                  <div className="font-medium">{f.exercise}</div>
                  <ol className="text-muted-foreground">
                    {f.weeks.map((line, i) => <li key={i} className="tabular-nums">Week {i + 1}: {line ?? 'as written'}</li>)}
                  </ol>
                </div>
              ))}
            </div>
          )}
        </>
      )}
      {shown && !shown.ok && <p className="text-sm text-muted-foreground">The preview follows once the marked blocks are complete.</p>}
    </section>
  )
}
