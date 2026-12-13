import { useState } from 'react'
import { Sparkles } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'
import { OptionList } from '@/components/shared/OptionList'
import type { QuestionRound, RoundAnswers } from '@/api/methods'
import {
  ROUND_WORDS, isAnswered, needsText, pickProblem, roundAnswers, withChoice, type Picks,
} from '@/lib/methodBuild'

const SECTION = 'text-[10px] uppercase tracking-widest text-muted-foreground/60 font-medium'

/**
 * The questions the server asks between the description and the build
 * (roadmap 21.13): one card a question, an own-words line under each, and what
 * is assumed when it is left alone. Every question may be skipped; the answers
 * leave through `onBuild`, which starts the build.
 */
export function MethodQuestions({
  round, revises, pending, problem, onBuild, onBack,
}: {
  round: QuestionRound
  revises: boolean
  pending: boolean
  /** Why the build could not be started, in the server's words. */
  problem?: string | null
  onBuild: (answers: RoundAnswers) => void
  onBack: () => void
}) {
  const [picks, setPicks] = useState<Picks>({})
  const [tried, setTried] = useState(false)
  const problems = Object.fromEntries(round.questions.map((q) => [q.id, pickProblem(q, picks[q.id])]))
  const blocked = Object.values(problems).some(Boolean)
  const answered = round.questions.filter((q) => isAnswered(picks[q.id])).length

  function build() {
    setTried(true)
    if (!blocked) onBuild(roundAnswers(round, picks))
  }

  return (
    <form className="space-y-6" onSubmit={(e) => { e.preventDefault(); build() }}>
      <div className="space-y-1">
        <h2 className="text-sm font-semibold">{ROUND_WORDS.title}</h2>
        <p className="text-[11px] text-muted-foreground">{ROUND_WORDS.lead}</p>
      </div>

      {round.known.length > 0 && (
        <div className="rounded-xl border border-border/50 bg-card/30 p-4 space-y-2">
          <p className={SECTION}>{ROUND_WORDS.known}</p>
          <ul className="space-y-1 text-xs">
            {round.known.map((k) => (
              <li key={k.id}><span className="text-muted-foreground">{k.header}: </span>{k.text}</li>
            ))}
          </ul>
        </div>
      )}

      {round.questions.map((q) => {
        const pick = picks[q.id]
        const wanted = needsText(q, pick)
        const shown = tried ? problems[q.id] : null
        return (
          <div key={q.id} className="rounded-xl border border-border/50 bg-card/30 p-4 space-y-3">
            <p className={SECTION}>{q.header}</p>
            <OptionList
              name={`question-${q.id}`}
              legend={q.question}
              legendClassName="mb-2 text-sm font-medium text-foreground"
              className="space-y-2 pt-0 text-sm"
              options={q.options}
              chosen={pick?.choices ?? []}
              multi={q.multi}
              onPick={(id) => setPicks((p) => ({ ...p, [q.id]: withChoice(q, p[q.id], id) }))}
            >
              <Textarea
                rows={2}
                className="mt-2"
                value={pick?.text ?? ''}
                onChange={(e) => setPicks((p) => ({ ...p, [q.id]: { choices: p[q.id]?.choices ?? [], text: e.target.value } }))}
                aria-label={`${q.header}: ${wanted ? ROUND_WORDS.ownNeeded : ROUND_WORDS.own}`}
                placeholder={wanted ? ROUND_WORDS.ownNeeded : `${ROUND_WORDS.own} (optional)`}
                aria-invalid={!!shown}
                aria-describedby={shown ? `question-${q.id}-problem` : undefined}
              />
            </OptionList>
            {shown && <p id={`question-${q.id}-problem`} role="alert" className="text-[11px] text-bad">{shown}</p>}
            {!isAnswered(pick) && (
              <p className="text-[11px] text-muted-foreground">{ROUND_WORDS.assumedLead}{q.assumed}</p>
            )}
          </div>
        )
      })}

      {problem && <p role="alert" className="text-xs text-bad">{problem}</p>}

      <div className="flex flex-wrap items-center justify-between gap-3">
        <Button type="button" variant="ghost" size="sm" onClick={onBack} disabled={pending}>{ROUND_WORDS.back}</Button>
        <div className="flex gap-2">
          <Button
            type="button" variant="outline" size="sm" disabled={pending}
            onClick={() => onBuild(roundAnswers(round, picks, true))}
          >
            {ROUND_WORDS.skip}
          </Button>
          <Button type="submit" size="sm" loading={pending} disabled={answered === 0} className="gap-1.5">
            <Sparkles className="size-4" /> {revises ? 'Build the revision' : ROUND_WORDS.build}
          </Button>
        </div>
      </div>
    </form>
  )
}
