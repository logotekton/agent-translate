export type Briefing = {
  headline: string
  summary: string[]
  decision: string
  replies: { label: string; text: string }[]
  translation: string
}

export type Entry = {
  isOpen: boolean
  status: 'idle' | 'loading' | 'done' | 'error'
  briefing?: Briefing
  error?: string
  at: number
}

declare module 'claude-code' {
  interface PluginState {
    'oh-english-again': {
      entries: Shaped<Record<string, Entry>>
      userLang: Shaped<string>
      lastPrompt: Shaped<string>
    }
  }
}
