import { useState } from 'react'
import { AlertTriangle } from 'lucide-react'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle } from '@/components/ui/sheet'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Separator } from '@/components/ui/separator'
import { NumberField } from '@/components/ui/number-field'
import { EquipmentPicker } from '@/components/builder/EquipmentPicker'
import { InjuryPicker } from '@/components/builder/InjuryPicker'
import { applyTemporaryChange, previewTemporaryChange, type TemporaryChangePreview } from '@/api/temporaryChanges'
import {
  bodyOf, changesOf, changeWords, dayWords, draftFrom, isoDay, KEEP, PERIOD_LENGTHS, refusalWords, REST, summaryOf,
  type PeriodLength, type TemporaryDraft,
} from '@/lib/temporaryChange'
import type { GeneratedProgram } from '@/api/types'

interface Props {
  open: boolean
  onOpenChange: (open: boolean) => void
  program: GeneratedProgram
}

/**
 * A constraint for a period, inside the program the athlete is on
 * (docs/logic/temporary_changes.md; the phone's is design-system §6.67):
 * travelling with one kettlebell, resting a wrist. The form — how long, what
 * differs from the program's own settings — then the server's preview: each
 * session the period changes, and each the method cannot run in it, for which
 * the athlete picks a stand-in or a rest day. The program's own settings are
 * not changed and the block carries on.
 */
export function TemporaryChangeSheet({ open, onOpenChange, program }: Props) {
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent className="w-full overflow-y-auto sm:max-w-lg">
        <SheetHeader className="mb-4">
          <SheetTitle>Temporary change</SheetTitle>
          <SheetDescription>
            Travelling, or resting something? Change what you train with for a set period. Your program and your
            profile keep their own settings; only the days of the period are written again.
          </SheetDescription>
        </SheetHeader>
        {/* Mounted with the sheet, so each opening starts from the program's settings. */}
        {open && <TemporaryChangeForm program={program} onDone={() => onOpenChange(false)} />}
      </SheetContent>
    </Sheet>
  )
}

function TemporaryChangeForm({ program, onDone }: { program: GeneratedProgram; onDone: () => void }) {
  const base = program.constraints
  const [draft, setDraft] = useState<TemporaryDraft>(() => draftFrom(base, new Date()))
  const [preview, setPreview] = useState<TemporaryChangePreview | null>(null)
  const [answers, setAnswers] = useState<Record<string, string>>({})
  const [busy, setBusy] = useState<'preview' | 'apply' | null>(null)
  const [error, setError] = useState<string | null>(null)

  const edit = (patch: Partial<TemporaryDraft>) => {
    setDraft((d) => ({ ...d, ...patch }))
    // Another period or other settings: the preview on screen is no longer theirs.
    setPreview(null)
    setAnswers({})
  }
  const changesAnything = Object.keys(changesOf(draft, base)).length > 0
  const unanswered = preview ? preview.unfit.filter((u) => !answers[u.key]).length : 0

  async function runPreview() {
    setBusy('preview')
    setError(null)
    try {
      setPreview(await previewTemporaryChange(bodyOf(draft, base)))
    } catch (err) {
      setError(refusalWords(err, 'The period could not be previewed. Try again.'))
    }
    setBusy(null)
  }

  async function apply() {
    setBusy('apply')
    setError(null)
    try {
      await applyTemporaryChange(bodyOf(draft, base, answers))
      onDone()
    } catch (err) {
      setError(refusalWords(err, 'The change could not be applied. Try again.'))
      setBusy(null)
    }
  }

  return (
    <div className="space-y-5">
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="flex flex-col gap-1">
          <Label htmlFor="temporary-length" className="text-xs text-muted-foreground">How long, from today</Label>
          <Select value={draft.length} onValueChange={(v) => edit({ length: v as PeriodLength })}>
            <SelectTrigger id="temporary-length" className="h-9"><SelectValue /></SelectTrigger>
            <SelectContent>
              {PERIOD_LENGTHS.map((p) => <SelectItem key={p.id} value={p.id}>{p.label}</SelectItem>)}
            </SelectContent>
          </Select>
        </div>
        {draft.length === 'date' && (
          <div className="flex flex-col gap-1">
            <Label htmlFor="temporary-until" className="text-xs text-muted-foreground">Until</Label>
            <input
              id="temporary-until"
              type="date"
              value={draft.until}
              min={isoDay(new Date())}
              onChange={(e) => edit({ until: e.target.value || draft.until })}
              className="h-9 rounded-md border border-border bg-background px-3 text-sm focus:outline-none focus:ring-1 focus:ring-primary"
            />
          </div>
        )}
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        <NumberField label="Training days a week" value={draft.days} min={1} max={7}
          onChange={(v) => edit({ days: v ?? draft.days })} />
        <NumberField label="Session length (min)" value={draft.minutes} min={10} max={180} step={10}
          onChange={(v) => edit({ minutes: v ?? draft.minutes })} />
      </div>

      <div className="space-y-2">
        <p className="text-sm font-medium">Equipment in this period</p>
        <EquipmentPicker selected={draft.equipment} onChange={(equipment) => edit({ equipment })} />
      </div>

      <div className="space-y-2">
        <p className="text-sm font-medium">Injuries in this period</p>
        <InjuryPicker selected={draft.injuries} onChange={(injuries) => edit({ injuries })} />
      </div>

      <Separator />

      {!preview && (
        <Button className="w-full" onClick={() => void runPreview()} disabled={!changesAnything || busy !== null}
          loading={busy === 'preview'}>
          Preview the period
        </Button>
      )}
      {!preview && !changesAnything && (
        <p className="text-xs text-muted-foreground">Change something above to preview what the period does.</p>
      )}

      {preview && (
        <div className="space-y-4" aria-live="polite">
          <div className="rounded-xl border bg-card p-4">
            <p className="text-sm font-semibold">{preview.text}</p>
            <p className="mt-0.5 text-xs text-muted-foreground">{summaryOf(preview.sessions)}</p>
          </div>

          {preview.unfit.length > 0 && (
            <div className="space-y-2">
              <p className="text-sm font-medium">Cannot run as written</p>
              <p className="text-xs text-muted-foreground">
                Pick what you do instead. A stand-in is not part of your method, so it earns it no progress.
              </p>
              <ul className="space-y-2">
                {preview.unfit.map((u) => (
                  <li key={u.key} className="rounded-lg border px-3 py-2">
                    <p className="text-[11px] text-muted-foreground">{dayWords(u.date)}</p>
                    <p className="text-sm font-medium">{u.name}</p>
                    <p className="text-xs text-muted-foreground">{u.reason}</p>
                    <Select value={answers[u.key] ?? ''} onValueChange={(v) => setAnswers((a) => ({ ...a, [u.key]: v }))}>
                      <SelectTrigger className="mt-2 h-9" aria-label={`Instead of ${u.name} on ${dayWords(u.date)}`}>
                        <SelectValue placeholder="Choose what to do instead" />
                      </SelectTrigger>
                      <SelectContent>
                        {u.alternatives.map((a) => (
                          <SelectItem key={a.archetype_id} value={a.archetype_id}>
                            {a.minutes ? `${a.name} · ${a.minutes} min` : a.name}
                          </SelectItem>
                        ))}
                        <SelectItem value={REST}>Rest this day</SelectItem>
                        {u.canKeep && <SelectItem value={KEEP}>Keep it, with the gaps</SelectItem>}
                      </SelectContent>
                    </Select>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {preview.changes.length > 0 && (
            <div className="space-y-2">
              <p className="text-sm font-medium">Changes</p>
              <ul className="divide-y rounded-lg border">
                {preview.changes.map((c) => (
                  <li key={c.key} className="px-3 py-2">
                    <p className="text-[11px] text-muted-foreground">{dayWords(c.date)}</p>
                    <p className="text-sm">{changeWords(c)}</p>
                    {c.before && c.change !== 'added' && (
                      <p className="text-xs text-muted-foreground">Instead of {c.before}</p>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}

          <p className="text-xs text-muted-foreground">{preview.afterText}</p>

          <Button className="w-full" onClick={() => void apply()} loading={busy === 'apply'}
            disabled={busy !== null || unanswered > 0 || !preview.affected}>
            Apply {preview.window.words}
          </Button>
          {unanswered > 0 && (
            <p className="text-xs text-muted-foreground">
              {unanswered} session{unanswered === 1 ? '' : 's'} still need{unanswered === 1 ? 's' : ''} an answer.
            </p>
          )}
        </div>
      )}

      {error && (
        <p role="alert" className="flex items-start gap-2 text-xs text-warn">
          <AlertTriangle className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
          {error}
        </p>
      )}
    </div>
  )
}
