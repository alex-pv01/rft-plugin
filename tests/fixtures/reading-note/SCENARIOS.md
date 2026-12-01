# Reading notes: the five cases, step by step

Written from tests/fixtures/reading-note/scenarios.json by to_ts.py: edit that file, not this one.

Claude proposed these cases; the user tried the feature and read A, B and C on 2026-11-24 and asked for no change.
Case C was written again on 2026-11-27, when a discard came to keep the item and its reading note
(docs/adr/0007): it was "a discard after quoting asks first". The user has not read the new C yet.
Case D, and steps A9 and A11, were written on 2026-12-01, when a close refused for quotes came to wait for
the user and a close came to keep the reading note (docs/adr/0009). The user has not read them yet.
Case E was written on 2026-12-01, when a paper came to go into a literature note first and its insights into
other notes, named in the close (docs/adr/0010). The user agreed to its cases in the chat, not yet to this text.

Each step says who acts and what happens, the call it is tested with, what the answer must say, and the
files it changes, as they are after it. `{today}` is the day the test runs. A step of the user's is run
against the page's server (tests/test_server.py), a step of Claude's against the plugin's tool
(tests/reading.test.ts); each starts from the files the step before it left. A "given" step is not
run: it is what the user or Claude did outside the two (saving the link, writing a note of the tree).

## A. The user quotes on the phone, Process later (blind), marks as read, the discussion, a reference under a direction

### A0. Given

A week ago the user saved the paper from the phone. The item has no reading note.


`Inbox.md`

```markdown
# Inbox

- [Mixup at scale](https://arxiv.org/abs/2406.01234) — maybe relevant to D01 · high · added 2026-11-16
```

### A1. The user, on the page

Opens the item's reading note on the phone and writes a quote and a line of their own. The box saves itself: the file is made.

- Asked: `PUT /api/reading` `{"key": "arxiv:2406.01234", "text": "> The gain vanishes below 1k images (Sec. 4.2)\n\nSame subset sizes as E02?", "version": "@read"}`
- Answered: 200
- Files: only these change

`Reading notes/arxiv-2406.01234.md`

```markdown
# Mixup at scale
<https://arxiv.org/abs/2406.01234>

## My reading

> The gain vanishes below 1k images (Sec. 4.2)

Same subset sizes as E02?
```

### A2. Claude, with `rft_inbox`

The user presses Process. If Claude asks for the reading note, the user's part is not given, whatever it holds.

- Asked: `rft_inbox {"link": "https://arxiv.org/abs/2406.01234", "reading": true}`
- The answer says: "No impression of Mixup at scale"
- The answer says: "The user's part of its reading note is closed to you"
- The answer never says: "gain vanishes"
- The answer never says: "subset sizes"
- Files: none changes

### A3. Claude, with `rft_inbox`

Claude reads the paper itself and saves its impression, then its brief. It says the brief in the chat and stops: no outcome is asked for.

- Asked: `rft_inbox {"link": "https://arxiv.org/abs/2406.01234", "impression": "### Claims\n\nMixup still improves top-1 accuracy at ViT-H sca…", "brief": "claims mixup still helps at ViT-H scale, most at 10% of the …"}`
- The answer says: "Impression saved on Mixup at scale"
- The answer says: "The user's part of the reading note stays closed until they mark the item as read."
- The answer says: "Brief saved on Mixup at scale"
- The answer never says: "gain vanishes"
- Files: only these change

`Inbox.md`

```markdown
# Inbox

- [Mixup at scale](https://arxiv.org/abs/2406.01234) — maybe relevant to D01 · high · added 2026-11-16
  - briefed {today}: claims mixup still helps at ViT-H scale, most at 10% of the labels
  - touches D01, E02
  - recommends: reference under D01
```

`Reading notes/arxiv-2406.01234.md`

```markdown
# Mixup at scale
<https://arxiv.org/abs/2406.01234>

## My reading

> The gain vanishes below 1k images (Sec. 4.2)

Same subset sizes as E02?

## Claude's impression ({today})

### Claims

Mixup still improves top-1 accuracy at ViT-H scale, and the gain grows as labelled data shrinks down to 10% of ImageNet.

### How

ViT-B/L/H trained on ImageNet subsets of 1%, 10% and 100%, with and without mixup, three seeds each.

### Key results

- +1.2 top-1 for ViT-H at 10% of the data (Table 3)
- no gain at 1% (Fig. 4)

### Bearing on

D01: the same question at larger scale. E02 uses the 10% subset.

### Left open

Whether the 1% result is the model or the schedule: only one schedule was tried.
```

### A4. The user, on the page

Reads on and adds a second quote, after Claude's impression was saved. No conflict: the impression is not the user's part and stays as it is.

- Asked: `PUT /api/reading` `{"key": "arxiv:2406.01234", "text": "> The gain vanishes below 1k images (Sec. 4.2)\n\nSame subset sizes as E02?\n\n> We find mixup complementary to RandAugment at every scale (Table 3)", "version": "@read"}`
- Answered: 200
- Files: only these change

`Reading notes/arxiv-2406.01234.md`

```markdown
# Mixup at scale
<https://arxiv.org/abs/2406.01234>

## My reading

> The gain vanishes below 1k images (Sec. 4.2)

Same subset sizes as E02?

> We find mixup complementary to RandAugment at every scale (Table 3)

## Claude's impression ({today})

### Claims

Mixup still improves top-1 accuracy at ViT-H scale, and the gain grows as labelled data shrinks down to 10% of ImageNet.

### How

ViT-B/L/H trained on ImageNet subsets of 1%, 10% and 100%, with and without mixup, three seeds each.

### Key results

- +1.2 top-1 for ViT-H at 10% of the data (Table 3)
- no gain at 1% (Fig. 4)

### Bearing on

D01: the same question at larger scale. E02 uses the 10% subset.

### Left open

Whether the 1% result is the model or the schedule: only one schedule was tried.
```

### A5. The user, on the page

Marks the item as read, with a chat connected. The mark is saved on the item's line and the discussion is asked of the chat.

- Asked: `POST /api/inbox` `{"key": "arxiv:2406.01234", "action": "read", "read": true}`, a chat connected
- Answered: 200, with `{"asked": true, "waiting": []}`
- Files: only these change

`Inbox.md`

```markdown
# Inbox

- [Mixup at scale](https://arxiv.org/abs/2406.01234) — maybe relevant to D01 · high · added 2026-11-16 · read {today}
  - briefed {today}: claims mixup still helps at ViT-H scale, most at 10% of the labels
  - touches D01, E02
  - recommends: reference under D01
```

### A6. Claude, with `rft_inbox`

The discussion: Claude opens the reading note and is given the user's part for the first time, word for word, beside its own impression.

- Asked: `rft_inbox {"link": "https://arxiv.org/abs/2406.01234", "reading": true}`
- The answer says: "Your impression of Mixup at scale"
- The answer says: "### Key results"
- The answer says: "The user's part, marked as read {today}"
- The answer says: "> The gain vanishes below 1k images (Sec. 4.2)\n\nSame subset sizes as E02?\n\n> We find mixup complementary to RandAugment at every scale (Table 3)"
- Files: none changes

### A7. Claude, with `rft_inbox`

A new impression now would be written after seeing the user's part: refused. The impression is frozen.

- Asked: `rft_inbox {"link": "https://arxiv.org/abs/2406.01234", "impression": "### Claims\n\nMixup helps at every model scale tried, most at …"}`
- The answer says: "Impression not saved"
- The answer says: "is frozen from then on"
- Files: none changes

### A8. Given

The user picks: reference, under D01. Claude writes the reference note R02, but paraphrases the second quote.


`references/R02 Mixup at scale.md`

```markdown
---
id: R02
type: reference
status: done
date: 2026-11-24
parent: "[[D01 A better variant]]"
children: []
tags: [demo, reference, done]
---

# R02 · Mixup at scale

**Parent:** [[D01 A better variant]]
**Status:** done · **Date:** 2026-11-24

## Source
Doe et al. 2024, Mixup at scale. https://arxiv.org/abs/2406.01234

## Summary
Mixup still helps at ViT-H scale, most at 10% of the labels; no gain at 1%.

## Quotes

> The gain vanishes below 1k images (Sec. 4.2)

> Mixup is found to complement RandAugment at all scales (Table 3)

## Relevance
Same subset sizes as E02?

## Children in the tree
```

### A9. Claude, with `rft_inbox`

Claude closes the item: refused, because a quote of the user's is not in R02 word for word. The close waits in the reading note's head all the same, for the user to confirm should they have left the quote out on purpose; here they did not, and Claude puts it in.

- Asked: `rft_inbox {"link": "https://arxiv.org/abs/2406.01234", "outcome": "reference", "note": "R02"}`
- The answer says: "Not closed: 1 of the user's 2 quotes is not in R02 word for word, as quote lines (>)."
- The answer says: "> We find mixup complementary to RandAugment at every scale (Table 3)"
- The answer says: "this close (→ R02) now waits for them in the item's reading note, where they confirm it themselves in the tree view."
- Files: only these change

`Reading notes/arxiv-2406.01234.md`

```markdown
# Mixup at scale
<https://arxiv.org/abs/2406.01234>
Close to confirm: → R02 (asked {today})

## My reading

> The gain vanishes below 1k images (Sec. 4.2)

Same subset sizes as E02?

> We find mixup complementary to RandAugment at every scale (Table 3)

## Claude's impression ({today})

### Claims

Mixup still improves top-1 accuracy at ViT-H scale, and the gain grows as labelled data shrinks down to 10% of ImageNet.

### How

ViT-B/L/H trained on ImageNet subsets of 1%, 10% and 100%, with and without mixup, three seeds each.

### Key results

- +1.2 top-1 for ViT-H at 10% of the data (Table 3)
- no gain at 1% (Fig. 4)

### Bearing on

D01: the same question at larger scale. E02 uses the 10% subset.

### Left open

Whether the 1% result is the model or the schedule: only one schedule was tried.
```

### A10. Given

Claude puts the quote in as the user wrote it. The user's own line was rephrased by Claude, proposed in the chat and accepted by the user.


`references/R02 Mixup at scale.md`

```markdown
---
id: R02
type: reference
status: done
date: 2026-11-24
parent: "[[D01 A better variant]]"
children: []
tags: [demo, reference, done]
---

# R02 · Mixup at scale

**Parent:** [[D01 A better variant]]
**Status:** done · **Date:** 2026-11-24

## Source
Doe et al. 2024, Mixup at scale. https://arxiv.org/abs/2406.01234

## Summary
Mixup still helps at ViT-H scale, most at 10% of the labels; no gain at 1%.

## Quotes

> The gain vanishes below 1k images (Sec. 4.2)

> We find mixup complementary to RandAugment at every scale (Table 3)

## Relevance
E02 uses the same 10% subset, so its numbers can be set beside Table 3; the 1k-image regime, where the paper finds no gain, is ours.

## Children in the tree
```

### A11. Claude, with `rft_inbox`

Claude closes the item. It leaves the inbox for one line under Processed, and its reading note is kept apart from it, in Processed/, without the close that waited: the user's quotes are in R02.

- Asked: `rft_inbox {"link": "https://arxiv.org/abs/2406.01234", "outcome": "reference", "note": "R02"}`
- The answer says: "Closed: Mixup at scale (https://arxiv.org/abs/2406.01234) → R02."
- The answer says: "Its reading note is kept, apart from the inbox (Reading notes/Processed/arxiv-2406.01234.md): the user's quotes are in R02."
- Files: only these change

`Inbox.md`

```markdown
# Inbox

## Processed

- {today} [Mixup at scale](https://arxiv.org/abs/2406.01234) → R02
```

`Reading notes/arxiv-2406.01234.md`: no longer there

`Reading notes/Processed/arxiv-2406.01234.md`

```markdown
# Mixup at scale
<https://arxiv.org/abs/2406.01234>

## My reading

> The gain vanishes below 1k images (Sec. 4.2)

Same subset sizes as E02?

> We find mixup complementary to RandAugment at every scale (Table 3)

## Claude's impression ({today})

### Claims

Mixup still improves top-1 accuracy at ViT-H scale, and the gain grows as labelled data shrinks down to 10% of ImageNet.

### How

ViT-B/L/H trained on ImageNet subsets of 1%, 10% and 100%, with and without mixup, three seeds each.

### Key results

- +1.2 top-1 for ViT-H at 10% of the data (Table 3)
- no gain at 1% (Fig. 4)

### Bearing on

D01: the same question at larger scale. E02 uses the 10% subset.

### Left open

Whether the 1% result is the model or the schedule: only one schedule was tried.
```

## B. Process with no reading note, then later

### B0. Given

The item is in the inbox. The user has not opened its reading note: there is no file.


`Inbox.md`

```markdown
# Inbox

- [Mixup at scale](https://arxiv.org/abs/2406.01234) — maybe relevant to D01 · high · added 2026-11-16
- https://example.org/blog/post — from Bea
```

### B1. Claude, with `rft_inbox`

The user presses Process. Claude reads the paper and saves its impression and its brief: the reading note is made, with the user's part empty.

- Asked: `rft_inbox {"link": "https://arxiv.org/abs/2406.01234", "impression": "### Claims\n\nMixup still improves top-1 accuracy at ViT-H sca…", "brief": "claims mixup still helps at ViT-H scale, most at 10% of the …"}`
- The answer says: "Impression saved on Mixup at scale"
- The answer says: "Brief saved on Mixup at scale"
- Files: only these change

`Inbox.md`

```markdown
# Inbox

- [Mixup at scale](https://arxiv.org/abs/2406.01234) — maybe relevant to D01 · high · added 2026-11-16
  - briefed {today}: claims mixup still helps at ViT-H scale, most at 10% of the labels
  - touches D01, E02
  - recommends: reference under D01
- https://example.org/blog/post — from Bea
```

`Reading notes/arxiv-2406.01234.md`

```markdown
# Mixup at scale
<https://arxiv.org/abs/2406.01234>

## My reading

## Claude's impression ({today})

### Claims

Mixup still improves top-1 accuracy at ViT-H scale, and the gain grows as labelled data shrinks down to 10% of ImageNet.

### How

ViT-B/L/H trained on ImageNet subsets of 1%, 10% and 100%, with and without mixup, three seeds each.

### Key results

- +1.2 top-1 for ViT-H at 10% of the data (Table 3)
- no gain at 1% (Fig. 4)

### Bearing on

D01: the same question at larger scale. E02 uses the 10% subset.

### Left open

Whether the 1% result is the model or the schedule: only one schedule was tried.
```

### B2. Claude, with `rft_inbox`

The user presses Process again, before any read mark: the impression is rewritten, from the paper alone.

- Asked: `rft_inbox {"link": "https://arxiv.org/abs/2406.01234", "impression": "### Claims\n\nMixup helps at every model scale tried, most at …"}`
- The answer says: "Impression saved on Mixup at scale"
- The answer says: "in place of the one of {today}"
- Files: only these change

`Reading notes/arxiv-2406.01234.md`

```markdown
# Mixup at scale
<https://arxiv.org/abs/2406.01234>

## My reading

## Claude's impression ({today})

### Claims

Mixup helps at every model scale tried, most at 10% of the labels; at 1% it does not help.

### How

ViT-B/L/H trained on ImageNet subsets of 1%, 10% and 100%, with and without mixup, three seeds each.

### Key results

- +1.2 top-1 for ViT-H at 10% of the data (Table 3)
- no gain at 1% (Fig. 4)

### Bearing on

D01: the same question at larger scale. E02 uses the 10% subset.

### Left open

Whether the 1% result is the model or the schedule: only one schedule was tried.
```

### B3. Claude, with `rft_inbox`

The user says: later. Nothing is closed and nothing is removed.

- Asked: `rft_inbox {"link": "https://arxiv.org/abs/2406.01234", "outcome": "later"}`
- The answer says: "Left in the inbox for later: Mixup at scale"
- The answer says: "Nothing closed."
- Files: none changes

### B4. The user, on the page

Days later, on the phone with no chat connected, the user marks the item as read. The mark is saved; the row says "waiting for chat connection"; nothing is queued.

- Asked: `POST /api/inbox` `{"key": "arxiv:2406.01234", "action": "read", "read": true}`, no chat connected
- Answered: 200, with `{"asked": false, "waiting": ["arxiv:2406.01234"]}`
- Files: only these change

`Inbox.md`

```markdown
# Inbox

- [Mixup at scale](https://arxiv.org/abs/2406.01234) — maybe relevant to D01 · high · added 2026-11-16 · read {today}
  - briefed {today}: claims mixup still helps at ViT-H scale, most at 10% of the labels
  - touches D01, E02
  - recommends: reference under D01
- https://example.org/blog/post — from Bea
```

### B5. The user, on the page

At the desk, with a chat connected, the user presses Discuss: the discussion is asked of the chat.

- Asked: `POST /api/inbox` `{"key": "arxiv:2406.01234", "action": "discuss"}`, a chat connected
- Answered: 200, with `{"asked": true}`
- Files: none changes

### B6. Claude, with `rft_inbox`

In the discussion the user says: later, again. The item, its reading note and its read mark all stay.

- Asked: `rft_inbox {"link": "https://arxiv.org/abs/2406.01234", "outcome": "later"}`
- The answer says: "Left in the inbox for later: Mixup at scale"
- Files: none changes

## C. A discard after quoting keeps the note

### C0. Given

The user has quoted from the paper; the item is not marked as read and has no impression.


`Inbox.md`

```markdown
# Inbox

- [Mixup at scale](https://arxiv.org/abs/2406.01234) — maybe relevant to D01 · high · added 2026-11-16
- https://example.org/blog/post — from Bea
```

`Reading notes/arxiv-2406.01234.md`

```markdown
# Mixup at scale
<https://arxiv.org/abs/2406.01234>

## My reading

> The gain vanishes below 1k images (Sec. 4.2)

Same subset sizes as E02?
```

### C1. The user, on the page

Taps ✕ on the item in the panel, and again to confirm. Nothing more is asked: the item leaves the inbox for the discarded ones, kept whole, and its reading note is kept with it, as it is.

- Asked: `POST /api/inbox` `{"key": "arxiv:2406.01234", "action": "discard"}`
- Answered: 200
- Files: only these change

`Inbox.md`

```markdown
# Inbox

- https://example.org/blog/post — from Bea

## Discarded

- [Mixup at scale](https://arxiv.org/abs/2406.01234) — maybe relevant to D01 · high · added 2026-11-16
  - discarded {today}
```

`Reading notes/arxiv-2406.01234.md`: no longer there

`Reading notes/Discarded/arxiv-2406.01234.md`

```markdown
# Mixup at scale
<https://arxiv.org/abs/2406.01234>

## My reading

> The gain vanishes below 1k images (Sec. 4.2)

Same subset sizes as E02?
```

### C2. Claude, with `rft_inbox`

Later a literature search meets the paper again and saves it. It is said to be discarded and nothing is added: only the user brings it back.

- Asked: `rft_inbox {"link": "https://arxiv.org/abs/2406.01234", "why": "from the literature search on mixup, not read"}`
- The answer says: "Discarded on {today}: Mixup at scale (https://arxiv.org/abs/2406.01234). Nothing added."
- The answer says: "only the user brings it back"
- The answer never says: "gain vanishes"
- Files: none changes

### C3. Claude, with `rft_inbox`

Claude asks for its reading note: refused. No tool gives what a discarded item's note holds.

- Asked: `rft_inbox {"link": "https://arxiv.org/abs/2406.01234", "reading": true}`
- The answer says: "Not in the inbox any more: Mixup at scale"
- The answer says: "was discarded on {today}"
- The answer never says: "gain vanishes"
- Files: none changes

### C4. The user, on the page

Pastes the link in the panel again: the item comes back as it was, at the end of the list, and its reading note with it.

- Asked: `POST /api/inbox` `{"link": "https://arxiv.org/abs/2406.01234"}`
- Answered: 200, with `{"restored": {"discarded": "{today}", "reason": ""}}`
- Files: only these change

`Inbox.md`

```markdown
# Inbox

- https://example.org/blog/post — from Bea
- [Mixup at scale](https://arxiv.org/abs/2406.01234) — maybe relevant to D01 · high · added 2026-11-16

## Discarded
```

`Reading notes/arxiv-2406.01234.md`

```markdown
# Mixup at scale
<https://arxiv.org/abs/2406.01234>

## My reading

> The gain vanishes below 1k images (Sec. 4.2)

Same subset sizes as E02?
```

`Reading notes/Discarded/arxiv-2406.01234.md`: no longer there

### C5. Claude, with `rft_inbox`

Or, from the start, in the chat: the user says to discard it. Claude closes with discard and its reason, and nothing is asked: the item is kept whole with the day and the reason, and its reading note with it.

- Asked: `rft_inbox {"link": "https://arxiv.org/abs/2406.01234", "outcome": "discard", "reason": "superseded by R01"}`
- The answer says: "Discarded: Mixup at scale (https://arxiv.org/abs/2406.01234) — superseded by R01."
- The answer says: "Its reading note is kept with it (Reading notes/Discarded/arxiv-2406.01234.md), with what the user wrote in it."
- The answer never says: "gain vanishes"
- Files: only these change

`Inbox.md`

```markdown
# Inbox

- https://example.org/blog/post — from Bea

## Discarded

- [Mixup at scale](https://arxiv.org/abs/2406.01234) — maybe relevant to D01 · high · added 2026-11-16
  - discarded {today}: superseded by R01
```

`Reading notes/arxiv-2406.01234.md`: no longer there

`Reading notes/Discarded/arxiv-2406.01234.md`

```markdown
# Mixup at scale
<https://arxiv.org/abs/2406.01234>

## My reading

> The gain vanishes below 1k images (Sec. 4.2)

Same subset sizes as E02?
```

### C6. Claude, with `rft_inbox`

The user asks for it back. Claude brings it back, saying so with restore: the item returns as it was, and its reading note with it, still closed to Claude since the item is not marked as read.

- Asked: `rft_inbox {"link": "https://arxiv.org/abs/2406.01234", "restore": true}`
- The answer says: "Brought back into the inbox: Mixup at scale (https://arxiv.org/abs/2406.01234), as it was when it was discarded on {today}"
- The answer says: "its reading note (Reading notes/arxiv-2406.01234.md)"
- The answer never says: "gain vanishes"
- Files: only these change

`Inbox.md`

```markdown
# Inbox

- https://example.org/blog/post — from Bea
- [Mixup at scale](https://arxiv.org/abs/2406.01234) — maybe relevant to D01 · high · added 2026-11-16

## Discarded
```

`Reading notes/arxiv-2406.01234.md`

```markdown
# Mixup at scale
<https://arxiv.org/abs/2406.01234>

## My reading

> The gain vanishes below 1k images (Sec. 4.2)

Same subset sizes as E02?
```

`Reading notes/Discarded/arxiv-2406.01234.md`: no longer there

## D. A quote left out after the discussion: Claude's close is refused and waits, the user confirms it on the page

### D0. Given

The user read the paper, quoted it twice and marked it as read; Claude's impression was saved before that.


`Inbox.md`

```markdown
# Inbox

- [Mixup at scale](https://arxiv.org/abs/2406.01234) — maybe relevant to D01 · high · added 2026-11-16 · read 2026-11-30
```

`Reading notes/arxiv-2406.01234.md`

```markdown
# Mixup at scale
<https://arxiv.org/abs/2406.01234>

## My reading

> The gain vanishes below 1k images (Sec. 4.2)

Same subset sizes as E02?

> We find mixup complementary to RandAugment at every scale (Table 3)

## Claude's impression (2026-11-29)

### Claims

Mixup still improves top-1 accuracy at ViT-H scale, and the gain grows as labelled data shrinks down to 10% of ImageNet.

### How

ViT-B/L/H trained on ImageNet subsets of 1%, 10% and 100%, with and without mixup, three seeds each.

### Key results

- +1.2 top-1 for ViT-H at 10% of the data (Table 3)
- no gain at 1% (Fig. 4)

### Bearing on

D01: the same question at larger scale. E02 uses the 10% subset.

### Left open

Whether the 1% result is the model or the schedule: only one schedule was tried.
```

### D1. Given

The discussion: the user picks reference, under D01, and leaves the second quote out, as RandAugment is not part of their setup. Claude writes R02 with the first quote alone.


`references/R02 Mixup at scale.md`

```markdown
---
id: R02
type: reference
status: done
date: 2026-11-24
parent: "[[D01 A better variant]]"
children: []
tags: [demo, reference, done]
---

# R02 · Mixup at scale

**Parent:** [[D01 A better variant]]
**Status:** done · **Date:** 2026-11-24

## Source
Doe et al. 2024, Mixup at scale. https://arxiv.org/abs/2406.01234

## Summary
Mixup still helps at ViT-H scale, most at 10% of the labels; no gain at 1%.

## Quotes

> The gain vanishes below 1k images (Sec. 4.2)

## Relevance
Same subset sizes as E02?

## Children in the tree
```

### D2. Claude, with `rft_inbox`

Claude closes the item: refused, because a quote of the user's is not in R02. The close waits in the reading note's head, and Claude tells the user so.

- Asked: `rft_inbox {"link": "https://arxiv.org/abs/2406.01234", "outcome": "reference", "note": "R02"}`
- The answer says: "Not closed: 1 of the user's 2 quotes is not in R02 word for word, as quote lines (>)."
- The answer says: "> We find mixup complementary to RandAugment at every scale (Table 3)"
- The answer says: "If the user chose to leave it out, it stays out: this close (→ R02) now waits for them in the item's reading note, where they confirm it themselves in the tree view. Tell them so."
- Files: only these change

`Reading notes/arxiv-2406.01234.md`

```markdown
# Mixup at scale
<https://arxiv.org/abs/2406.01234>
Close to confirm: → R02 (asked {today})

## My reading

> The gain vanishes below 1k images (Sec. 4.2)

Same subset sizes as E02?

> We find mixup complementary to RandAugment at every scale (Table 3)

## Claude's impression (2026-11-29)

### Claims

Mixup still improves top-1 accuracy at ViT-H scale, and the gain grows as labelled data shrinks down to 10% of ImageNet.

### How

ViT-B/L/H trained on ImageNet subsets of 1%, 10% and 100%, with and without mixup, three seeds each.

### Key results

- +1.2 top-1 for ViT-H at 10% of the data (Table 3)
- no gain at 1% (Fig. 4)

### Bearing on

D01: the same question at larger scale. E02 uses the 10% subset.

### Left open

Whether the 1% result is the model or the schedule: only one schedule was tried.
```

### D3. The user, on the page

Opens the item's reading note. The view shows the close that waits, and the quote R02 does not hold.

- Asked: `GET /api/reading?key=arxiv%3A2406.01234` `{}`
- Answered: 200, with `{"text": "> The gain vanishes below 1k images (Sec. 4.2)\n\nSame subset sizes as E02?\n\n> We find mixup complementary to RandAugment at every scale (Table 3)", "closing": {"outcome": "→ R02", "date": "{today}", "holds": "R02", "also": [], "quotes": 2, "missing": [["We find mixup complementary to RandAugment at every scale (Table 3)"]], "gone": [], "ready": true}}`
- Files: none changes

### D4. The user, on the page

Presses Close in the view. The item leaves the inbox for one line under Processed, as Claude's close would have written it, and its reading note is kept in Processed/ without the close's line, the quote left out still in it.

- Asked: `POST /api/inbox` `{"action": "close", "key": "arxiv:2406.01234"}`
- Answered: 200, with `{"kept": "Reading notes/Processed/arxiv-2406.01234.md", "left_out": 1}`
- Files: only these change

`Inbox.md`

```markdown
# Inbox

## Processed

- {today} [Mixup at scale](https://arxiv.org/abs/2406.01234) → R02
```

`Reading notes/arxiv-2406.01234.md`: no longer there

`Reading notes/Processed/arxiv-2406.01234.md`

```markdown
# Mixup at scale
<https://arxiv.org/abs/2406.01234>

## My reading

> The gain vanishes below 1k images (Sec. 4.2)

Same subset sizes as E02?

> We find mixup complementary to RandAugment at every scale (Table 3)

## Claude's impression (2026-11-29)

### Claims

Mixup still improves top-1 accuracy at ViT-H scale, and the gain grows as labelled data shrinks down to 10% of ImageNet.

### How

ViT-B/L/H trained on ImageNet subsets of 1%, 10% and 100%, with and without mixup, three seeds each.

### Key results

- +1.2 top-1 for ViT-H at 10% of the data (Table 3)
- no gain at 1% (Fig. 4)

### Bearing on

D01: the same question at larger scale. E02 uses the 10% subset.

### Left open

Whether the 1% result is the model or the schedule: only one schedule was tried.
```

### D5. Claude, with `rft_inbox`

Back in the chat, Claude asks for the reading note: the item is processed, as Claude's own close would have left it, and the note kept apart is closed to the tool.

- Asked: `rft_inbox {"link": "https://arxiv.org/abs/2406.01234", "reading": true}`
- The answer says: "Not in the inbox any more: Mixup at scale (https://arxiv.org/abs/2406.01234) was processed on {today} (R02)."
- The answer never says: "RandAugment"
- Files: none changes

## E. A paper into a literature note, an insight into another note with a quote: the close names it (also)

### E0. Given

The user read the paper, quoted it twice and marked it as read; Claude's impression was saved before that.


`Inbox.md`

```markdown
# Inbox

- [Mixup at scale](https://arxiv.org/abs/2406.01234) — maybe relevant to D01 · high · added 2026-11-16 · read 2026-11-30
```

`Reading notes/arxiv-2406.01234.md`

```markdown
# Mixup at scale
<https://arxiv.org/abs/2406.01234>

## My reading

> The gain vanishes below 1k images (Sec. 4.2)

Same subset sizes as E02?

> The mixing strength is tuned per subset size, from 0.1 to 1.0 (Sec. 3.1)

## Claude's impression (2026-11-29)

### Claims

Mixup still improves top-1 accuracy at ViT-H scale, and the gain grows as labelled data shrinks down to 10% of ImageNet.

### How

ViT-B/L/H trained on ImageNet subsets of 1%, 10% and 100%, with and without mixup, three seeds each.

### Key results

- +1.2 top-1 for ViT-H at 10% of the data (Table 3)
- no gain at 1% (Fig. 4)

### Bearing on

D01: the same question at larger scale. E02 uses the 10% subset.

### Left open

Whether the 1% result is the model or the schedule: only one schedule was tried.
```

### E1. Given

The discussion. Claude recommends a short entry in R03, the tree's literature note on mixup, and lists two insights: the per-subset tuning of the mixing strength for E02's Method, and the 1% result for D01. The user picks the literature entry and accepts the first insight alone, their second quote with it. Claude writes the entry in R03 with the first quote, and the insight in E02 with the second, citing R03.


`references/R03 Literature on mixup.md`

```markdown
---
id: R03
type: reference
status: done
date: 2026-11-20
parent: "[[D01 A better variant]]"
children: []
tags: [demo, reference, literature, done]
---

# R03 · Literature on mixup

**Parent:** [[D01 A better variant]]
**Status:** done · **Date:** 2026-11-20

## Search
Started from the inbox on 2026-11-20, no search run.

## Papers

### 2017 Zhang — mixup: Beyond empirical risk minimization
https://arxiv.org/abs/1710.09412
Trains on convex combinations of pairs of examples and their labels.

### 2024 Doe — Mixup at scale
https://arxiv.org/abs/2406.01234
Mixup still helps at ViT-H scale, most at 10% of the labels (+1.2 top-1, Table 3); no gain at 1% (Fig. 4). Bears on D01 and E02.

> The gain vanishes below 1k images (Sec. 4.2)

## Synthesis
Mixup helps most with little labelled data, down to a point.

## Relevance
D01 asks the same question on our subsets.

## Children in the tree
```

`experiments/E02 Variant run.md`

```markdown
---
id: E02
type: experiment
status: running
date: 2026-11-10
parent: "[[D01 A better variant]]"
children: []
tags: [demo, experiment, running]
---

# E02 · Variant run

**Parent:** [[D01 A better variant]]
**Status:** running · **Date:** 2026-11-10

## Method
The variant on the 10% subset, three seeds.

The mixing strength is tuned per subset size, as in 2024 Doe ([[R03 Literature on mixup]]):

> The mixing strength is tuned per subset size, from 0.1 to 1.0 (Sec. 3.1)

## Children in the tree
```

### E2. Claude, with `rft_inbox`

Claude closes the item without naming E02: refused, as R03 does not hold the second quote. The close waits in the reading note's head.

- Asked: `rft_inbox {"link": "https://arxiv.org/abs/2406.01234", "outcome": "literature entry", "note": "R03"}`
- The answer says: "Not closed: 1 of the user's 2 quotes is not in R03 word for word, as quote lines (>)."
- The answer says: "or with the insight it goes with in a note you name in also"
- The answer says: "this close (→ R03 (literature entry)) now waits for them"
- Files: only these change

`Reading notes/arxiv-2406.01234.md`

```markdown
# Mixup at scale
<https://arxiv.org/abs/2406.01234>
Close to confirm: → R03 (literature entry) (asked {today})

## My reading

> The gain vanishes below 1k images (Sec. 4.2)

Same subset sizes as E02?

> The mixing strength is tuned per subset size, from 0.1 to 1.0 (Sec. 3.1)

## Claude's impression (2026-11-29)

### Claims

Mixup still improves top-1 accuracy at ViT-H scale, and the gain grows as labelled data shrinks down to 10% of ImageNet.

### How

ViT-B/L/H trained on ImageNet subsets of 1%, 10% and 100%, with and without mixup, three seeds each.

### Key results

- +1.2 top-1 for ViT-H at 10% of the data (Table 3)
- no gain at 1% (Fig. 4)

### Bearing on

D01: the same question at larger scale. E02 uses the 10% subset.

### Left open

Whether the 1% result is the model or the schedule: only one schedule was tried.
```

### E3. The user, on the page

Opens the item's reading note. The view shows the close that waits, and the quote R03 does not hold.

- Asked: `GET /api/reading?key=arxiv%3A2406.01234` `{}`
- Answered: 200, with `{"closing": {"outcome": "→ R03 (literature entry)", "date": "{today}", "holds": "R03", "also": [], "quotes": 2, "missing": [["The mixing strength is tuned per subset size, from 0.1 to 1.0 (Sec. 3.1)"]], "gone": [], "ready": true}}`
- Files: none changes

### E4. Claude, with `rft_inbox`

Claude closes the item again, naming E02 in also: the second quote is there, with its insight. The item leaves the inbox for one line that names R03 and E02, and its reading note is kept in Processed/ without the close that waited.

- Asked: `rft_inbox {"link": "https://arxiv.org/abs/2406.01234", "outcome": "literature entry", "note": "R03", "also": ["E02"]}`
- The answer says: "Closed: Mixup at scale (https://arxiv.org/abs/2406.01234) → R03 (literature entry), also E02."
- The answer says: "the user's quotes are in R03 and E02."
- The answer never says: "does not link"
- Files: only these change

`Inbox.md`

```markdown
# Inbox

## Processed

- {today} [Mixup at scale](https://arxiv.org/abs/2406.01234) → R03 (literature entry), also E02
```

`Reading notes/arxiv-2406.01234.md`: no longer there

`Reading notes/Processed/arxiv-2406.01234.md`

```markdown
# Mixup at scale
<https://arxiv.org/abs/2406.01234>

## My reading

> The gain vanishes below 1k images (Sec. 4.2)

Same subset sizes as E02?

> The mixing strength is tuned per subset size, from 0.1 to 1.0 (Sec. 3.1)

## Claude's impression (2026-11-29)

### Claims

Mixup still improves top-1 accuracy at ViT-H scale, and the gain grows as labelled data shrinks down to 10% of ImageNet.

### How

ViT-B/L/H trained on ImageNet subsets of 1%, 10% and 100%, with and without mixup, three seeds each.

### Key results

- +1.2 top-1 for ViT-H at 10% of the data (Table 3)
- no gain at 1% (Fig. 4)

### Bearing on

D01: the same question at larger scale. E02 uses the 10% subset.

### Left open

Whether the 1% result is the model or the schedule: only one schedule was tried.
```
