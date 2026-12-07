import { expect, test } from 'claude-code/testing'

import { detect, resolveTarget, uiText } from '../hooks/lang'

// Each sentence is the kind of thing a coding agent or a developer writes.
const SAMPLES: [string, string][] = [
  ['ko', '파서를 고쳤고 테스트도 모두 통과했어요. 다음으로 설치 스크립트를 정리할까요?'],
  ['ja', 'パーサーを修正して、テストもすべて通りました。次にインストールスクリプトを整理しますか？'],
  ['zh', '我修复了解析器，所有测试都通过了。接下来要整理安装脚本吗？'],
  ['en', 'I fixed the parser and all the tests pass now. Should I clean up the install script next?'],
  ['es', 'Arreglé el analizador y ahora pasan todas las pruebas. ¿Quieres que limpie el script de instalación?'],
  ['fr', 'J’ai corrigé l’analyseur et tous les tests passent maintenant. Voulez-vous que je nettoie le script d’installation ?'],
  ['de', 'Ich habe den Parser repariert und jetzt laufen alle Tests durch. Soll ich als Nächstes das Installationsskript aufräumen?'],
  ['pt', 'Eu corrigi o analisador e agora todos os testes passam. Você quer que eu limpe o script de instalação?'],
  ['it', 'Ho corretto il parser e ora tutti i test passano. Vuoi che sistemi lo script di installazione?'],
  ['nl', 'Ik heb de parser gerepareerd en nu slagen alle tests. Zal ik het installatiescript opschonen?'],
  ['id', 'Saya sudah memperbaiki parser dan sekarang semua tes lulus. Apakah saya perlu merapikan skrip instalasi?'],
  ['tr', 'Ayrıştırıcıyı düzelttim ve artık tüm testler geçiyor. Bir sonraki adımda kurulum betiğini temizleyeyim mi?'],
  ['pl', 'Naprawiłem parser i teraz wszystkie testy przechodzą. Czy mam teraz uporządkować skrypt instalacyjny?'],
  ['vi', 'Tôi đã sửa trình phân tích và bây giờ tất cả các bài kiểm tra đều đạt. Bạn có muốn tôi dọn dẹp tập lệnh cài đặt không?'],
  ['ru', 'Я исправил парсер, и теперь все тесты проходят. Мне почистить скрипт установки?'],
  ['ar', 'لقد أصلحت المحلل والآن تنجح جميع الاختبارات. هل تريد أن أنظف سكربت التثبيت؟'],
  ['he', 'תיקנתי את המנתח ועכשיו כל הבדיקות עוברות. לנקות את סקריפט ההתקנה?'],
  ['hi', 'मैंने पार्सर ठीक कर दिया है और अब सभी टेस्ट पास हो रहे हैं। क्या मैं इंस्टॉल स्क्रिप्ट साफ़ कर दूँ?'],
  ['th', 'ฉันแก้ไขตัวแยกวิเคราะห์แล้ว และตอนนี้การทดสอบทั้งหมดผ่านแล้ว ให้ฉันจัดระเบียบสคริปต์ติดตั้งต่อไหม?'],
  ['el', 'Διόρθωσα τον αναλυτή και τώρα περνούν όλα τα τεστ. Να καθαρίσω το σενάριο εγκατάστασης;'],
]

for (const [code, text] of SAMPLES) {
  test(`detects ${code}`, async () => {
    expect(detect(text)).toBe(code)
  })
}

test('a Korean reply full of code, paths and English terms is still Korean', async () => {
  const text = [
    '`core/session_context.py`의 `_parse_claude_transcript`에서 race condition이 생겨서 lock을 추가했어요.',
    '```python\nwith open(path) as f:\n    for line in f:\n        yield json.loads(line)\n```',
    'https://github.com/logotekton/oh-english-again 에 push 할까요?',
  ].join('\n\n')
  expect(detect(text)).toBe('ko')
})

test('a Japanese reply with English identifiers is still Japanese', async () => {
  expect(detect('`install.sh` の `ln -sfn` を修正しました。CI の pipeline も確認済みです。')).toBe('ja')
})

test('an English reply quoting a short Korean phrase is still English', async () => {
  const text =
    'The button label is now "한국어로 보기" and it only appears under replies that are not in your language. Pressing it starts the call from a timer so the press returns at once.'
  expect(detect(text)).toBe('en')
})

test('an English reply that is mostly code is still English', async () => {
  const text =
    'I changed the toggle so that it does not wait for the model:\n\n```ts\nconst startInterpret = () => {\n  $.clock.after(0, () => { void interpret() })\n}\n```\n\nThe press now returns at once and the fold shows a loading line.'
  expect(detect(text)).toBe('en')
})

test('too little prose to tell gives no answer', async () => {
  expect(detect('OK')).toBe(null)
  expect(detect('`npm test` ✅')).toBe(null)
  expect(detect('```bash\nnpm install && npm test\n```')).toBe(null)
  expect(detect('네')).toBe(null)
})

test('a setting names the language by code, English name or native name', async () => {
  expect(resolveTarget('ko', '')).toEqual({ code: 'ko', name: 'Korean' })
  expect(resolveTarget('Korean', '')).toEqual({ code: 'ko', name: 'Korean' })
  expect(resolveTarget('한국어', '')).toEqual({ code: 'ko', name: 'Korean' })
  expect(resolveTarget('日本語', '')).toEqual({ code: 'ja', name: 'Japanese' })
  expect(resolveTarget('español', '')).toEqual({ code: 'es', name: 'Spanish' })
  expect(resolveTarget('Swahili', '')).toEqual({ code: null, name: 'Swahili' })
})

test('auto follows the detected language, and waits when there is none', async () => {
  expect(resolveTarget('auto', 'ja')).toEqual({ code: 'ja', name: 'Japanese' })
  expect(resolveTarget('', 'de')).toEqual({ code: 'de', name: 'German' })
  expect(resolveTarget('auto', '')).toBe(null)
})

test('buttons speak the reader’s language, or English with the language named', async () => {
  expect(uiText({ code: 'ko', name: 'Korean' }).show).toBe('한국어로 보기')
  expect(uiText({ code: 'ja', name: 'Japanese' }).show).toBe('日本語で見る')
  expect(uiText({ code: 'tr', name: 'Turkish' }).show).toBe('Türkçe')
  expect(uiText({ code: null, name: 'Swahili' }).show).toBe('Swahili')
})

// Prompts are what teach the reader's language, and they are short: each of
// these must be read as its own language.
const PROMPTS: [string, string][] = [
  ['ko', '이거 고쳐줘'],
  ['ko', '테스트 돌려봐'],
  ['ko', '영어로 하나 보내봐'],
  ['ja', 'これを直してください'],
  ['zh', '帮我修一下这个'],
  ['ko', '좋아 진행해'],
  ['en', 'fix this please'],
  ['en', 'can you run the tests?'],
  ['en', 'what does this function do?'],
  ['es', 'arregla esto por favor'],
  ['it', 'puoi sistemare questa funzione?'],
  ['es', '¿puedes ejecutar las pruebas?'],
  ['fr', 'peux-tu lancer les tests ?'],
  ['de', 'kannst du die Tests laufen lassen?'],
  ['pt', 'você pode rodar os testes?'],
  ['it', 'puoi eseguire i test?'],
  ['nl', 'kun je de tests draaien?'],
  ['tr', 'testleri çalıştırır mısın?'],
  ['pl', 'czy możesz uruchomić testy?'],
  ['ru', 'запусти тесты, пожалуйста'],
  ['vi', 'bạn chạy thử nghiệm được không?'],
]

for (const [code, prompt] of PROMPTS) {
  test(`a short ${code} prompt is read as ${code}: "${prompt}"`, async () => {
    expect(detect(prompt)).toBe(code)
  })
}
