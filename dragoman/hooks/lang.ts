// Language detection and UI strings. No model calls here: deciding whether a
// reply needs a fold must cost nothing.

export type Target = { code: string | null; name: string }

type Ui = {
  show: string
  hide: string
  loading: string
  error: string
  retry: string
  summary: string
  decision: string
  translation: string
  replies: string
}

const EN: Ui = {
  show: 'Show in English',
  hide: 'Hide',
  loading: 'Interpreting…',
  error: 'Could not interpret this reply.',
  retry: 'Try again',
  summary: 'Summary',
  decision: 'Your call',
  translation: 'Full translation',
  replies: 'Suggested replies (adds to the prompt)',
}

// code → English name (sent to the model), native name, UI strings.
const LANGS: Record<string, { name: string; native: string; ui?: Ui }> = {
  ko: {
    name: 'Korean',
    native: '한국어',
    ui: {
      show: '한국어로 보기',
      hide: '접기',
      loading: '통역하는 중…',
      error: '이 답변을 통역하지 못했어요.',
      retry: '다시 시도',
      summary: '요약',
      decision: '내가 정할 것',
      translation: '전체 통역',
      replies: '추천 답장 (누르면 입력창에 들어가요)',
    },
  },
  ja: {
    name: 'Japanese',
    native: '日本語',
    ui: {
      show: '日本語で見る',
      hide: '閉じる',
      loading: '通訳中…',
      error: 'この返答を通訳できませんでした。',
      retry: '再試行',
      summary: '要約',
      decision: 'あなたが決めること',
      translation: '全文翻訳',
      replies: '返信の候補（押すと入力欄に入ります）',
    },
  },
  zh: {
    name: 'Chinese (Simplified)',
    native: '中文',
    ui: {
      show: '用中文查看',
      hide: '收起',
      loading: '正在翻译…',
      error: '无法翻译这条回复。',
      retry: '重试',
      summary: '摘要',
      decision: '需要你决定',
      translation: '完整翻译',
      replies: '建议回复（点击填入输入框）',
    },
  },
  en: { name: 'English', native: 'English', ui: EN },
  es: {
    name: 'Spanish',
    native: 'Español',
    ui: {
      show: 'Ver en español',
      hide: 'Ocultar',
      loading: 'Interpretando…',
      error: 'No se pudo interpretar esta respuesta.',
      retry: 'Reintentar',
      summary: 'Resumen',
      decision: 'Lo que debes decidir',
      translation: 'Traducción completa',
      replies: 'Respuestas sugeridas (se añaden al mensaje)',
    },
  },
  fr: {
    name: 'French',
    native: 'Français',
    ui: {
      show: 'Voir en français',
      hide: 'Masquer',
      loading: 'Interprétation…',
      error: 'Impossible d’interpréter cette réponse.',
      retry: 'Réessayer',
      summary: 'Résumé',
      decision: 'À vous de décider',
      translation: 'Traduction complète',
      replies: 'Réponses suggérées (ajoutées au message)',
    },
  },
  de: {
    name: 'German',
    native: 'Deutsch',
    ui: {
      show: 'Auf Deutsch anzeigen',
      hide: 'Ausblenden',
      loading: 'Wird übersetzt…',
      error: 'Diese Antwort konnte nicht übersetzt werden.',
      retry: 'Erneut versuchen',
      summary: 'Zusammenfassung',
      decision: 'Deine Entscheidung',
      translation: 'Vollständige Übersetzung',
      replies: 'Antwortvorschläge (werden in die Eingabe eingefügt)',
    },
  },
  pt: {
    name: 'Portuguese',
    native: 'Português',
    ui: {
      show: 'Ver em português',
      hide: 'Ocultar',
      loading: 'Interpretando…',
      error: 'Não foi possível interpretar esta resposta.',
      retry: 'Tentar de novo',
      summary: 'Resumo',
      decision: 'Você decide',
      translation: 'Tradução completa',
      replies: 'Respostas sugeridas (vão para a caixa de texto)',
    },
  },
  it: { name: 'Italian', native: 'Italiano' },
  ru: {
    name: 'Russian',
    native: 'Русский',
    ui: {
      show: 'Показать на русском',
      hide: 'Скрыть',
      loading: 'Перевожу…',
      error: 'Не удалось перевести этот ответ.',
      retry: 'Повторить',
      summary: 'Кратко',
      decision: 'Нужно ваше решение',
      translation: 'Полный перевод',
      replies: 'Варианты ответа (вставляются в поле ввода)',
    },
  },
  vi: {
    name: 'Vietnamese',
    native: 'Tiếng Việt',
    ui: {
      show: 'Xem bằng tiếng Việt',
      hide: 'Ẩn',
      loading: 'Đang dịch…',
      error: 'Không thể dịch câu trả lời này.',
      retry: 'Thử lại',
      summary: 'Tóm tắt',
      decision: 'Bạn cần quyết định',
      translation: 'Bản dịch đầy đủ',
      replies: 'Gợi ý trả lời (thêm vào ô nhập)',
    },
  },
  id: { name: 'Indonesian', native: 'Bahasa Indonesia' },
  tr: { name: 'Turkish', native: 'Türkçe' },
  pl: { name: 'Polish', native: 'Polski' },
  nl: { name: 'Dutch', native: 'Nederlands' },
  ar: { name: 'Arabic', native: 'العربية' },
  he: { name: 'Hebrew', native: 'עברית' },
  hi: { name: 'Hindi', native: 'हिन्दी' },
  th: { name: 'Thai', native: 'ไทย' },
  el: { name: 'Greek', native: 'Ελληνικά' },
}

const STOPWORDS: Record<string, string[]> = {
  en: ['please', 'what', 'does', 'how', 'why', 'my', 'me', 'your', 'the', 'and', 'is', 'are', 'to', 'of', 'that', 'this', 'it', 'for', 'with', 'you', 'be', 'on', 'not', 'have', 'should', 'will', 'can', 'was', 'which', 'would'],
  es: ['esto', 'favor', 'eso', 'qué', 'puedes', 'hazlo', 'el', 'los', 'las', 'que', 'y', 'es', 'un', 'una', 'por', 'para', 'con', 'se', 'del', 'está', 'pero', 'como', 'más', 'también', 'puedes'],
  fr: ['tu', 'je', 'peux', 'fais', 'ça', 'les', 'le', 'les', 'des', 'est', 'et', 'une', 'pour', 'pas', 'dans', 'avec', 'ce', 'vous', 'sur', 'qui', 'du', 'au', 'être', 'cette'],
  de: ['du', 'kannst', 'bitte', 'mach', 'mal', 'der', 'die', 'das', 'und', 'ist', 'nicht', 'ein', 'eine', 'zu', 'mit', 'ich', 'sie', 'den', 'auf', 'für', 'auch', 'wir', 'dem', 'wird'],
  pt: ['os', 'que', 'é', 'um', 'uma', 'para', 'com', 'não', 'em', 'do', 'da', 'por', 'mais', 'você', 'isso', 'também', 'são'],
  it: ['puoi', 'i', 'fai', 'questa', 'il', 'lo', 'che', 'di', 'è', 'un', 'una', 'per', 'non', 'con', 'sono', 'del', 'della', 'gli', 'anche', 'come', 'questo'],
  nl: ['kun', 'jij', 'wat', 'dit', 'graag', 'het', 'een', 'en', 'is', 'van', 'niet', 'dat', 'op', 'te', 'met', 'voor', 'zijn', 'ook', 'je', 'maar', 'deze'],
  id: ['yang', 'dan', 'di', 'ini', 'itu', 'untuk', 'dengan', 'tidak', 'ada', 'dari', 'akan', 'saya', 'bisa', 'kami', 'anda'],
  tr: ['ve', 'bir', 'bu', 'için', 'ile', 'çok', 'ne', 'değil', 'olarak', 'gibi', 'ama', 'daha', 'şu'],
  pl: ['w', 'z', 'na', 'się', 'nie', 'jest', 'że', 'do', 'jak', 'ale', 'czy', 'co', 'tak', 'jestem'],
}

// Letters only one of these languages uses: each one counts as a hit for it.
const LETTERS: Record<string, RegExp> = {
  pl: /[łąęśźżń]/giu,
  tr: /[ğış]/giu,
  de: /[ß]/giu,
  es: /[ñ¿¡]/giu,
  pt: /[ãõ]/giu,
}

const VIETNAMESE = /[ạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹđ]/giu

/** The text a reader reads: code, links and paths removed. */
export function prose(text: string): string {
  return text
    .replace(/```[\s\S]*?(```|$)/g, ' ')
    .replace(/`[^`\n]*`/g, ' ')
    .replace(/https?:\/\/\S+/g, ' ')
    .replace(/(?:[\w.-]+\/)+[\w.-]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
}

function count(text: string, re: RegExp): number {
  return text.match(re)?.length ?? 0
}

/** The language code of a text, or null when there is too little to tell. */
export function detect(text: string): string | null {
  const body = prose(text)
  const scripts: [string, number][] = [
    ['ko', count(body, /[가-힣ᄀ-ᇿ㄰-㆏]/g) * 2.5],
    ['kana', count(body, /[぀-ヿ]/g) * 2.5],
    ['han', count(body, /[一-鿿]/g) * 2.5],
    ['ru', count(body, /[Ѐ-ӿ]/g)],
    ['ar', count(body, /[؀-ۿ]/g)],
    ['he', count(body, /[֐-׿]/g)],
    ['th', count(body, /[฀-๿]/g)],
    ['hi', count(body, /[ऀ-ॿ]/g)],
    ['el', count(body, /[Ͱ-Ͽ]/g)],
    ['latin', count(body, /[A-Za-zÀ-ɏ]/g)],
  ]
  const total = scripts.reduce((sum, [, n]) => sum + n, 0)
  if (total < 12) {
    return null
  }
  scripts.sort((a, b) => b[1] - a[1])
  const top = scripts[0]?.[0] ?? 'latin'
  const kana = scripts.find(([s]) => s === 'kana')?.[1] ?? 0
  if (top === 'kana' || (top === 'han' && kana > 0)) {
    return 'ja'
  }
  if (top === 'han') {
    return 'zh'
  }
  if (top !== 'latin') {
    return top
  }

  const letters = count(body, /[A-Za-zÀ-ɏ]/g)
  if (count(body, VIETNAMESE) > letters * 0.04) {
    return 'vi'
  }
  const words = body.toLowerCase().match(/[a-zÀ-ɏ]+/g) ?? []
  let best: string | null = null
  let bestHits = 0
  for (const [code, list] of Object.entries(STOPWORDS)) {
    const set = new Set(list)
    const marks = LETTERS[code] ? count(body, LETTERS[code]!) : 0
    const hits = words.reduce((n, w) => n + (set.has(w) ? 1 : 0), 0) + marks
    if (hits > bestHits) {
      best = code
      bestHits = hits
    }
  }

  return bestHits >= 2 ? best : null
}

/** The language to read replies in: the setting, else the one the person writes in. */
export function resolveTarget(setting: string, detectedUser: string): Target | null {
  const wanted = setting.trim()
  if (wanted === '' || wanted.toLowerCase() === 'auto') {
    const known = LANGS[detectedUser]
    return known ? { code: detectedUser, name: known.name } : null
  }
  const lower = wanted.toLowerCase()
  for (const [code, lang] of Object.entries(LANGS)) {
    if (lower === code || lower === lang.name.toLowerCase() || lower === lang.native.toLowerCase()) {
      return { code, name: lang.name }
    }
  }

  return { code: null, name: wanted }
}

export function uiText(target: Target): Ui {
  const lang = target.code ? LANGS[target.code] : undefined
  if (lang?.ui) {
    return lang.ui
  }

  return { ...EN, show: lang ? lang.native : target.name }
}

/** A short stable hash for keying a reply block. */
export function hash(text: string): string {
  let h = 5381
  for (let i = 0; i < text.length; i++) {
    h = ((h << 5) + h + text.charCodeAt(i)) | 0
  }

  return (h >>> 0).toString(36)
}
