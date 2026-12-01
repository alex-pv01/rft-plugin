// A note's text by its `##` sections, as the drawer edits it one section at a time, in place
// (docs/adr/0011): where each section is in the text, a section's text put back, a section found
// again in a newer text, the toolbar's edits, and the notes a `[[` being typed may name. Pure
// functions over strings; loaded by the page before app.js, and by the plugin's tests; it sets
// `globalThis.RftSections` and touches nothing else.
(function (root) {
  'use strict'

  const HEADING = /^##[ \t]+(.*?)[ \t]*#*[ \t]*$/
  const FENCE = /^[ \t]{0,3}(`{3,}|~{3,})/

  /**
   * The `##` sections of a note's body, in order: each { start, end, title }, from its heading
   * line to the next one's (the body's end for the last); `head`: where the text before the first
   * ends. A `##` line inside a fenced block is not a heading.
   */
  function split(body) {
    const sections = []
    let fence = null
    let at = 0
    for (const line of body.split('\n')) {
      const f = FENCE.exec(line)
      if (fence) { if (f && f[1][0] === fence[0] && f[1].length >= fence.length) fence = null }
      else if (f) fence = f[1]
      else {
        const h = HEADING.exec(line.replace(/\r$/, ''))
        if (h) {
          if (sections.length) sections[sections.length - 1].end = at
          sections.push({ start: at, end: body.length, title: h[1] })
        }
      }
      at += line.length + 1
    }
    return { head: sections.length ? sections[0].start : body.length, sections }
  }

  /** A section's text as it is edited: from its heading line, without the blank lines after it. */
  const textOf = (body, sec) => body.slice(sec.start, sec.end).replace(/\s+$/, '')

  /**
   * The body with `sec` (one of split's) replaced by `text`: its own lines, then one blank line
   * before what follows (none at the body's end, which ends with a newline). Every other byte
   * stays. The new body, and where the section now is in it.
   */
  function replace(body, sec, text) {
    const last = sec.end >= body.length
    const own = text.replace(/\r\n/g, '\n').replace(/\s+$/, '')
    const put = own + (last ? '\n' : '\n\n')
    const next = body.slice(0, sec.start) + put + body.slice(sec.end)
    return { body: next, start: sec.start, end: sec.start + put.length }
  }

  /** In `body`, the `nth` section titled `title` (counting from 0), or null. */
  function find(body, title, nth = 0) {
    return split(body).sections.filter(s => s.title === title)[nth] || null
  }

  /** Which of the sections titled like `sec` it is, counting from 0. */
  const nthOf = (body, sec) => split(body).sections.filter(s => s.title === sec.title && s.start < sec.start).length

  /** The selection `start`–`end` of `text` wrapped in `mark` (`**`, `==`), or unwrapped when it is wrapped already. */
  function wrap(text, start, end, mark) {
    const n = mark.length
    if (text.slice(start - n, start) === mark && text.slice(end, end + n) === mark) {
      return { text: text.slice(0, start - n) + text.slice(start, end) + text.slice(end + n), start: start - n, end: end - n }
    }
    return { text: text.slice(0, start) + mark + text.slice(start, end) + mark + text.slice(end), start: start + n, end: end + n }
  }

  /**
   * Each line the selection touches starts with `prefix` (`- `, `> `, `### `), or none does when
   * all did: the toolbar's list, quote and heading.
   */
  function linePrefix(text, start, end, prefix) {
    const from = text.lastIndexOf('\n', start - 1) + 1
    const nl = text.indexOf('\n', Math.max(end - (end > start && text[end - 1] === '\n' ? 1 : 0), start))
    const to = nl < 0 ? text.length : nl
    const lines = text.slice(from, to).split('\n')
    const all = lines.every(l => l.startsWith(prefix))
    const done = lines.map(l => (all ? l.slice(prefix.length) : l.startsWith(prefix) ? l : prefix + l))
    const changed = done.join('\n')
    const d0 = all ? -Math.min(prefix.length, start - from) : lines[0].startsWith(prefix) ? 0 : prefix.length
    return { text: text.slice(0, from) + changed + text.slice(to), start: Math.max(from, start + d0), end: end + changed.length - (to - from) }
  }

  /** The `[[` being typed before `caret`, on its line and not closed yet: { from (where `[[` is), query }, or null. */
  function linkQuery(text, caret) {
    const line = text.slice(text.lastIndexOf('\n', caret - 1) + 1, caret)
    const at = line.lastIndexOf('[[')
    if (at < 0) return null
    const query = line.slice(at + 2)
    if (query.includes(']') || query.includes('[') || query.length > 80) return null
    return { from: caret - line.length + at, query }
  }

  /**
   * The notes a query names, best first, at most `n`: its id first, then ids that start with it,
   * then titles that start with it, then titles that hold it, each in the tree's order. An empty
   * query: the first `n`. `nodes`: { id, title, name }.
   */
  function matches(nodes, query, n = 8) {
    const q = query.trim().toLowerCase()
    if (!q) return nodes.slice(0, n)
    const rank = x => {
      const id = x.id.toLowerCase(), title = (x.title || '').toLowerCase(), name = (x.name || '').toLowerCase()
      if (id === q) return 0
      if (id.startsWith(q)) return 1
      if (title.startsWith(q) || name.startsWith(q)) return 2
      if (title.includes(q) || name.includes(q)) return 3
      return -1
    }
    return nodes.map((x, i) => ({ x, i, r: rank(x) })).filter(m => m.r >= 0).sort((a, b) => a.r - b.r || a.i - b.i).slice(0, n).map(m => m.x)
  }

  root.RftSections = { split, textOf, replace, find, nthOf, wrap, linePrefix, linkQuery, matches }
})(typeof window !== 'undefined' ? window : globalThis)
