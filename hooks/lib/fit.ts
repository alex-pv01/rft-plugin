// Answers that stay within a limit, in a session that has one. What a tool answers is sent again
// with every later request of the conversation, so under a limit no answer may grow with the
// vault: a list's long lines are clipped first, then the list is cut, and a cut answer ends with
// what was left out and how to ask for it. What its reader needs whole (a reading note) is never
// cut for good: it comes in parts (inParts).
//
// The limit is the session's, not the plugin's: a session has none unless its environment names
// one (RFT_ANSWER_CHARS). A Claude Code agent the user set up is given the one of its entry
// (answer_chars, in Agents…: server/rft_agents.py). Claude, in a chat, has none.

/** The limit every session had until 2026-12-01: what a limit is measured against. */
export const ANSWER_LIMIT = 8000

/** rft_artifact's, under that limit: more, since it carries the text of the results a page is written from. */
export const ARTIFACT_LIMIT = 12000

/** The variable of the environment that gives a session its limit, in characters. */
export const LIMIT_ENV = 'RFT_ANSWER_CHARS'

/** The least a limit may be: under it an answer has no room for what it must say of a cut. */
export const MIN_LIMIT = 2000

let limit: number | null = null

/** A limit as the environment gives it: a whole number of characters, at least MIN_LIMIT; null (no limit) for anything else. */
export function limitFrom(value: string | undefined | null): number | null {
  const n = /^[0-9]{1,9}$/.test((value ?? '').trim()) ? Number(value) : NaN
  return Number.isInteger(n) && n >= MIN_LIMIT ? n : null
}

/** Sets this session's limit; null for none. */
export function setLimit(chars: number | null): void {
  limit = chars
}

/** The most characters a tool answers with in this session: Infinity when it has no limit. */
export const answerLimit = (): number => limit ?? Infinity

/** The most characters `tool` answers with in this session. */
export const limitOf = (tool: string): number => (limit === null ? Infinity : tool === 'rft_artifact' ? Math.round(limit * ARTIFACT_LIMIT / ANSWER_LIMIT) : limit)

/** The narrowest a list's line is clipped to: its mark, id and title still show. */
const MIN_WIDTH = 60

/** `s` in at most `max` characters, ending in … when it was cut. */
export const clip = (s: string, max: number): string => (s.length > max ? `${s.slice(0, Math.max(1, max - 1)).trimEnd()}…` : s)

export type Fitted = {
  lines: string[]
  /** The width the long lines were clipped to; null when every line shown is whole. */
  width: number | null
  /** How many lines at the end were left out. */
  left: number
}

/**
 * The lines of a list in at most `budget` characters: whole while they fit; else each clipped to
 * the widest width that makes them all fit, never under `min`; else as many of them, clipped to
 * `min`, as fit. The caller says what `width` and `left` mean for its reader.
 */
export function fitList(lines: string[], budget: number, min = MIN_WIDTH): Fitted {
  const size = (w: number) => lines.reduce((sum, l) => sum + Math.min(l.length, w) + 1, 0)
  if (size(Infinity) <= budget) return { lines, width: null, left: 0 }
  if (size(min) <= budget) {
    let lo = min
    let hi = Math.max(...lines.map(l => l.length))
    while (lo < hi) {
      const mid = Math.ceil((lo + hi) / 2)
      if (size(mid) <= budget) lo = mid
      else hi = mid - 1
    }
    return { lines: lines.map(l => clip(l, lo)), width: lo, left: 0 }
  }
  const out: string[] = []
  let used = 0
  for (const l of lines) {
    const c = clip(l, min)
    if (used + c.length + 1 > budget) break
    out.push(c)
    used += c.length + 1
  }
  return { lines: out, width: min, left: lines.length - out.length }
}

/** How to ask a tool for less, said under an answer of its that was cut. */
const NARROWER: Record<string, string> = {
  rft_map: 'rft_map with a concept gives one concept; rft_tree with root and depth, one branch; rft_search, one subject.',
  rft_tree: 'Give root and depth for one branch; rft_map is the shorter overview.',
  rft_next: 'Give a concept for its open work alone.',
  rft_search: 'Give a smaller limit, or narrow with type, status, concept or tag.',
  rft_graph: 'Ask for one of the notes named above.',
  rft_comments: 'Give a note id for its threads alone; the tree view shows a long thread whole.',
  rft_code: 'git log and git diff in the repo give the rest.',
  rft_jobs: 'Give a job id, and fewer lines of its log.',
  rft_validate: 'Fix what is listed, then call it again for the rest.',
  rft_artifact: 'Give notes (the ids of the results to read) or section (a heading of the page).',
}

/**
 * The net under every answer: one over `limit` stops at the last whole line that fits and says
 * how much was left out and how to ask for it. The tools whose answers grow with the vault fit
 * theirs first (fitList), so this cuts only what they did not foresee.
 */
export function ceiling(tool: string, text: string, limit = limitOf(tool)): string {
  if (text.length <= limit) return text
  const how = NARROWER[tool] ?? 'Ask for less: one concept, one note, or a smaller limit.'
  const room = Math.max(0, limit - how.length - 120)
  let at = text.lastIndexOf('\n', room)
  // one line longer than the room: cut inside it
  if (at < room / 2) at = room
  const rest = text.slice(at).trim()
  return `${text.slice(0, at).trimEnd()}\n… cut here, at this answer's limit of ${limit} characters: ${rest.split('\n').length} more line(s), ${rest.length} characters. ${how}`
}

/** A text given in parts: what it is called, the call that goes on from a character, and what its reader does once it has it all. */
export type Parts = { what: string; ask: (from: number) => string; mind: string }

/** The least of a text one part gives: with less room, nothing of it is given and the answer says how to ask for it alone. */
const MIN_PART = 400
const IN_PARAGRAPH = ', in the middle of a paragraph (its next line is the first of what follows)'
const IN_LINE = ', in the middle of a line (what follows starts with the rest of that line)'
const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

/**
 * A text its reader needs whole, in as many answers as it takes: `ceiling` would cut it for good.
 * From character `from`, what fits in `room` characters, ending with the call that gives what
 * follows. It stops at a blank line when one is in the second half of the room, so that a quote
 * stays whole; else at the end of a line; inside a line only when one line is longer than a part.
 * A text that fits whole from its start is given as it is.
 */
export function inParts(text: string, from: number, room: number, { what, ask, mind }: Parts): string {
  const n = text.length
  if (from <= 0 && n <= room) return text
  if (from >= n) return `${cap(what)} has ${n} characters, so nothing of it starts at ${from}. ${ask(0)} gives it from its start.`
  const start = Math.max(0, from)
  const head = start ? `${cap(what)}, from character ${start} of ${n}, where the answer before stopped:\n\n` : ''
  const end = start ? `\n\n(The end of ${what}.)` : ''
  if (head.length + n - start + end.length <= room) return `${head}${text.slice(start)}${end}`
  const more = (at: number, where: string) => `\n\n… ${what} goes on: this answer stops at character ${at} of its ${n}${where}. ${ask(at)} gives what follows. ${mind}`
  const budget = room - head.length - more(n, IN_PARAGRAPH).length
  if (budget < MIN_PART) return `${cap(what)} does not fit in this answer beside the rest: ${ask(start)} gives it.`
  const stop = start + budget
  let at = text.lastIndexOf('\n\n', stop)
  let where = ''
  if (at < start + budget / 2) {
    at = text.lastIndexOf('\n', stop)
    where = IN_PARAGRAPH
  }
  if (at <= start) {
    // never between the two halves of one character
    at = /[\uDC00-\uDFFF]/.test(text[stop] ?? '') ? stop - 1 : stop
    where = IN_LINE
  }
  let next = at
  while (text[next] === '\n') next++
  return `${head}${text.slice(start, at).trimEnd()}${more(next, where)}`
}
