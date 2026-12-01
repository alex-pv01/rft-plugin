// The reading note's view in the tree view (web/reading.js): what a quote is in the text, where a
// pasted one goes, and what selected lines become; and what an inbox item's row says of its
// reading (web/inbox.js): the sign, the mark, the wait, the button; and what the view says of a close
// that waits for the user.

import { describe, expect, test } from 'claude-code/testing'

import { quotesOf } from '../hooks/lib/reading.ts'
import '../web/reading.js'
import '../web/inbox.js'

type Edit = { from: number; to: number; insert: string; caret?: number; start?: number; end?: number }
type Api = {
  quote: (text: string) => string
  pasteQuote: (value: string, start: number, end: number, text: string) => Edit | null
  quoteLines: (value: string, start: number, end: number) => Edit | null
  quotes: (text: string) => number
  label: (item: { key: string; url?: string; title?: string }) => string
  closingSays: (c: object | null) => { text: string; left: string; can: boolean } | null
}
type Row = { mine: boolean; impression: boolean; closing: boolean; read: string; waiting: boolean; action: string }
const R = (globalThis as unknown as { RftReading: Api }).RftReading
const I = (globalThis as unknown as { RftInbox: { reading: (item: { key: string; read?: string }, notes?: object | null, waiting?: string[] | null) => Row } }).RftInbox

const done = (value: string, e: Edit) => value.slice(0, e.from) + e.insert + value.slice(e.to)

describe('the reading note in the tree view', () => {
  test('a quote: each line after "> ", a blank one as ">", the blank lines at its ends dropped', () => {
    expect(R.quote('one line')).toBe('> one line')
    expect(R.quote('\n\n  first  \r\nsecond\r\n\r\nthird\n\n')).toBe('>   first\n> second\n>\n> third')
    expect(R.quote('')).toBe('')
    expect(R.quote(' \n\t\n')).toBe('')
    // what the plugin reads back as one quote, with the same lines
    expect(quotesOf(R.quote('a\n\nb'))).toEqual([['a', '', 'b']])
  })

  test('a pasted quote stands as a paragraph of its own, and the caret ends on the line after it', () => {
    const paste = (value: string, at: number, text: string, end = at) => {
      const e = R.pasteQuote(value, at, end, text)!
      return [done(value, e), e.caret]
    }
    expect(paste('', 0, 'q')).toEqual(['> q\n\n', 5])
    expect(paste('mine', 4, 'q')).toEqual(['mine\n\n> q\n\n', 11])
    expect(paste('mine\n', 5, 'q')).toEqual(['mine\n\n> q\n\n', 11])
    expect(paste('mine\n\n', 6, 'q')).toEqual(['mine\n\n> q\n\n', 11])
    // in the middle: a blank line on each side, none added where one is
    expect(paste('above\n\nbelow', 7, 'q')).toEqual(['above\n\n> q\n\nbelow', 12])
    expect(paste('above\n\n\n\nbelow', 7, 'q')).toEqual(['above\n\n> q\n\nbelow', 12])
    expect(paste('above\nbelow', 5, 'q1\nq2')).toEqual(['above\n\n> q1\n> q2\n\nbelow', 18])
    // in place of what is selected
    expect(paste('keep DROP keep', 5, 'q', 9)).toEqual(['keep \n\n> q\n\n keep', 12])
    expect(R.pasteQuote('mine', 4, 4, '  \n')).toBeNull()
  })

  test('selected lines become a quote, whole lines, those that are one already left as they are', () => {
    const mark = (value: string, start: number, end: number) => {
      const e = R.quoteLines(value, start, end)!
      return [done(value, e), value.slice(0, e.start).length, e.end]
    }
    expect(mark('one\ntwo\nthree', 5, 6)).toEqual(['one\n> two\nthree', 4, 9])
    expect(mark('one\ntwo\nthree', 1, 9)).toEqual(['> one\n> two\n> three', 0, 19])
    expect(mark('one\n\n> two', 0, 10)).toEqual(['> one\n>\n> two', 0, 13])
    // a selection that ends at a line's start does not take the next line
    expect(mark('one\ntwo', 0, 4)).toEqual(['> one\ntwo', 0, 5])
    expect(R.quoteLines('one', 2, 2)).toBeNull()
  })

  test('the count of quotes, and what the view is headed', () => {
    expect(R.quotes('')).toBe(0)
    expect(R.quotes('> a\n> b\n\nmine\n  > c\n')).toBe(2)
    expect(R.label({ key: 'arxiv:2406.01234', title: 'Mixup at scale' })).toBe('Mixup at scale')
    expect(R.label({ key: 'arxiv:2406.01234' })).toBe('arXiv 2406.01234')
    expect(R.label({ key: 'https://example.org/blog/post', url: 'https://example.org/blog/post/#top' })).toBe('example.org/blog/post')
  })

  test('an item\'s row: the sign says what its note holds, the button reads Process before the read mark and Discuss after', () => {
    const item = { key: 'arxiv:2406.01234', read: '' }
    expect(I.reading(item, {}, [])).toEqual({ mine: false, impression: false, closing: false, read: '', waiting: false, action: 'process' })
    expect(I.reading(item, null, null)).toEqual({ mine: false, impression: false, closing: false, read: '', waiting: false, action: 'process' })
    expect(I.reading(item, { 'arxiv:2406.01234': { mine: true, impression: false } }, [])).toMatchObject({ mine: true, impression: false, action: 'process' })
    expect(I.reading(item, { 'arxiv:9999.99999': { mine: true, impression: true } }, [])).toMatchObject({ mine: false, impression: false })
    const read = { ...item, read: '2026-11-24' }
    expect(I.reading(read, { 'arxiv:2406.01234': { mine: true, impression: true } }, [])).toEqual({ mine: true, impression: true, closing: false, read: '2026-11-24', waiting: false, action: 'discuss' })
    // the discussion found no chat: the row says it waits; an item that is not read never waits
    expect(I.reading(read, {}, ['arxiv:2406.01234'])).toMatchObject({ waiting: true, action: 'discuss' })
    expect(I.reading(item, {}, ['arxiv:2406.01234'])).toMatchObject({ waiting: false, action: 'process' })
    // an item from a server of before the read mark
    expect(I.reading({ key: 'k' }, {}, [])).toMatchObject({ read: '', action: 'process' })
    // a close Claude asked for waits in the note: its sign says so
    expect(I.reading(read, { 'arxiv:2406.01234': { mine: true, impression: true, closing: true } }, [])).toMatchObject({ closing: true, action: 'discuss' })
  })

  test('a close that waits: what it is, the quotes it leaves out as they were written, and whether it can be confirmed', () => {
    const c = { outcome: '→ R02', date: '2026-12-01', holds: 'R02', quotes: 3, missing: [['left out'], ['two lines', '']], gone: [], ready: true }
    expect(R.closingSays(null)).toBeNull()
    expect(R.closingSays(c)).toEqual({
      text: "Claude's close waits for you: → R02. 2 of your 3 quotes are not in R02: they stay here, in the reading note kept with the item.",
      left: '> left out\n\n> two lines\n>', can: true,
    })
    expect(R.closingSays({ ...c, quotes: 1, missing: [['a']] })!.text).toBe("Claude's close waits for you: → R02. 1 of your 1 quote is not in R02: it stays here, in the reading note kept with the item.")
    // the quotes were put in meanwhile: nothing is left out
    expect(R.closingSays({ ...c, outcome: '→ D12, citing R02', missing: [] })).toEqual({ text: "Claude's close waits for you: → D12, citing R02. Your quotes are all in R02 now.", left: '', can: true })
    // a note it names is gone: said, and not to be confirmed
    expect(R.closingSays({ ...c, outcome: '→ D12, citing R02', missing: [], gone: ['D12'], ready: false })).toEqual({ text: 'Claude asked to close it → D12, citing R02, but D12 is no longer in the tree: ask Claude to close it again.', left: '', can: false })
    expect(R.closingSays({ ...c, outcome: '→ x', holds: '', missing: [], ready: false })!.text).toBe('Claude asked to close it → x, but it names no note of the tree: ask Claude to close it again.')
    // the quotes as the user wrote them read back as theirs
    expect(quotesOf(R.closingSays(c)!.left)).toEqual([['left out'], ['two lines']])
  })
})
