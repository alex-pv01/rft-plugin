// The drawer's tabs (web/tabs.js): what a click opens and where, one side or two, the side in
// front, closing and moving tabs, and tabs that follow a note whose id changed.

import { describe, expect, test } from 'claude-code/testing'

import '../web/tabs.js'

type Side = { tabs: string[]; at: number }
type State = { sides: Side[]; focus: number; open: boolean }
type Api = {
  howOf: (ev: Partial<{ altKey: boolean; ctrlKey: boolean; metaKey: boolean; button: number }> | null) => string
  empty: () => State
  normal: (x: unknown) => State
  current: (s: State, side?: number) => string | null
  other: (s: State) => number | null
  open: (s: State, id: string, how?: string) => State
  openIn: (s: State, side: number, id: string, how?: string) => State
  activate: (s: State, side: number, i: number) => State
  close: (s: State, side: number, i: number) => State
  move: (s: State, side: number, i: number) => State
  replace: (s: State, from: string, to: string) => State
  follow: (s: State, has: (id: string) => boolean, successor: (id: string) => string | null) => State
  all: (s: State) => string[]
}

const T = (globalThis as unknown as { RftTabs: Api }).RftTabs
const st = (focus: number, ...sides: [string[], number][]): State => ({ sides: sides.map(([tabs, at]) => ({ tabs, at })), focus, open: true })

describe('the drawer\'s tabs', () => {
  test('a click opens here, Ctrl/⌘ or the middle button in a new tab, Alt on the other side', () => {
    expect([T.howOf({}), T.howOf(null), T.howOf({ ctrlKey: true }), T.howOf({ metaKey: true }), T.howOf({ button: 1 }), T.howOf({ altKey: true }), T.howOf({ altKey: true, ctrlKey: true })])
      .toEqual(['here', 'here', 'tab', 'tab', 'tab', 'side', 'side'])
  })

  test('here: the current tab shows it, or the tab that has it already; the first opens the drawer', () => {
    const one = T.open(T.empty(), 'E07')
    expect(one).toEqual(st(0, [['E07'], 0]))
    expect(T.open(one, 'D02')).toEqual(st(0, [['D02'], 0]))
    expect(T.open(st(0, [['E07', 'D02', 'T01'], 2]), 'E07')).toEqual(st(0, [['E07', 'D02', 'T01'], 0]))
    expect(T.open(st(0, [['E07', 'D02'], 0]), 'T01')).toEqual(st(0, [['T01', 'D02'], 0]))
  })

  test('a new tab comes after the current one', () => {
    expect(T.open(st(0, [['E07', 'D02'], 0]), 'T01', 'tab')).toEqual(st(0, [['E07', 'T01', 'D02'], 1]))
    expect(T.open(st(0, [['E07', 'D02'], 0]), 'D02', 'tab')).toEqual(st(0, [['E07', 'D02'], 1]))
    expect(T.open(T.empty(), 'E07', 'tab')).toEqual(st(0, [['E07'], 0]))
  })

  test('the other side: made on the left, the side in front staying in front and where it was', () => {
    const split = T.open(st(0, [['D02'], 0]), 'E07', 'side')
    expect(split).toEqual(st(1, [['E07'], 0], [['D02'], 0]))
    expect(T.current(split)).toBe('D02')
    expect(T.other(split)).toBe(0)
    expect(T.open(split, 'T01', 'side')).toEqual(st(1, [['E07', 'T01'], 1], [['D02'], 0]))
    // the same note may be open on both sides
    expect(T.open(st(0, [['D02'], 0]), 'D02', 'side')).toEqual(st(1, [['D02'], 0], [['D02'], 0]))
    // nothing open yet: the one side
    expect(T.open(T.empty(), 'E07', 'side')).toEqual(st(0, [['E07'], 0]))
    expect(T.other(st(0, [['E07'], 0]))).toBe(null)
  })

  test('a link on the other side opens there, which side is in front staying as it was', () => {
    const split = st(1, [['E07'], 0], [['D02'], 0])
    expect(T.openIn(split, 0, 'T01')).toEqual(st(1, [['T01'], 0], [['D02'], 0]))
    expect(T.openIn(split, 0, 'T01', 'tab')).toEqual(st(1, [['E07', 'T01'], 1], [['D02'], 0]))
    expect(T.openIn(split, 5, 'T01')).toEqual(split)
  })

  test('a side brought to the front at one of its tabs', () => {
    expect(T.activate(st(1, [['E07', 'T01'], 0], [['D02'], 0]), 0, 1)).toEqual(st(0, [['E07', 'T01'], 1], [['D02'], 0]))
    expect(T.activate(st(1, [['E07'], 0], [['D02'], 0]), 0, 9)).toEqual(st(0, [['E07'], 0], [['D02'], 0]))
  })

  test('closing: the tab after takes the place of the one shown; an emptied side goes; the last tab shuts the drawer', () => {
    expect(T.close(st(0, [['A', 'B', 'C'], 1]), 0, 1)).toEqual(st(0, [['A', 'C'], 1]))
    expect(T.close(st(0, [['A', 'B', 'C'], 2]), 0, 2)).toEqual(st(0, [['A', 'B'], 1]))
    expect(T.close(st(0, [['A', 'B', 'C'], 2]), 0, 0)).toEqual(st(0, [['B', 'C'], 1]))
    expect(T.close(st(1, [['E07'], 0], [['D02'], 0]), 0, 0)).toEqual(st(0, [['D02'], 0]))
    expect(T.close(st(1, [['E07'], 0], [['D02'], 0]), 1, 0)).toEqual(st(0, [['E07'], 0]))
    expect(T.close(st(0, [['A'], 0]), 0, 0)).toEqual({ sides: [{ tabs: [], at: 0 }], focus: 0, open: false })
    expect(T.close(st(0, [['A'], 0]), 0, 5)).toEqual(st(0, [['A'], 0]))
  })

  test('a tab moved across: to a new side on the left, or to the other; an emptied side goes', () => {
    expect(T.move(st(0, [['D02', 'E07'], 0]), 0, 1)).toEqual(st(1, [['E07'], 0], [['D02'], 0]))
    expect(T.move(st(1, [['E07'], 0], [['D02', 'T01'], 1]), 1, 1)).toEqual(st(1, [['E07', 'T01'], 1], [['D02'], 0]))
    expect(T.move(st(1, [['E07'], 0], [['D02'], 0]), 0, 0)).toEqual(st(0, [['D02', 'E07'], 1]))
    // a lone tab has nowhere to go
    expect(T.move(st(0, [['D02'], 0]), 0, 0)).toEqual(st(0, [['D02'], 0]))
    // the other side has it already: shown there, one tab of it
    expect(T.move(st(1, [['E07'], 0], [['D02', 'E07'], 0]), 1, 1)).toEqual(st(1, [['E07'], 0], [['D02'], 0]))
  })

  test('a note that changed id is followed: renamed in every tab, one tab of a name per side', () => {
    expect(T.replace(st(1, [['D08', 'T01'], 0], [['D08'], 0]), 'D08', 'E08')).toEqual(st(1, [['E08', 'T01'], 0], [['E08'], 0]))
    expect(T.replace(st(0, [['E08', 'D08'], 1]), 'D08', 'E08')).toEqual(st(0, [['E08'], 0]))
    const has = (id: string) => id !== 'D08' && id !== 'D09'
    const followed = T.follow(st(0, [['D08', 'D09', 'T01'], 0]), has, id => (id === 'D08' ? 'E08' : null))
    expect(followed).toEqual(st(0, [['E08', 'D09', 'T01'], 0]))
  })

  test('as stored: made whole, whatever was kept', () => {
    expect(T.normal(null)).toEqual(T.empty())
    expect(T.normal({ sides: 'x' })).toEqual(T.empty())
    expect(T.normal({ sides: [{ tabs: ['A', 'A', 3, '', 'B'], at: 7 }], focus: 0, open: true })).toEqual(st(0, [['A', 'B'], 1]))
    expect(T.normal({ sides: [{ tabs: [] }, { tabs: ['B'], at: 0 }], focus: 1, open: true })).toEqual(st(0, [['B'], 0]))
    expect(T.normal({ sides: [{ tabs: ['A'] }, { tabs: ['B'] }, { tabs: ['C'] }], focus: 1, open: false })).toEqual({ ...st(1, [['A'], 0], [['B'], 0]), open: false })
    expect(T.normal({ sides: [{ tabs: [] }], open: true })).toEqual(T.empty())
  })

  test('everything open, each once, the front side first', () => {
    expect(T.all(st(1, [['E07', 'D02'], 0], [['D02', 'T01'], 0]))).toEqual(['D02', 'T01', 'E07'])
  })
})
