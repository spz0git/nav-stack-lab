# Nav Stack Lab — design critique

2026-12-15 · the build on `org/ux-edu-review` (header v89) · no code was changed for this document.

This is a judgement of the design, not a measurement. It complements [the review of 2026-12-14](assessment-2026-12-14.md),
which measured sizes, overflow, focus and contrast. I looked at the built page in headless Chromium at 1440 × 900,
768 × 1024 and 375 × 812, in light and dark, in Simulate (Basic and Advanced), Learn, an open lesson, the Train and Safety
tabs, the search palette and the tour. Screenshots are in `docs/screenshots/design-critique-2026-12-15/`.

**In one paragraph.** The page has a clear, consistent look, and its best parts (the map, the palette, the dark theme)
are quiet and confident. Its weakness is hierarchy: on most screens the thing the person came to do is not the
strongest thing on the screen. In Simulate a third of the desktop is empty while the plots are squeezed; in a lesson the
experiment is a screen or more below the title and its Run button is the weakest button in view; in the header five
kinds of control sit in one row. The findings are ordered by how much they cost a learner.

## Findings

### 1. Simulate, Basic: a third of the screen is empty and the plots are squeezed
![Basic after a short run](screenshots/design-critique-2026-12-15/d-03-sim-basic-run-l.png)

The right column is 490 px wide and its content ends 380 px down; the 500 px below it are blank. Meanwhile Telemetry,
the only place that shows what the run did, gets a strip about 150 px tall, and its last line sits on the fold.
The eye goes to the map, then to an empty grey field.
**Direction:** give the empty space to Telemetry (plot under the settings, or the settings beside a full-height plot).

### 2. Simulate, Advanced: three panels in a 150 px strip
![Advanced](screenshots/design-critique-2026-12-15/d-05-sim-adv-l.png)

Advanced adds the event log and the metrics to the same strip. Each of the three is cut mid-line ("Localization ground
truth: the"), so none can be read without resizing. The strip has a drag handle, but nothing says so.
**Direction:** one thing at a time in the strip (tabs: Plot, Log, Metrics), or a taller default.

### 3. The same four words appear twice on one line
In the first screenshot the health lights read "Localize · Perceive · Plan · Control" and, 30 px to the right, the tabs
read "Localize Perceive Plan Control". One row is status and the other is navigation, and they look alike. In Learn the
lights are renamed "Loc Per Plan Ctl", a second set of names for the same things.
**Direction:** put each light on its tab, and drop the separate row.

### 4. The header mixes five kinds of control
Across one row: a bordered search field, a segmented Simulate | Learn switch, a bordered level menu, then "Changed 0",
"Runs 0", "Full simulator" and "View ▾" as bare text. Nothing shows that the bare words are buttons. "Full simulator" is
bare text in Basic and an outlined button in Advanced, so the same switch looks like a link in one state and a button in
the other. It is also a mode switch placed far from the other mode switch.
**Direction:** one button style for the right-hand group; move Basic | Full next to Simulate | Learn as a second segment.

### 5. Advanced tab row: "More" falls onto its own line, and the numbers are colour-coded without a key
In the Advanced screenshot the seven pipeline tabs fill the row and More wraps below them, alone, costing 40 px of every
pane. The numerals 1–7 each have their own colour; nothing on the screen says what the colours mean.
When a More item is open, its name replaces "More" and none of the seven tabs is selected:

![Train open](screenshots/design-critique-2026-12-15/d-07-tab-train-l.png)

**Direction:** shorten the row so More stays on it (drop the numerals or the padding); explain the colours or remove them.

### 6. A lesson makes you read a screen or more before you can do anything
![A lesson on desktop](screenshots/design-critique-2026-12-15/d-11-lesson-l.png)

The lesson opens with four dense paragraphs. The first experiment's Run button is 1 119 px down the lesson column on a
900 px desktop, and 2 259 px down on the phone (2.8 screens). One paragraph carries seven dotted-underlined terms, which
reads as a page of links. The "To complete this lesson" strip is the first thing under the title, before the learner
knows what the lesson is.
**Direction:** "Why this matters", then experiment 1; move "The idea" after the first run, where it explains what was
just seen. Underline a term once per lesson.

### 7. In an experiment, the main action is the weakest element
![An experiment after its run](screenshots/design-critique-2026-12-15/d-14-lesson-ran-l.png)

"Run experiment 1" is a small outlined button. Above it, the three answers are pills that look like tags, not choices.
To the left, the black "Run" under the map is the strongest button on the screen, and it does something else. A first-time
learner has two Run buttons and the wrong one is louder. The card is also long: Setup, Before you press, Run, What you
will see, What it shows, After the run.
**Direction:** make "Run experiment" the one filled button while a lesson is open; draw the answers as a list of rows
with a radio mark.

### 8. The verdict is the quietest text in the card
In the same screenshot, the wrong pick is struck through in red, which reads as "deleted", not "your answer". The
sentence that tells the learner how they did ("You predicted … The measurement says …") is the smallest, greyest text in
the card, though it is the payoff of the Predict.
**Direction:** mark the pick "your pick" and the answer "measured"; set the verdict in body size, with the mark in front.

### 9. Phone, first screen: unlabeled numbers, tools on top of the map, and settings at the bottom of the page
![Phone, whole page](screenshots/design-critique-2026-12-15/p-03-sim-full-l.png)

- The status strip is "0.0 s · 0/4 · known · 0" with no labels; the desktop has them.
- The tool row lies over the top of the map and covers what is there; the zoom column takes 45 px beside a 330 px map.
- The level menu is the last thing on the page, 1 000 px down. Below it is a tab row (Localize, Perceive, Plan, Control,
  More) with nothing under it: its panes open in a sheet, so the row looks broken.

**Direction:** labels under the numbers; tools in a row below the map; the level menu in the header, as on desktop.

### 10. Phone and tablet, a lesson: no lesson text on the first screen
![Phone lesson](screenshots/design-critique-2026-12-15/p-06-lesson-l.png)
![Tablet lesson](screenshots/design-critique-2026-12-15/t-02-lesson.png)

On the phone the title starts 620 px down an 812 px screen, after the header, the map, the status, the run buttons and
four chips. On the tablet the first screen shows no part of the lesson: the map and Telemetry fill it.
What works: pressing "Run experiment" scrolls to the map and shows a button back to the lesson, and the status strip
stays pinned while reading.

![Phone, reading after a run](screenshots/design-critique-2026-12-15/p-14-lesson-ran-l.png)

**Direction:** in Learn on a small screen, start with the lesson and bring the map in when an experiment runs (the page
already does the second half).

### 11. The lessons list says "start" four times
![Lessons list](screenshots/design-critique-2026-12-15/d-10-learn-list-l.png)

"Start lesson 1" (black button, banner), "START HERE" (card), "Start with lesson 1" (black button), "More about Start
here", and the Foundations blurb opens "Start here." Two primary buttons on one screen do the same thing. The legend
under the card is a 30-word sentence in small grey type.
**Direction:** one button. Drop the banner in Learn; shorten the legend to the three marks.

### 12. The tool tabs look like another product
![Safety](screenshots/design-critique-2026-12-15/d-07-tab-saf-l.png)

Safety and Train use the browser's own selects and 13 px checkboxes, number fields in a sentence ("4 runs seeds from
101 … 60 s each"), and open with a paragraph before the first control. Everywhere else the page uses its own segmented
buttons and sliders.
**Direction:** the page's own controls, a label above each field, the explanation folded under "How it works" as in the
pipeline tabs.

### 13. The tour's first step covers the button it should lead to
![Tour, desktop](screenshots/design-critique-2026-12-15/d-01-first-visit.png)
![Tour, phone](screenshots/design-critique-2026-12-15/p-01-first-visit.png)

Step 1 of 8 points at the map and its note sits on the Run controls. The note and the step bar are two separate
blue-outlined boxes; on the phone the bar takes 100 px. Eight steps is long for a first visit.
**Direction:** one box (note and Next together), placed beside what it describes; three or four steps.

### 14. Small wording
- "← Previous in the first pass" and "Next in the first pass →": "first pass" is not explained where it is used; the
  phone says "Previous" and "Next".
- "Changed 3" does not say what changed; only its tooltip does (settings that differ from the level's defaults).
- Sensors that are off are struck through ("~~Gyro~~ ~~GNSS~~"), which reads as an error, not as "off".

## What works, and should stay
- **The map.** Calm colours, clear goals and path, tools out of the way on desktop.
- **The search palette.** One field for settings, actions, lessons and symbols, with keys shown.
  ![Palette](screenshots/design-critique-2026-12-15/d-09-palette-l.png)
- **Dark theme.** The same hierarchy as light, nothing lost.
  ![Advanced, dark](screenshots/design-critique-2026-12-15/d-05-sim-adv-d.png)
- **Type.** One condensed face for labels and one for reading, used consistently; lesson lines are a comfortable length.
- **Basic and Full.** Hiding three tabs and the log from a first visitor is the right idea; finding 4 is about how the
  switch is drawn.

## Where I would start
1. Findings 6 and 7 together: experiment first, one clear Run button. This is the page's purpose.
2. Finding 1: give Telemetry the empty space.
3. Findings 3 and 4: one row of names, one style of header button.
4. Finding 10 on the phone, since the owner uses the page there.

## Not judged
The 3D view, the Code tab, Analyze, What's new and the chapters; motion and timing; touch on a real phone; a screen
reader. Everything was seen as still pictures from headless Chromium.
