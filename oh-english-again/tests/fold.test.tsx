import { expect, test } from 'claude-code/testing'

import { detect } from '../hooks/lang'
import { isPersonPrompt } from '../hooks/register'

const ENGLISH =
  'The repo is cloned and the CLI entry points now point at that clone. Should I start with the API key fix or the parser tests?'
const KOREAN = '클론을 마쳤고 설치 링크도 모두 클론 폴더를 보도록 바꿨어요. API 키 수정부터 할까요, 파서 테스트부터 할까요?'

const BRIEFING = {
  headline: '설정 상태와 다음 작업 선택',
  summary: ['클론 완료', '링크 교체 완료'],
  decision: 'API 키 수정과 파서 테스트 중 무엇부터 할지',
  replies: [
    { label: 'API 키부터', text: 'API 키 수정부터 해줘.' },
    { label: '테스트부터', text: '파서 테스트부터 해줘.' },
  ],
  translation: '저장소를 클론했고 CLI 진입점이 이제 그 클론을 가리켜요.',
}

// Stands for the engine's own drawing of the reply, beneath the plugin.
const engine = (on: any) => {
  // A timer fires as soon as it is asked: the test's stand-in for the engine's clock.
  on('clock.after', () => ({ value: {} }))
  return on('ui.render', ($: any, e: any) => {
    const { Text } = $.ui.resolve(e)

    return <Text>{e.props.text}</Text>
  })
}

const reply = (text: string, surface: 'terminal' | 'desktop') =>
  ({
    plugin: 'oh-english-again',
    surface,
    component: 'AssistantMessage',
    requestId: 'msg-1',
    props: { text, isFirstOfReply: true },
  }) as const

test('detects languages by script and by common words', async () => {
  expect(detect(ENGLISH)).toBe('en')
  expect(detect(KOREAN)).toBe('ko')
  expect(detect('このファイルを修正しました。テストを追加しますか？')).toBe('ja')
  expect(detect('我已经修改了这个文件。要不要添加测试？')).toBe('zh')
  expect(detect('He clonado el repositorio y los enlaces ya apuntan a la copia. ¿Quieres que empiece por la clave?')).toBe('es')
  expect(detect('Я обновил файл и добавил тесты для парсера.')).toBe('ru')
  expect(detect('`npm test` ok')).toBe(null)
})

test('a Korean reader gets a fold under an English reply, on every surface', { options: { targetLanguage: 'Korean' } }, async ($, on) => {
  engine(on)
  const asked: string[] = []
  on('model.complete', (_, e) => {
    asked.push(String(e.system ?? ''))

    return {
      value: {
        isAnswered: true,
        text: JSON.stringify(BRIEFING),
        model: 'haiku',
        usage: { input_tokens: 1, output_tokens: 1, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 },
      },
    } as never
  })
  const filled: string[] = []
  on('prompt.fill', (_, e) => {
    filled.push(e.text)

    return { isFilled: true, text: e.text, cursor: e.text.length }
  })

  for (const surface of ['terminal', 'desktop'] as const) {
    const ui = await $.ui.mount(reply(ENGLISH, surface))
    // The first surface opens the fold; the second finds it open, as the state is the session's.
    if (surface === 'terminal') {
      const toggle = await ui.find({ type: 'Button', text: /한국어로 보기/ })
      expect(toggle).toBeDefined()
      await ui.press({ key: toggle!.key! })
    }

    expect(await ui.find({ type: 'Button', text: /접기/ })).toBeDefined()
    const body = await ui.find({ type: 'Markdown' })
    expect(String(body?.props?.text ?? '')).toContain('저장소를 클론했고')

    const first = await ui.find({ type: 'Button', text: /API 키부터/ })
    await ui.press({ key: first!.key! })
    await ui.unmount()
  }

  // The second surface reuses the briefing the first one fetched.
  expect(asked.length).toBe(1)
  expect(asked[0]).toContain('Korean')
  expect(filled).toEqual(['API 키 수정부터 해줘.', 'API 키 수정부터 해줘.'])
})

test('a reply already in the reader’s language gets no fold', { options: { targetLanguage: 'Korean' } }, async ($, on) => {
  engine(on)
  const ui = await $.ui.mount(reply(KOREAN, 'desktop'))
  expect(await ui.find({ type: 'Button' })).toBeUndefined()
  await ui.unmount()
})

test('only prompts the person typed teach the reader’s language', async () => {
  expect(isPersonPrompt({ origin: { kind: 'composer' } })).toBe(true)
  expect(isPersonPrompt({ origin: { kind: 'bridge' } })).toBe(true)
  expect(isPersonPrompt({ origin: { kind: 'task-notification' } })).toBe(false)
  expect(isPersonPrompt({ origin: { kind: 'plugin' } })).toBe(false)
  expect(isPersonPrompt({ origin: { kind: 'composer' }, isMeta: true })).toBe(false)
  expect(isPersonPrompt({ origin: { kind: 'composer' }, command: {} })).toBe(false)
})

test('an English notification does not make Korean replies foreign', async ($, on) => {
  engine(on)
  on('prompt.submit', (_, e) => ({ text: e.text }))

  // A plugin's or the engine's own prompt, never the person's.
  await $.prompt.submit({ text: 'Your mod failed when it ran: the press hook ran past its budget. Edit the mod to mend it.' })

  const ui = await $.ui.mount(reply(KOREAN, 'desktop'))
  expect(await ui.find({ type: 'Button' })).toBeUndefined()
  await ui.unmount()
})

test('a failed call offers a retry', { options: { targetLanguage: 'ko' } }, async ($, on) => {
  engine(on)
  on('model.complete', () => ({ value: { isAnswered: false, reason: 'aborted' } }) as never)

  const ui = await $.ui.mount(reply(ENGLISH, 'desktop'))
  const toggle = await ui.find({ type: 'Button', text: /한국어로 보기/ })
  await ui.press({ key: toggle!.key! })
  expect(await ui.find({ type: 'Button', text: /다시 시도/ })).toBeDefined()
  await ui.unmount()
})

test('detects the other common Latin-script languages', async () => {
  expect(detect('J’ai mis à jour le fichier et les tests passent. Voulez-vous que je continue avec la suite ?')).toBe('fr')
  expect(detect('Ich habe die Datei aktualisiert und die Tests sind grün. Soll ich mit dem nächsten Schritt weitermachen?')).toBe('de')
  expect(detect('Eu atualizei o arquivo e os testes passaram. Você quer que eu continue com a próxima etapa?')).toBe('pt')
  expect(detect('Ho aggiornato il file e i test sono passati. Vuoi che continui con il prossimo passo?')).toBe('it')
})

test('a model call that throws ends in a retry, not a stuck spinner', { options: { targetLanguage: 'ko' } }, async ($, on) => {
  engine(on)
  on('model.complete', () => {
    throw new Error('model blocked')
  })

  const ui = await $.ui.mount(reply(ENGLISH, 'desktop'))
  const toggle = await ui.find({ type: 'Button', text: /한국어로 보기/ })
  await ui.press({ key: toggle!.key! })
  expect(await ui.find({ type: 'Button', text: /다시 시도/ })).toBeDefined()
  await ui.unmount()
})
