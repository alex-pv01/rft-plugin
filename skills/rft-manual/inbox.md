# The inbox

A part of the rft manual (the `rft-manual` skill is its core, with the index of the parts).

- **The inbox** is the list of what the user saved to read later and has not decided about:
  papers, articles, blog posts. It is outside the tree, in `Inbox.md` at the vault's top, beside
  the scratchpad. An **inbox item** is one link (a URL, an arXiv id or a DOI) with, when given, a
  line on why it was saved and a reading priority. It is not a note: no id, no parent.
- **`rft_inbox`** with no argument lists the items, the most urgent first; `rft_inbox {link, why,
  title}` saves one (`title` only when known, never a guess). A link already in the inbox,
  discarded, processed or a reference's **Source** is reported, not added. `rft_next` says in
  one line how many items wait.
- **Save to the inbox what nobody read yet**: what the user asks to keep for later, and (offer
  it) a source that turns up with no time to read it: a note is for a source that was read.
- **The reading priority** (urgent, high, medium or low) is the user's alone, not a note's
  priority: never set it (`rft_inbox` takes none; nor by editing the file) or carry it to a note.
- **The read mark** (`read 2026-11-24` on the item's line) is the user's alone too, set once they
  read the item: never set, change or remove it (the tool cannot; nor by editing the file).
- **A reading note** belongs to one item, in two parts: the user's (quotes from the item, as
  lines that start with `>`, and lines of their own) and an **impression**: yours, or one the
  tool says another agent of the user's wrote (yours replaces it). One file per item in
  `Reading notes/`. Reach it through `rft_inbox` alone: **never open, search or edit its file
  by other means**, and never edit the user's part. Until the user marks the item as read their
  part is closed to you, so that the two readings are two points of view.
- **Never process an item unasked.** The items wait for the user: do not open, summarise or
  turn them into notes because they are there, and say no more of the inbox than `rft_next`'s
  line unless asked.
- **The file** is the user's to edit in Obsidian: one list line per item, `- [Title](link) — why
  · high · added 2026-11-16`, and the processed items under `## Processed`. Add through
  `rft_inbox`, not by hand: it checks for duplicates.
- The user has `/rft-inbox` (prints it), `/rft-inbox <link> [reading priority] [why]` (saves a
  link), and the inbox's panel in the tree view. An item's row there opens its reading note,
  carries the read mark, and has one button: **Process** before the mark, **Discuss** after.

## Processing an item

The user asks to **process** an item (the row's Process, or in the chat): your own reading of
it, which ends at the brief. No outcome is picked here. One item at a time.

1. **Read the item itself, from the item alone**: the page or the paper at its link, with the
   tools you have, again even when it has a brief or is already an entry of a literature note.
   If it cannot be read (a paywall, a dead link, a login), say so and save nothing: never write
   from the title, the abstract of another version or what you remember. Offer to discard it,
   to leave it for later, or to read its PDF if the user gives its path in the vault.
2. **Save your impression**: `rft_inbox {link, impression}`, about one screen (at most 3000
   characters), five parts under these headings and in this order:
   `### Claims` (what it claims); `### How` (how it gets there); `### Key results` (with their
   numbers, and where they are in the item: table, figure, section); `### Bearing on` (the notes
   of the tree it bears on, by id: `rft_search`, `rft_map`); `### Left open`. It replaces an
   impression the reading note had.
3. **Save the brief**: `rft_inbox {link, brief}`, at most three lines: what it claims; which
   notes of the tree it touches, by id; the outcome you recommend and where (see below), and
   the notes its insights would go into.
4. **Give the brief in the chat and stop.** Write nothing to the tree. The user reads the item
   themselves and marks it as read when they are done; the discussion starts then.

Before the mark, `rft_inbox {link, reading: true}` gives your impression alone. Once the user
has marked the item as read the impression is **frozen**: a new one is refused.

## Discussing an item

The user marks an item as **read** (or presses Discuss on a read item): the discussion, which
ends with the outcome. One item at a time.

1. **Open the reading note**: `rft_inbox {link, reading: true}`: your impression and the user's
   part, seen for the first time (with no impression yet it is refused: save yours, then ask
   again). Your reading is always written before you see the user's.
2. **Say where the two readings differ**: what the user kept that you passed over, what you
   found that they did not note, what the two of you read differently.
3. **Recommend one outcome, and list the insights.** Not a note per paper: recommend a
   `literature entry` in a literature note of the tree, else in a new one on the item's topic
   (`Literature on <topic>`, under the note it bears on, its **Search** saying it started from
   the inbox) that later papers join; `reference` only if the user asks for a note of its own.
   Then list the item's **insights** (a definition, a method, a number) for other notes, each
   with its note and the line you would write, citing the note that holds the item. Wait: only
   the user picks, and accepts each insight. Write nothing to the tree until they do.
4. **Write what they picked**, with the user's part carried over:
   - the entry: `### <year> <first author> — <title>`, the link, at most four lines (claim, how,
     key number and where, bearing); each insight they accepted, in its note;
   - their **quotes** word for word, as quote lines (`>`), never paraphrased, merged or
     corrected: under the entry (in a reference note, under `## Quotes`), or with the insight
     they go with;
   - their **own lines** you may rephrase, but propose the wording in the chat first and write
     it only once they accept: into the entry (a reference's **Relevance**), or the direction.
5. **Close the item**: `rft_inbox {link, outcome, ...}`, `also` naming the insights' notes. It
   leaves the inbox for one line under `## Processed`, and its reading note is kept apart. A
   note that is missing or of another kind is refused, and so is a close while a quote of the
   user's is not word for word in the note that holds the item or one in `also`. If the user chose to leave quotes out, that close
   waits for them to confirm in the item's reading note: say so; never drop a quote yourself.

An item whose user's part is empty needs no mark: an outcome picked right after the brief is
written and closed. While their part holds something, one that writes to the tree waits for it. A `discard` asks nothing: the item is
kept (`## Discarded`, `Reading notes/Discarded/`), closed to you. Only the user brings it back
(`restore: true` if they ask); met again, it stays discarded.

| Outcome | What is written first | Closing call |
|---|---|---|
| `literature entry` | its entry in the **Papers** of a literature note (one it has is kept), the note made first if none fits | `outcome: "literature entry", note: "R07", also: ["T01"]` |
| `reference` | a reference note of the item (`rft_add_node`, `type: reference`, its link in **Source**), under the note it bears on | `outcome: "reference", note: "R15"` |
| `direction` | the item's entry (or reference), then the direction with that note among its `refs` | `outcome: "direction", note: "D12", cites: "R07"` |
| `discard` | nothing | `outcome: "discard", reason: "one line, in the user's terms"` |
| `later` | nothing: it stays, with its brief, its reading note and its read mark | none needed (`outcome: "later"` closes nothing) |

A note made from an item gets **no priority**: a reading priority is not a note's.
