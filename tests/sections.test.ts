// A note's text by its `##` sections (web/sections.js), as the drawer edits it one section at a
// time (docs/adr/0011): where each is, one put back with every other byte as it was, one found
// again in a newer text, the toolbar's edits, and the notes a `[[` names.

import { describe, expect, test } from 'claude-code/testing'

import '../web/sections.js'

type Sec = { start: number; end: number; title: string }
type Api = {
  split: (body: string) => { head: number; sections: Sec[] }
  textOf: (body: string, sec: Sec) => string
  replace: (body: string, sec: Sec, text: string) => { body: string; start: number; end: number }
  find: (body: string, title: string, nth?: number) => Sec | null
  nthOf: (body: string, sec: Sec) => number
  wrap: (text: string, start: number, end: number, mark: string) => { text: string; start: number; end: number }
  linePrefix: (text: string, start: number, end: number, prefix: string) => { text: string; start: number; end: number }
  linkQuery: (text: string, caret: number) => { from: number; query: string } | null
  matches: <T extends { id: string; title?: string; name?: string }>(nodes: T[], query: string, n?: number) => T[]
}

const S = (globalThis as unknown as { RftSections: Api }).RftSections
const NOTE = '\n# E07 · Sweep\n\n**Parent:** [[D02 X]]  \n**Status:** done\n\n## What\nMagnitudes 5 to 15.\n\n## Result\n\n```\n## not a heading\n```\n\n## Result\nA second one.\n\n## Children in the tree\n- [[E08 Y]]\n'

describe('a note by its sections', () => {
  test('the sections from their heading lines; a ## in a fenced block is none; the head is what comes before', () => {
    const { head, sections } = S.split(NOTE)
    expect(sections.map(s => s.title)).toEqual(['What', 'Result', 'Result', 'Children in the tree'])
    expect(NOTE.slice(0, head)).toBe('\n# E07 · Sweep\n\n**Parent:** [[D02 X]]  \n**Status:** done\n\n')
    expect(NOTE.slice(sections[0]!.start, sections[0]!.end)).toBe('## What\nMagnitudes 5 to 15.\n\n')
    expect(S.textOf(NOTE, sections[1]!)).toBe('## Result\n\n```\n## not a heading\n```')
    expect(sections[3]!.end).toBe(NOTE.length)
    expect(S.split('no heading at all\n')).toEqual({ head: 18, sections: [] })
    expect(S.split('## A ##\n~~~\n## B\n~~~\n## C\n').sections.map(s => s.title)).toEqual(['A', 'C'])
  })

  test('a section put back: its own lines, one blank line before the next, every other byte as it was', () => {
    const { sections } = S.split(NOTE)
    const r = S.replace(NOTE, sections[0]!, '## What\nMagnitudes 5 to 30.\n\n\n')
    expect(r.body).toBe(NOTE.replace('Magnitudes 5 to 15.', 'Magnitudes 5 to 30.'))
    expect(r.body.slice(r.start, r.end)).toBe('## What\nMagnitudes 5 to 30.\n\n')
    // the last one ends the text with one newline
    const last = S.replace(NOTE, sections[3]!, '## Children in the tree\n- [[E08 Y]]')
    expect(last.body).toBe(NOTE)
    // a heading typed inside makes two sections of one
    const two = S.replace(NOTE, sections[0]!, '## What\nMagnitudes.\n\n## Why\nBecause.')
    expect(S.split(two.body).sections.map(s => s.title)).toEqual(['What', 'Why', 'Result', 'Result', 'Children in the tree'])
    // Windows line endings typed in are the file's newlines
    expect(S.replace('## A\nx\n', S.split('## A\nx\n').sections[0]!, '## A\r\ny\r\n').body).toBe('## A\ny\n')
  })

  test('a section found again in a newer text: by its title, the nth of that title', () => {
    const newer = NOTE.replace('## What\n', '## Why\nAdded by Claude.\n\n## What\n')
    const second = S.find(newer, 'Result', 1)!
    expect(S.textOf(newer, second)).toBe('## Result\nA second one.')
    expect(S.find(newer, 'How')).toBe(null)
    const { sections } = S.split(NOTE)
    expect(sections.map(s => S.nthOf(NOTE, s))).toEqual([0, 0, 1, 0])
  })

  test('the toolbar: bold and highlight wrap the selection, or take the marks off', () => {
    expect(S.wrap('a big b', 2, 5, '**')).toEqual({ text: 'a **big** b', start: 4, end: 7 })
    expect(S.wrap('a **big** b', 4, 7, '**')).toEqual({ text: 'a big b', start: 2, end: 5 })
    expect(S.wrap('ab', 1, 1, '==')).toEqual({ text: 'a====b', start: 3, end: 3 })
  })

  test('the toolbar: list, quote and heading start each line the selection touches, or none when all did', () => {
    expect(S.linePrefix('a\nb\nc', 0, 3, '- ')).toEqual({ text: '- a\n- b\nc', start: 2, end: 7 })
    expect(S.linePrefix('- a\n- b\nc', 2, 7, '- ')).toEqual({ text: 'a\nb\nc', start: 0, end: 3 })
    expect(S.linePrefix('a\nb', 2, 2, '> ')).toEqual({ text: 'a\n> b', start: 4, end: 4 })
    // a selection that ends just after a newline leaves the next line alone
    expect(S.linePrefix('a\nb\n', 0, 2, '### ').text).toBe('### a\nb\n')
    // a line with the mark already keeps it while the others get it
    expect(S.linePrefix('- a\nb', 0, 5, '- ').text).toBe('- a\n- b')
  })

  test('the [[ being typed: from where, and what is typed after it; none once closed', () => {
    expect(S.linkQuery('see [[E0', 8)).toEqual({ from: 4, query: 'E0' })
    expect(S.linkQuery('see [[', 6)).toEqual({ from: 4, query: '' })
    expect(S.linkQuery('see [[E07 X]] and', 17)).toBe(null)
    expect(S.linkQuery('[[a\nb', 5)).toBe(null)
    expect(S.linkQuery('plain', 5)).toBe(null)
  })

  test('the notes a [[ names: the id, ids it starts, titles it starts, titles it is in', () => {
    const nodes = [
      { id: 'D02', title: 'Strong augmentation closes the gap', name: 'D02 Strong augmentation closes the gap' },
      { id: 'E07', title: 'RandAugment magnitude sweep', name: 'E07 RandAugment magnitude sweep' },
      { id: 'E04', title: 'Distance of augmented samples', name: 'E04 Distance of augmented samples' },
      { id: 'R01', title: 'Cubuk 2019 RandAugment', name: 'R01 Cubuk 2019 RandAugment' },
    ]
    expect(S.matches(nodes, 'e07').map(n => n.id)).toEqual(['E07'])
    expect(S.matches(nodes, 'E0').map(n => n.id)).toEqual(['E07', 'E04'])
    expect(S.matches(nodes, 'randaug').map(n => n.id)).toEqual(['E07', 'R01'])
    expect(S.matches(nodes, 'augment').map(n => n.id)).toEqual(['D02', 'E07', 'E04', 'R01'])
    expect(S.matches(nodes, '', 2).map(n => n.id)).toEqual(['D02', 'E07'])
    expect(S.matches(nodes, 'zzz')).toEqual([])
  })
})
