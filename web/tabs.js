// The drawer's tabs as pure functions: what is open in the drawer (notes, and concepts' artifacts
// as `concept:<id>`), on one side or two, which side is in front (the one with the drawer's tools,
// where the user works), and which tab each side shows. Side 0 is on the left. A second side is
// made on the left, so the note in front stays where it was. Loaded by the page before app.js, and
// by the plugin's tests; it sets `globalThis.RftTabs` and touches nothing else.
(function (root) {
  'use strict'

  /** How a click opens what it names: Alt on the other side, Ctrl/⌘ or the middle button in a new tab, else in the current tab. */
  function howOf(ev) {
    if (!ev) return 'here'
    if (ev.altKey) return 'side'
    if (ev.ctrlKey || ev.metaKey || ev.button === 1) return 'tab'
    return 'here'
  }

  /** Nothing open: one side, no tab, the drawer shut. */
  const empty = () => ({ sides: [{ tabs: [], at: 0 }], focus: 0, open: false })

  const clone = s => ({ sides: s.sides.map(x => ({ tabs: [...x.tabs], at: x.at })), focus: s.focus, open: s.open })

  /**
   * A state as it was stored, made whole: one or two sides of distinct, non-empty names, each
   * showing one of its tabs; a side with none goes; the front one of those left; open only when
   * something is.
   */
  function normal(x) {
    if (!x || typeof x !== 'object' || !Array.isArray(x.sides)) return empty()
    const sides = x.sides.slice(0, 2).map(s => {
      const tabs = []
      for (const t of s && Array.isArray(s.tabs) ? s.tabs : []) if (typeof t === 'string' && t && !tabs.includes(t)) tabs.push(t)
      const at = Number.isInteger(s && s.at) ? Math.min(Math.max(0, s.at), Math.max(0, tabs.length - 1)) : 0
      return { tabs, at }
    })
    const front = x.focus === 1 && sides.length === 2 ? 1 : 0
    const kept = sides.filter(s => s.tabs.length)
    if (!kept.length) return empty()
    const focus = kept.length === 2 ? front : 0
    return { sides: kept, focus, open: x.open === true }
  }

  /** The name a side shows (the front side's by default), or null. */
  const current = (s, side = s.focus) => (s.sides[side] && s.sides[side].tabs[s.sides[side].at]) || null
  /** The side that is not in front, or null with one side. */
  const other = s => (s.sides.length === 2 ? 1 - s.focus : null)

  /** In side `x`: the tab of `id`, else a new one at its end; shown. */
  function put(x, id) {
    const i = x.tabs.indexOf(id)
    if (i >= 0) x.at = i
    else { x.tabs.push(id); x.at = x.tabs.length - 1 }
  }

  /**
   * `id` opened as `how` says (howOf): `here` in the front side's current tab (or the tab it has
   * there already), `tab` in a new tab after the current one, `side` on the other side, made on
   * the left when there is none, the front side staying in front. Any of them opens the drawer.
   */
  function open(s, id, how = 'here') {
    if (how === 'side' && s.sides[s.focus].tabs.length) {
      const n = clone(s)
      n.open = true
      if (n.sides.length === 1) { n.sides.unshift({ tabs: [], at: 0 }); n.focus = 1 }
      put(n.sides[1 - n.focus], id)
      return n
    }
    return openIn(s, s.focus, id, how === 'tab' ? 'tab' : 'here')
  }

  /** `id` opened on side `side` (`here` in its current tab, `tab` in a new one), which side is in front staying as it was. */
  function openIn(s, side, id, how = 'here') {
    const n = clone(s)
    const f = n.sides[side]
    if (!f) return n
    n.open = true
    const i = f.tabs.indexOf(id)
    if (i >= 0) f.at = i
    else if (!f.tabs.length) { f.tabs = [id]; f.at = 0 }
    else if (how === 'tab') { f.tabs.splice(f.at + 1, 0, id); f.at += 1 }
    else f.tabs[f.at] = id
    return n
  }

  /** Side `side`, at its tab `i`, in front. */
  function activate(s, side, i) {
    const n = clone(s)
    if (!n.sides[side]) return n
    n.focus = side
    n.sides[side].at = Math.min(Math.max(0, i), Math.max(0, n.sides[side].tabs.length - 1))
    n.open = true
    return n
  }

  /** Takes tab `i` out of side `x`; the one after it (else before) is shown in its place. */
  function takeOut(x, i) {
    x.tabs.splice(i, 1)
    if (i < x.at || x.at >= x.tabs.length) x.at = Math.max(0, x.at - 1)
  }

  /** A side with no tab left goes (the other is then in front); the last one shuts the drawer. */
  function dropEmpty(n) {
    const i = n.sides.findIndex(x => !x.tabs.length)
    if (i < 0) return n
    if (n.sides.length === 2) { n.sides.splice(i, 1); n.focus = 0 }
    else n.open = false
    return n
  }

  /** Tab `i` of side `side` closed. */
  function close(s, side, i) {
    const n = clone(s)
    const x = n.sides[side]
    if (!x || i < 0 || i >= x.tabs.length) return n
    takeOut(x, i)
    return dropEmpty(n)
  }

  /**
   * Tab `i` of side `side` moved to the other side, made on the left when there is none, and shown
   * there; the side in front stays in front, unless it was left with nothing. A lone tab on a
   * lone side stays.
   */
  function move(s, side, i) {
    const n = clone(s)
    const from = n.sides[side]
    if (!from || i < 0 || i >= from.tabs.length) return n
    if (n.sides.length === 1 && from.tabs.length === 1) return n
    const id = from.tabs[i]
    let at = side
    if (n.sides.length === 1) { n.sides.unshift({ tabs: [], at: 0 }); n.focus += 1; at = 1 }
    takeOut(n.sides[at], i)
    put(n.sides[1 - at], id)
    return dropEmpty(n)
  }

  /** Every tab of `from` named `to` (a type change gives a note a new id); a side keeps one tab of a name. */
  function replace(s, from, to) {
    const n = clone(s)
    for (const x of n.sides) {
      const i = x.tabs.indexOf(from)
      if (i < 0) continue
      const there = x.tabs.indexOf(to)
      if (there >= 0) { if (x.at === i) x.at = there; takeOut(x, i) }
      else x.tabs[i] = to
    }
    return n
  }

  /**
   * The tabs that name what the tree no longer has (`has`) follow it where `successor` finds it
   * (a type change, made elsewhere), or stay, said to be gone.
   */
  function follow(s, has, successor) {
    let n = s
    for (const x of s.sides) {
      for (const id of x.tabs) {
        if (has(id)) continue
        const to = successor(id)
        if (to && to !== id) n = replace(n, id, to)
      }
    }
    return n
  }

  /** Everything open, each name once: the front side's tabs first. */
  function all(s) {
    const out = []
    for (const x of [s.sides[s.focus], ...s.sides.filter((_, i) => i !== s.focus)]) for (const t of x.tabs) if (!out.includes(t)) out.push(t)
    return out
  }

  root.RftTabs = { howOf, empty, normal, current, other, open, openIn, activate, close, move, replace, follow, all }
})(typeof window !== 'undefined' ? window : globalThis)
