import { useState } from 'react'
import { ChevronDown, RotateCcw, SlidersHorizontal } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Collapse } from '@/components/motion/Collapse'
import { EquipmentPicker } from '@/components/builder/EquipmentPicker'
import { InjuryPicker } from '@/components/builder/InjuryPicker'
import { useInjuryFlags } from '@/api/constraints'
import { useEquipmentGroups } from '@/lib/useEquipmentVocabulary'
import { MINUTE_CHOICES, settingsSummary } from '@/lib/addSession'
import { TRAINING_LEVELS, TRAINING_LEVEL_LABELS } from '@/lib/gen/clientVocab'
import { cn } from '@/lib/utils'
import type { AddConstraints, AddOverrides } from '@/api/sessions'
import type { CustomInjuryFlag, EquipmentId, FatigueState, InjuryFlagId, TrainingLevel } from '@/api/types'

const FATIGUE: Record<FatigueState, string> = {
  fresh: 'Fresh', normal: 'Normal', accumulated: 'Tired', overreached: 'Run down',
}

/**
 * The settings one session is found or written on: the profile's, changeable
 * for this session only (frontend-design §7.6.1). One line says them; it opens
 * to the length, level, how the athlete feels, equipment and injuries. Nothing
 * here writes the profile.
 */
export function SessionSettings({ constraints, changed, customInjuries, assumed, onChange, onCustomInjuries, onReset }: {
  /** The settings in force (the server's reading of profile + overrides). */
  constraints: AddConstraints
  /** The settings that differ from the profile. */
  changed: string[]
  customInjuries: CustomInjuryFlag[]
  /** What the profile does not say, in the server's words. */
  assumed?: { key: string; text: string }[]
  onChange: (patch: AddOverrides) => void
  onCustomInjuries: (list: CustomInjuryFlag[]) => void
  onReset: () => void
}) {
  const [open, setOpen] = useState(false)
  const groups = useEquipmentGroups()
  const { data: flags } = useInjuryFlags()
  const equipmentLabel = (id: string) =>
    groups.flatMap((g) => g.items).find((e) => e.id === id)?.label ?? id.replace(/_/g, ' ')
  const injuryLabel = (id: string) =>
    flags?.find((f) => f.id === id)?.name ?? customInjuries.find((c) => c.id === id)?.name ?? id.replace(/_/g, ' ')
  const customIds = new Set(customInjuries.map((c) => c.id))
  const minutes = MINUTE_CHOICES.includes(constraints.session_time_minutes)
    ? MINUTE_CHOICES : [...MINUTE_CHOICES, constraints.session_time_minutes].sort((a, b) => a - b)

  return (
    <section aria-label="Settings for this session" className="rounded-lg border border-border/60">
      <button type="button" aria-expanded={open} onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2.5 text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring">
        <SlidersHorizontal className="size-3.5 shrink-0 text-muted-foreground" aria-hidden />
        <span className="min-w-0 flex-1">
          <span className="block truncate text-xs font-medium">{settingsSummary(constraints, equipmentLabel, injuryLabel)}</span>
          <span className="block text-[11px] text-muted-foreground">
            {changed.length ? 'Changed for this session' : 'From your profile'}
          </span>
        </span>
        <ChevronDown className={cn('size-4 shrink-0 text-muted-foreground', open && 'rotate-180')} aria-hidden />
      </button>
      <Collapse open={open}>
        <div className="space-y-4 border-t border-border/60 px-3 py-3">
          <div className="grid grid-cols-3 gap-2">
            <div className="space-y-1">
              <Label className="text-xs text-muted-foreground" htmlFor="add-minutes">Length</Label>
              <Select value={String(constraints.session_time_minutes)}
                onValueChange={(v) => onChange({ session_time_minutes: Number(v) })}>
                <SelectTrigger id="add-minutes" className="h-9 text-xs"><SelectValue /></SelectTrigger>
                <SelectContent>{minutes.map((m) => <SelectItem key={m} value={String(m)}>{m} min</SelectItem>)}</SelectContent>
              </Select>
            </div>
            <div className="space-y-1">
              <Label className="text-xs text-muted-foreground" htmlFor="add-level">Level</Label>
              <Select value={constraints.training_level}
                onValueChange={(v) => onChange({ training_level: v as TrainingLevel })}>
                <SelectTrigger id="add-level" className="h-9 text-xs"><SelectValue /></SelectTrigger>
                <SelectContent>
                  {TRAINING_LEVELS.map((lv) => <SelectItem key={lv} value={lv}>{TRAINING_LEVEL_LABELS[lv] ?? lv}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
            <div className="space-y-1">
              <Label className="text-xs text-muted-foreground" htmlFor="add-fatigue">Today you feel</Label>
              <Select value={constraints.fatigue_state}
                onValueChange={(v) => onChange({ fatigue_state: v as FatigueState })}>
                <SelectTrigger id="add-fatigue" className="h-9 text-xs"><SelectValue /></SelectTrigger>
                <SelectContent>
                  {(Object.keys(FATIGUE) as FatigueState[]).map((f) => <SelectItem key={f} value={f}>{FATIGUE[f]}</SelectItem>)}
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="space-y-2">
            <Label className="text-xs">Equipment for this session</Label>
            <EquipmentPicker selected={constraints.equipment as EquipmentId[]}
              onChange={(equipment) => onChange({ equipment })} />
          </div>

          <div className="space-y-2">
            <Label className="text-xs">Injuries for this session</Label>
            <InjuryPicker
              selected={constraints.injury_flags.filter((f) => !customIds.has(f)) as InjuryFlagId[]}
              onChange={(list) => onChange({ injury_flags: [...list, ...customIds] })}
              customInjuries={customInjuries}
              onCustomInjuriesChange={(list) => {
                onCustomInjuries(list)
                onChange({ injury_flags: [...constraints.injury_flags.filter((f) => !customIds.has(f)), ...list.map((c) => c.id)] })
              }} />
          </div>

          {assumed?.map((a) => <p key={a.key} className="text-[11px] text-muted-foreground">Assumed: {a.text}.</p>)}

          <div className="flex items-center justify-between gap-3">
            <p className="text-[11px] text-muted-foreground">Only this session. Your profile stays as it is.</p>
            <Button type="button" variant="ghost" size="sm" disabled={!changed.length} onClick={onReset}>
              <RotateCcw className="size-3.5" /> Reset to profile
            </Button>
          </div>
        </div>
      </Collapse>
    </section>
  )
}
