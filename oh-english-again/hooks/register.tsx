import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'

import type { Briefing, Entry } from '../types'
import { detect, hash, prose, resolveTarget, uiText } from './lang'
import type { Target } from './lang'

// Change a tag when that value's fields change: it declines what an earlier
// version stored, which outlives a reload.
const entries = atom(
  { plugin: 'oh-english-again', key: 'entries' } as const,
  {} as Record<string, Entry>,
  { shape: 'entries-1' },
)
// lang-2: lang-1 could hold a language learned from a system notification.
const userLang = atom({ plugin: 'oh-english-again', key: 'userLang' } as const, '', {
  shape: 'lang-2',
})
const STORE_KEY = 'readerLang'

// Only what the person typed says which language they read: notifications,
// other sessions, schedules and plugins arrive as prompts too.
const PERSON_ORIGINS = new Set(['composer', 'bridge'])
export function isPersonPrompt(e: { origin?: { kind: string }; isMeta?: true; command?: unknown }): boolean {
  return e.command === undefined && e.isMeta !== true && PERSON_ORIGINS.has(e.origin?.kind ?? '')
}
const lastPrompt = atom({ plugin: 'oh-english-again', key: 'lastPrompt' } as const, '', {
  shape: 'prompt-1',
})

const MAX_ENTRIES = 60
const MIN_PROSE = 40
const STALE_MS = 120_000

const SCHEMA = {
  type: 'object',
  additionalProperties: false,
  required: ['headline', 'summary', 'decision', 'replies', 'translation'],
  properties: {
    headline: { type: 'string' },
    summary: { type: 'array', items: { type: 'string' } },
    decision: { type: 'string' },
    replies: {
      type: 'array',
      items: {
        type: 'object',
        additionalProperties: false,
        required: ['label', 'text'],
        properties: { label: { type: 'string' }, text: { type: 'string' } },
      },
    },
    translation: { type: 'string' },
  },
}

const SYSTEM = `You interpret a coding agent's reply for the developer who is reading it. The developer reads best in TARGET_LANGUAGE.

Answer with one JSON object and nothing else:
{"headline": string, "summary": string[], "decision": string, "replies": [{"label": string, "text": string}], "translation": string}

- headline: one line saying what the reply is about.
- summary: 2 or 3 short bullets with what was done or found.
- decision: what the agent is asking the developer to decide or do, in one sentence. Empty string when it asks nothing.
- replies: when the agent asks something, 2 or 3 short answers the developer could send back, each with a 2-4 word label. Write the reply text in TARGET_LANGUAGE. Empty array when it asks nothing.
- translation: the whole reply in natural TARGET_LANGUAGE, as markdown, keeping its structure.

Rules:
- Write every field in TARGET_LANGUAGE.
- Keep code blocks, inline code, file paths, commands, flags, identifiers, URLs and numbers exactly as written.
- Use the terms developers who speak TARGET_LANGUAGE actually use; keep a technical term in English when that is what they would say.
- Do not add facts, opinions or advice that the reply does not contain.`

function prune(map: Record<string, Entry>): Record<string, Entry> {
  const items = Object.entries(map)
  if (items.length <= MAX_ENTRIES) {
    return map
  }
  items.sort((a, b) => b[1].at - a[1].at)

  return Object.fromEntries(items.slice(0, MAX_ENTRIES))
}

function parseBriefing(raw: string): Briefing | null {
  const start = raw.indexOf('{')
  const end = raw.lastIndexOf('}')
  if (start < 0 || end <= start) {
    return null
  }
  try {
    const value = JSON.parse(raw.slice(start, end + 1))
    if (typeof value?.translation !== 'string') {
      return null
    }

    return {
      headline: String(value.headline ?? ''),
      summary: Array.isArray(value.summary) ? value.summary.map(String).slice(0, 4) : [],
      decision: String(value.decision ?? ''),
      replies: Array.isArray(value.replies)
        ? value.replies
            .filter((r: unknown) => typeof (r as { text?: unknown })?.text === 'string')
            .map((r: { label?: unknown; text: string }) => ({
              label: String(r.label ?? r.text).slice(0, 40),
              text: r.text,
            }))
            .slice(0, 3)
        : [],
      translation: value.translation,
    }
  } catch {
    return null
  }
}

function briefingMarkdown(b: Briefing, t: ReturnType<typeof uiText>): string {
  const parts: string[] = []
  if (b.headline) {
    parts.push(`**${b.headline}**`)
  }
  if (b.summary.length > 0) {
    parts.push(`**${t.summary}**\n${b.summary.map(s => `- ${s}`).join('\n')}`)
  }
  if (b.decision) {
    parts.push(`**${t.decision}**: ${b.decision}`)
  }
  parts.push(`**${t.translation}**\n\n${b.translation}`)

  return parts.join('\n\n')
}

export const register: Register = (on, options) => {
  const setting = String(options.targetLanguage ?? 'auto')
  const model = String(options.model ?? 'haiku')

  on('session.start', async ($, e, next) => {
    const stored = await $.store.get(STORE_KEY)
    if (typeof stored === 'string' && stored !== '') {
      await update($, userLang, current => current || stored)
    }

    return next(e)
  })

  // The language the person writes in is the language they read best. One
  // pasted log in another language must not flip it: a change needs two
  // prompts in a row that agree.
  let candidate: string | null = null
  // A short prompt often has too little to tell (Latin-script ones above all),
  // so the last few typed prompts are read together when one alone says nothing.
  const recent: string[] = []
  on('prompt.submit', async ($, e, next) => {
    if (!isPersonPrompt(e)) {
      return next(e)
    }
    try {
      recent.push(e.text.slice(0, 500))
      if (recent.length > 5) {
        recent.shift()
      }
      const code = detect(e.text) ?? detect(recent.join('\n'))
      const current = await read($, userLang)
      let chosen: string | null = null
      if (code === null || code === current) {
        candidate = null
      } else if (current === '' || candidate === code) {
        chosen = code
        candidate = null
      } else {
        candidate = code
      }
      if (chosen !== null) {
        const value = chosen
        await update($, userLang, () => value)
        await $.store.set(STORE_KEY, value).catch(() => undefined)
      }
      await update($, lastPrompt, () => e.text.slice(0, 1500))
    } catch {
      // Never hold up a prompt over the reader's language.
    }

    return next(e)
  })

  on('ui.render', { component: 'AssistantMessage' }, async ($, e, next) => {
    const text = e.props.text
    if (e.props.isSummary || prose(text).length < MIN_PROSE) {
      return next(e)
    }
    const target: Target | null = resolveTarget(setting, await read($, userLang))
    const source = detect(text)
    if (target === null || source === null || source === target.code) {
      return next(e)
    }

    // Keyed by the block's opening, so a block still streaming keeps its fold.
    const id = `${e.requestId}:${hash(text.slice(0, 160))}`
    const entry = (await read($, entries))[id]
    const t = uiText(target)
    const original = await next(e)
    const { Box, Button, Markdown, Text } = $.ui.resolve(e)

    // A press has a 10 s budget and the model can take longer, so the call
    // runs from a timer: the press returns at once and the fold shows a spinner.
    const startInterpret = () => {
      $.clock.after(0, () => {
        void interpret()
      })
    }

    const interpret = async () => {
      let briefing: Briefing | null = null
      let failure = 'unreadable reply'
      try {
        // Read here, not while drawing, so a new prompt does not redraw every fold.
        const asked = await read($, lastPrompt)
        const prompt = [
          asked ? `The developer's last message to the agent:\n<message>\n${asked}\n</message>\n` : '',
          `The agent's reply to interpret:\n<reply>\n${text}\n</reply>`,
        ].join('\n')
        const result = await $.model.complete({
          model,
          system: SYSTEM.replaceAll('TARGET_LANGUAGE', target.name),
          prompt,
          schema: SCHEMA,
          maxTokens: 8000,
          timeoutMs: 90_000,
        })
        if (result.isAnswered) {
          briefing = parseBriefing(result.text)
        } else {
          failure = String(result.reason)
        }
      } catch (error) {
        failure = error instanceof Error ? error.message.slice(0, 120) : 'request refused'
      }
      const done = briefing
      await update($, entries, map => {
        const cur: Entry = map[id] ?? { isOpen: true, status: 'loading', at: Date.now() }
        const updated: Entry =
          done === null
            ? { ...cur, status: 'error', error: failure }
            : { ...cur, status: 'done', briefing: done, error: undefined }

        return { ...map, [id]: updated }
      })
    }

    const toggle = async () => {
      let shouldRun = false
      await update($, entries, map => {
        const cur: Entry = map[id] ?? { isOpen: false, status: 'idle', at: Date.now() }
        const isOpen = !cur.isOpen
        // A call cut off by a reload leaves 'loading' behind; after a while it may run again.
        const isStale = cur.status === 'loading' && Date.now() - cur.at > STALE_MS
        shouldRun = isOpen && (cur.status === 'idle' || cur.status === 'error' || isStale)

        return prune({
          ...map,
          [id]: { ...cur, isOpen, status: shouldRun ? 'loading' : cur.status, at: Date.now() },
        })
      })
      if (shouldRun) {
        startInterpret()
      }
    }

    const retry = async () => {
      await update($, entries, map => {
        const loading: Entry = { ...map[id], at: Date.now(), isOpen: true, status: 'loading', error: undefined }

        return { ...map, [id]: loading }
      })
      startInterpret()
    }

    const isOpen = entry?.isOpen === true
    const status = entry?.status ?? 'idle'
    const briefing = entry?.briefing

    return (
      <Box flexDirection="column">
        {original}
        <Box flexDirection="column" marginTop={1}>
          <Button key={`${id}:toggle`} plain onPress={toggle}>
            {isOpen ? `▾ 🌐 ${t.hide}` : `▸ 🌐 ${t.show}`}
          </Button>
          {isOpen && status === 'loading' && <Text dimColor>{`⏳ ${t.loading}`}</Text>}
          {isOpen && status === 'error' && (
            <Box flexDirection="column">
              <Text dimColor>
                {t.error} ({entry?.error ?? 'error'})
              </Text>
              <Button key={`${id}:retry`} onPress={retry}>
                {t.retry}
              </Button>
            </Box>
          )}
          {isOpen && status === 'done' && briefing !== undefined && (
            <Box flexDirection="column" borderStyle="round" paddingX={1}>
              <Markdown text={briefingMarkdown(briefing, t)} />
              {briefing.replies.length > 0 && <Text dimColor>{t.replies}</Text>}
              {briefing.replies.map((reply, i) => (
                <Button
                  key={`${id}:reply${i}`}
                  onPress={() => $.prompt.fill({ text: reply.text, mode: 'replace' })}
                >
                  {`${i + 1}. ${reply.label}`}
                </Button>
              ))}
            </Box>
          )}
        </Box>
      </Box>
    )
  })
}
