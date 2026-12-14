# Nav Stack Lab v89 — UI/UX and educational review

Date: 2026-12-14. Scope: three areas, as the owner asked for them in this run's brief: the UI/UX of the page on phone, tablet-width
and desktop; the learning content (what a learner is asked to do in a lesson and whether it teaches); and the autonomy content
(whether what the lessons and chapters say about the filter, the 2σ band and other seeds is true of the simulator). Spec:
[specs/ux-edu-review.md](specs/ux-edu-review.md), decisions in [specs/ux-edu-review.decisions.md](specs/ux-edu-review.decisions.md).
Method: the UX numbers were measured again for this review on `dist/nav-stack-lab.html` as committed at v89 (2026-12-14), in headless
Chromium driven through Playwright the way `tests/_browser.py` drives it, at 375 × 812, 768 × 1024 and 1440 × 900 px, light and dark
(`prefers-color-scheme`), with a fresh browser profile. The learning and autonomy evidence was read in the source and the lesson
files named in each finding; where a number comes from the leads' first takes and was not measured again here, the finding says
"as reported by the lead, not re-checked". Everything here is the simulated page and the headless core: nothing is real hardware,
a real robot or recorded data. The page measured is the state before this run's fixes; a status "fixed in this run" says what the spec
fixes, not that it was checked here. Nothing in `src/`, `tests/` or `dist/` was changed for this file.

## Verdict in one paragraph

The page is sound where it was checked: no page error in any measured state, no horizontal page scroll at any width, no
text below 4.5 : 1 on a flat background in either theme, and focus goes where a keyboard user expects for the palette, What's new, the
level menu and Layers (and returns to the opener on Escape). What a first-time learner meets is weaker than the page around it. A Predict
shows the right and wrong mark and opens the answer the moment an option is picked, so it can be passed by pressing (learning 1); lessons end
with a type-a-number question (66 of 66) and count as done once the buttons were pressed (learning 2 and 3); and the "why" questions that
make a learner explain a result exist only in Foundations (23 questions in 11 of its 12 lessons, none in the 54 lessons of the five later groups).
Two statements in the lessons are wrong or half true: the 2σ band is described as a "95 %" band while it holds at least 95 % of the time, and
the status strip and the Health light flag "overconfident" by two different tests (mean of 20 s above 7.8, against the mean of 5 s above 9).
On the phone the measured problems are layout, not breakage: 29 of the 34 controls on the first screen are under 44 px (left by the owner's
call, C7), the level menu sits at 1 002 px on an 812 px screen, Settings disappears from the bottom bar in Learn, and at 768 px the page is the
desktop layout in one column, so the map and a lesson's text are never on the screen together. This run fixes the false and the small
(s2 to s10 in the spec); the why questions, the 768 px layout and the phone's level menu and bottom bar are their own runs.

## What was verified

| Check | Result |
| --- | --- |
| Page measured | `dist/nav-stack-lab.html` at v89 · 2026-12-14, branch head `050ba29`; `src/version.json` `{"version": 89}` |
| Browser | headless Chromium through Playwright (`tests/_browser.py`), fresh profile, tour stored as seen |
| First-screen measurements | 6 states (375, 768, 1440 px × light, dark): controls, controls under 44 px, scroll width, page height, text under 11 px, flat-background contrast |
| 768 px layout | region boxes and computed `position` in four states: first screen, Full simulator, Learn list, Learn with lesson 1 open; light and dark |
| Focus on open and Escape | 5 dialogs × 4 combinations (375 and 1440 px, light and dark): where focus lands, where it goes on Escape |
| 3D view, Train, Safety | 3 views × 4 combinations: control count, controls under 44 px, page overflow |
| Page errors (`pageerror`) | none in any of these runs |
| Evidence read in source | `src/ui/learn.js` 410, 471–498; `src/ui/path.js` 19–36; `src/ui/status.js` 82, 101; `src/core/health.js` 36–48; `src/core/step.js` 48–52; `src/ui/runs.js` 55; `src/analysis/glossary.js` 40; `docs/notes/ch2-localization.md` 130; the lesson files cited in each finding |
| Counts from `docs/lessons/` | 66 lessons (intro 12, loc 9, per 10, plan 8, ctl 18, saf 9); 256 experiments; 66 `## Check yourself` sections; 239 Predicts; 23 `Why:` lines |
| Not run | the test gate: this file changes no code, so there is nothing for it to test (the gate belongs to the learning and autonomy builds, s12) |

"Controls" below means buttons, links, inputs, selects, textareas, tabs and summaries that are rendered with a size and not hidden;
for the first screen, only those inside the viewport; for a dialog or tool pane, all of them in that pane. "Under 44 px" means width
or height below 44 CSS px (the usual touch-target figure; the page does not claim to meet it, see C7).

## 1. UI/UX

### First screen: what a first-time visitor sees (r31)

Measured on a fresh profile, so the getting-started strip ("Start lesson 1 / Open full simulator / Got it") is showing. Light and dark gave
identical numbers in every row.

| Viewport | Theme | Controls on the first screen | Under 44 px | Page width / viewport | Page height | Text elements under 11 px | Text under 4.5 : 1 (flat backgrounds) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 375 × 812 | light | 34 | 29 | 375 / 375 | 1 166 px | 0 | 0 |
| 375 × 812 | dark | 34 | 29 | 375 / 375 | 1 166 px | 0 | 0 |
| 768 × 1024 | light | 43 | 43 | 768 / 768 | 1 357 px | 4 | 0 |
| 768 × 1024 | dark | 43 | 43 | 768 / 768 | 1 357 px | 4 | 0 |
| 1440 × 900 | light | 52 | 52 | 1 440 / 1 440 | 900 px (no page scroll) | 20 | 0 |
| 1440 × 900 | dark | 52 | 52 | 1 440 / 1 440 | 900 px (no page scroll) | 20 | 0 |

At 375 px the five controls that reach 44 px are Run (64 × 44), Start lesson 1 (321 × 44) and the three bottom-bar buttons Settings,
Telemetry and Learn (113 × 44 each). The 29 others are 20 to 36 px in one direction: the version label (134 × 24), Search (36 × 36),
Simulate and Learn (32 high), Full simulator, Step, Reset and the speed menu (36 high), Select, Goal and Goal with heading (36 × 36),
Edit map (36 high), Layers, the map key, zoom in, zoom out, Fit and Follow (36 × 36), 2D and 3D (30 high), the dock's fold button (24 × 24),
the plot-channel buttons (20 high) and the getting-started links (32 high). At 768 and 1440 px
every first-screen control is under 44 px, the largest being Run at 76 × 40 and Start lesson 1 at 120 × 40. Screenshots:
[`first-375-light.png`](screenshots/assessment-2026-12-14/first-375-light.png), [`first-768-light.png`](screenshots/assessment-2026-12-14/first-768-light.png), [`first-1440-light.png`](screenshots/assessment-2026-12-14/first-1440-light.png).

The contrast check covers text on flat backgrounds only (the first opaque ancestor background, text alpha taken into account). It found no
text under 4.5 : 1 in either theme. Text on gradients, the plots and the map canvas was not checked.

### 768 px as measured (r32)

The 760 px figure in the leads' first take was the phone breakpoint's edge (C10), so 768 px was measured. The page has two layout
switches in `src/styles.css`: `@media (max-width: 760px)` (the phone layout) and `@media (min-width: 761px)` (five blocks, lines 738, 898,
1672, 6109 and the 761–1279 chip block at 798). At 768 px all the 761 px+ rules apply and nothing else does: `.layout` is a flex column
(`flex-direction: column`, one 736 px wide column inside 16 px margins), the header shows Changed, Runs and View (the `.bartools` rule at
738 switches them on), the health chips are shortened to their state word, and the right panel is not a column but a block below the dock.

Region sizes, top and height in page pixels, width 736 for all of them (1024 px fold):

| Region | First screen (Simulate, basic) | Full simulator | Learn, lesson 1 open |
| --- | --- | --- | --- |
| header (`#appbar`) | 14, 72 | 14, 72 | 14, 72 |
| status row | 100, 32 | 100, 62 | 100, 62 |
| getting-started strip | 142, 56 | hidden | hidden |
| map (`.mapwrap`) | 208, 491 | 172, 491 | 172, 491 |
| Telemetry dock | 759, 234 | 723, 496 | 723, 496 |
| tabs and settings (`#inspector`) | 1 006, 311 | 1 232, 319 | not shown |
| lesson column (`#learnview`) | not shown | not shown | 1 232, 1 880 (4 831 with the list open) |
| page height | 1 357 | 1 591 | 3 152 (6 103 with the list) |

What lies below the 1 024 px fold: on the first screen, almost all of the tabs and settings (the panel starts 18 px above the fold, its tab
row is the only part in view, its content at 1 047 px is not); in Full simulator, the whole panel (it starts at 1 232 px, 208 px down); in
Learn, the whole lesson, which starts 208 px below the fold because the 496 px Telemetry dock sits between the map and the lesson text.
With a lesson open and the page scrolled to 1 500 px, the map is 1 327 px above the top of the screen and the lesson column is 267 px above
it: the map and the lesson's text are never on the screen together at this width. No region is pinned: the computed `position` of the
header, status row, dock and panel is `static`, and of the map `relative` (a layout anchor, not `sticky`). Whether pinning the map above
the lesson would work at 768 px was not tried (unmeasured). Screenshots: [`first-768-light.png`](screenshots/assessment-2026-12-14/first-768-light.png), [`lesson-768-scrolled-light.png`](screenshots/assessment-2026-12-14/lesson-768-scrolled-light.png).

### Focus when a dialog opens and on Escape (r33)

Each popup was opened by focusing its opener and clicking it, then closed with a real Escape key press, at 375 and 1440 px in light and
dark. All four combinations gave the same result in every row.

| Popup (opener) | Where focus goes on open | Where focus is after Escape | Closed by Escape |
| --- | --- | --- | --- |
| Level menu (`#lvl-btn`) | the menu's item for the current level ("L1 Open floor …") | the opener, `#lvl-btn` | yes |
| Palette (`#tg-pal`, Search ⌘K) | its search field `#pal-q` | the opener, `#tg-pal` | yes |
| What's new (`#appver`, the version label) | the dialog's close button (×) | the opener, `#appver` | yes |
| Layers (`#mv-layers`) | the first input in the popup (a checkbox) | the opener, `#mv-layers` | yes |
| Map key (`#mv-key`, "?") | stays on the opener; nothing inside the key takes focus | the opener, `#mv-key` | yes: the key hides and `aria-pressed` goes to `false` |

On the phone the level menu's opener is at 1 002 px (finding 4 below), so it was scrolled into view before it was opened. This probe says
nothing about Tab inside the popups (the 2026-10-25 assessment found the palette did not trap Tab, finding 3 there; not re-run) or about
what a screen reader announces.

### Phone, 3D view, Train and Safety (r34)

Measured with the 3D view on, and with Tools → Train and Tools → Safety open, in Full simulator mode. Light and dark gave identical
numbers. Controls are counted inside the named element or pane; "page overflow" is the document's `scrollWidth` against the viewport.

| View | Width | Controls | Under 44 px | Smallest | Page overflow |
| --- | --- | --- | --- | --- | --- |
| 3D: 2D / 3D switch | 375 | 2 | 2 | 36 × 30 | none (375 / 375) |
| 3D: camera segment (Orbit, Chase, Robot's eye) | 375 | 3 | 3 | 36 × 20 (all 20 high) | none |
| 3D: whole map area incl. key open | 375 | 13 | 13 | 36 × 20 | none |
| 3D: note (`#v3-note`), key panel | 375 | n/a | n/a | note 343 × 36, 11 px type; key 343 × 135 | none |
| 3D: 2D / 3D switch | 1440 | 2 | 2 | 31 × 20 | none (1 440 / 1 440) |
| 3D: camera segment | 1440 | 3 | 3 | 43 to 78 wide, all 20 high | none |
| 3D: whole map area incl. key open | 1440 | 19 | 19 | 31 × 20 | none |
| 3D: note, key panel | 1440 | n/a | n/a | note 616 × 22, 11 px type; key 330 × 156 | none |
| Tools → Train pane | 375 | 43 | 42 | 18 × 20 | none |
| Tools → Train pane | 1440 | 43 | 43 | 24 × 20 | none |
| Tools → Safety pane | 375 | 41 | 38 | 13 × 13 (checkboxes) | none; 122 elements lie past the viewport edge, all inside a horizontally scrolling container |
| Tools → Safety pane | 1440 | 41 | 38 | 13 × 13 | none; 76 such elements, same |

The 3D view's switch, camera segment, note and key fit at 375 px with the key open. Screenshot: [`3d-key-open-375-light.png`](screenshots/assessment-2026-12-14/3d-key-open-375-light.png). A Train with a
trained model and a Safety fault schedule running were not set up (see "What was not checked").

### Findings, most important first (r35)

Severity: **high** stops a task, **medium** costs the learner time or hides something, **low** is polish. Status: *fixed here (s)* is
fixed in this run, *own run* is for another run, *left by the owner's call (C)* is a decision of this run's record, *working* is a check
that passed, *unmeasured* was not measured.

| # | Finding | Evidence | Width, theme | Severity | Status |
| --- | --- | --- | --- | --- | --- |
| U1 | 768 px gets the desktop rules in one column: the map and a lesson's text are never on the screen together, and in Learn the lesson starts 208 px below the fold, under a 496 px dock. | Region table above; [`lesson-768-scrolled-light.png`](screenshots/assessment-2026-12-14/lesson-768-scrolled-light.png) | 768, both | medium | own run (C10: recorded as measured, no tablet breakpoint now); whether pinning the map would help: unmeasured |
| U2 | 29 of 34 first-screen controls are under 44 px; the map's tools and zoom buttons are 36 × 36, the plot-channel buttons 20 high; only Run, Start lesson 1 and the bottom bar reach 44. | First-screen table; [`first-375-light.png`](screenshots/assessment-2026-12-14/first-375-light.png) | 375, both | medium | left by the owner's call (C7) |
| U3 | A lesson opens with a completion strip of 11 items in lesson 1 (9 experiments, "Check yourself", Reset), 135 px tall at 375 px. | [`lesson-375-light.png`](screenshots/assessment-2026-12-14/lesson-375-light.png); `src/ui/learn.js:204` | 375, light (dark measured only in the first-screen table) | low | left by the owner's call (C7). The "Check yourself" item goes with s4, so the strip has 10 items. |
| U4 | On the phone the level menu is below Telemetry, at 1 002 px on an 812 px screen, so it is not on the first screen. Reaching it takes a scroll that the page does not suggest. | `lvl-btn` top 1 002, 343 × 36; page height 1 166 | 375, both | medium | own run |
| U5 | Phone Learn loses Settings from the bottom bar: the bar shows Telemetry and Simulate only; the Settings button is in the page with `visibility: hidden` (it is shown in Simulate). | computed style of `#sheetbtn`: visible in Simulate, hidden in Learn; [`learn-list-375-light.png`](screenshots/assessment-2026-12-14/learn-list-375-light.png) | 375, light (not compared in dark) | medium | own run |
| U6 | Phone Learn: the map is 252 px tall (375 × 252), and in an open lesson the health chips are cut with an ellipsis ("ground truth:…", "Straight · 12.8 m · …"). In the lessons list the chips are not shown at all (0 × 0), which differs from the lead's "cut". | [`lesson-375-light.png`](screenshots/assessment-2026-12-14/lesson-375-light.png), [`learn-list-375-light.png`](screenshots/assessment-2026-12-14/learn-list-375-light.png) | 375, light | low | own run |
| U7 | Focus returns to the opener on Escape for the palette, What's new, the level menu and Layers; the map key keeps focus on its opener and closes. | Focus table | 375 and 1440, both | none | working |
| U8 | The 3D view's switch, camera segment, note and key fit at 375 px with no overflow; their controls are 20 to 30 px high. | 3D rows of the table; [`3d-key-open-375-light.png`](screenshots/assessment-2026-12-14/3d-key-open-375-light.png) | 375 and 1440, both | low (sizes) | working; sizes left by the owner's call (C7) |
| U9 | Train and Safety: no page overflow at 375 or 1440 px; 42 of 43 controls (Train) and 38 of 41 (Safety) are under 44 px, the Safety checkboxes 13 × 13. | Train and Safety rows | 375 and 1440, both | low | left by the owner's call (C7) |
| U10 | 20 text elements in view at 1440 px are set under 11 px (4 at 768 px, 0 at 375 px). | first-screen table | 1440, both | low | own run |
| U11 | Advanced tab row at 1440 px: the "1 Sensors" and "2 Localize" tabs sit edge to edge (boxes at 934–1 000 and 1 000–1 067), 0 px between hit areas. The labels themselves are 10 px apart, so "touch" as the lead put it is **not reproduced**; the crowding is in the hit areas. | [`tabrow-1440-light.png`](screenshots/assessment-2026-12-14/tabrow-1440-light.png), range measurements of the tab text | 1440, light | low | own run |
| U12 | With the key open in 3D at 375 px, the key panel opens with the same sentence as the note above it ("The simulation is flat (2D). Heights are drawn, not sensed…"): the text twice on a 812 px screen. Not in the leads' lists; found here. Not checked at 1440 px. | [`3d-key-open-375-light.png`](screenshots/assessment-2026-12-14/3d-key-open-375-light.png) | 375, light | low | own run |
| U13 | Text contrast on flat backgrounds: 0 elements under 4.5 : 1 in either theme at the three widths (the lowest ratio was not recorded; the check lists only elements below 4.5). | First-screen table | all six states | none | working. Gradients, plots and the map canvas: unmeasured |

## 2. Learning content

Evidence for each is the file and line read in this review; counts are from `docs/lessons/`.

| # | Finding | Evidence | Severity | Status |
| --- | --- | --- | --- | --- |
| L1 | A Predict gives the answer before the run: picking an option marks the right answer `ok` and a wrong pick `no`, writes "You predicted right…" or "The measurement says: …", and opens "What you will see" at once. The Run button's nudge is dropped at the pick. A learner can pass a Predict by pressing the options. | `src/ui/learn.js:471–474` (`predResText`: "The measurement says: …" before "Press the button"), `476–498` (`predPick`: `classList.toggle('ok'/'no')`, `d.open = true`, `nb.classList.remove('nudge')`) | high | fixed here (s2, s3; C2) |
| L2 | Every lesson ends with a type-a-number question: 66 of the 66 lessons have a `## Check yourself` section. It sits in the completion strip as a step, `selfCheck` accepts a value within `SC_NEAR = 0.05` of the answer, and it breaks the pace of the lesson. | `grep -l '^## Check yourself' docs/lessons/*/*.md` = 66; `src/ui/learn.js:410` (the block), `501–505` (`SC_NEAR`, `selfCheck`) | medium | fixed here (s4; C4, C12) |
| L3 | A lesson is done once every experiment's button was pressed (and the check passed), whether or not the learner made a prediction first. `done = n > 0 && tried >= n && chk`. | `src/ui/path.js:19–28`; tooltip text at `path.js:30–36` | medium | fixed here (s5, s6; C13, C14) |
| L4 | "Why" questions (explain the result, three causes) exist only in Foundations: 23 `Why:` blocks in 11 of its 12 lessons. The 54 lessons of the five later groups (loc 9, per 10, plan 8, ctl 18, saf 9) have 0 of them, over 224 experiments (38 + 51 + 32 + 62 + 41). | `grep -c '^Why:' docs/lessons/*/*.md` | medium | own run (C3) |
| L5 | Predict answers are guessable: of 239 Predicts, the right answer is the first option in 127 (53 %), the second in 79, the third in 33; and it is the longest option in 151 (145 uniquely, 6 tied). 238 have three options, one has four. | A script over the 239 `Predict:` / `Answer:` pairs (counts reproduced here, matching the lead's 151) | low | recorded only (out of scope, spec) |
| L6 | "Think about" questions open to their answer with one click and no commitment first. | `src/ui/learn.js:414` (`<details class="q">` with `<summary>` the question and `<p>` the answer) | low | recorded only |
| L7 | The live-tweak lesson (a stability budget with lookahead, delay and speed changed while the robot runs) of think-first is not built. | As reported by the lead, not re-checked in the lesson files; `docs/specs/think-first.decisions.md` C5 and C7 describe it | medium | own run (C11) |
| L8 | "Start here" does not say who the page is for, and "Next" after the first lesson leads straight into the next Foundations lesson, which the list itself calls written for "an engineering undergraduate". | As reported by the lead, not re-checked; the list text "written for an engineering undergraduate" was seen on the phone Learn list | low | recorded only |

## 3. Autonomy content (is what the page says true of the simulator)

| # | Finding | Evidence | Severity | Status |
| --- | --- | --- | --- | --- |
| A1 | Two tests for "overconfident": the status strip flags a mean of up to 100 NEES samples (20 s) above 7.8; the Health light's Consistency check flags the mean of the last 25 samples (5 s) above 9. The same run can show one and not the other, and the lessons describe one test. | `src/ui/status.js:82` (mean of `S.nees`, at most 100 by `src/core/step.js:50–52`) and `:101` (`nees > 7.8`); `src/core/health.js:36` (`S.nees.slice(-25)`) and `:44` (`nees > 9`); `src/ui/runs.js:55` (mean of all stored samples) | medium | fixed here (s8; C6) |
| A2 | The 2σ band is called a "95 % band". Its half-width is 2√(σx² + σy²) on the position error; for independent, equal axes the error stays under it 98 % of the time (1 − e⁻⁴), falling to about 95.4 % when one axis dominates (the one-axis chi-square value for 2σ), so the band holds at least 95 %, not "about 95 %" and not less when correlated. | `src/analysis/glossary.js:40`; `docs/notes/ch2-localization.md:130` ("about 95 % of the time if the two coordinates are independent. When they are correlated, it stays under slightly less often"); `docs/lessons/intro/04-*.md:6, 11, 21`, `loc/01-*.md:18`, `loc/02-*.md:21`. The 98 % and 95.4 % figures are computed here from the chi-square distribution, not measured on the simulator | medium | fixed here in text (s7; C5); the band as drawn is unchanged |
| A3 | The closed lap reads as bounding dead-reckoning error: "Because the lap is closed, the error rises and falls … over the first two minutes the curve peaks at 5.5 m." Left running, the error keeps wandering after two minutes. | `docs/lessons/intro/02-*.md:16`; the ten-minute figures (13.0 m at seed 7, 9.1 m at seed 2) are as reported by the lead, not re-checked | medium | fixed here (s10; C8) |
| A4 | Seed labels and ranges: the lessons say "On seeds 1 to 4 …" and give ranges; other seeds can fall outside them. | The label is in `docs/lessons/intro/02-*.md:17, 33`, `intro/03-*.md:16, 31`, `intro/04-*.md:17`; that the ranges fail at seeds 5 to 7 is as reported by the lead, not re-checked here | medium | fixed here (s9; C8) |
| A5 | Bias ×3: "NEES rises to between 4 and 9, and is flagged as overconfident when it passes 7.8". At some seeds the flag shows only briefly, so a learner who looks late sees none. | `docs/lessons/intro/04-*.md:33` (the sentence); the "only briefly" part is as reported by the lead, not re-checked | low | fixed here (s9; C8) |
| A6 | The significance of a windowed NEES assumes independent samples: "the average of 100 samples … has a standard deviation of √(6/100) ≈ 0.25. A steady reading of 5 is therefore already significant". Samples every 0.2 s are correlated, so the real spread of the mean is wider. | `docs/notes/ch2-localization.md:130`; that a healthy filter's mean wanders between about 2.5 and 5 is the lead's measurement, not re-checked | medium | fixed here (s7; C5) |
| A7 | "Delay is the most common reason a well-tuned robot starts to wobble": the lab shows delay is sufficient, not that it is the most common cause. | `docs/lessons/intro/09-*.md:5` | low | fixed here (s10; C9) |
| A8 | The think-first C26 list of seed-dependent sentences was left uncorrected. | `docs/specs/think-first.decisions.md:30` (C26: lesson prose that overstates at other seeds or goals); the sentences are those of A4 plus `intro/05:32`, `intro/06:31`, `intro/07:33`, `intro/08:31, 46`, `intro/10:16` | medium | fixed here (s9; C8) |

## What was not checked

- Text contrast on gradients, the plots and the map canvas; only flat-background text was tested.
- What a screen reader announces: roles and names were not listened to, only focus placement.
- Tab order and focus trapping inside the popups; only where focus lands on open and returns on Escape.
- Tools → Train with a trained model, and Tools → Safety with a fault schedule running; both were measured as they open.
- The Control lessons 14 to 18, Safety lessons 4 to 7 and Perception lessons 07 to 10: not re-measured.
- The leads' seed-by-seed numbers (the ten-minute dead-reckoning errors, the ranges at seeds 2 to 7, the 2.5 to 5 NEES band): not re-run here; this run's autonomy builder records its own measurements in `docs/specs/ux-edu-review.measure.txt`.
- Whether pinning the map at 768 px would work (U1), and any widths between 375 and 768 or above 1440 px.
- The phone views other than those listed, in dark mode beyond the first-screen table; U5 and U6 were compared in light only.
- A real phone: every width is an emulated viewport in headless Chromium with touch events switched on at 375 px.
- Real robots and recorded data: this is a simulator review only.

## Differences from the leads' numbers

Every first-screen number matched (29 of 34 under 44 px at 375 px, 20 text elements under 11 px at 1440 px, no flat-background contrast
failure). Two differ: U6, the health chips are hidden in the Learn list and truncated only in an open lesson, not cut in both; U11, the
Sensors and Localize tabs have touching boxes but 10 px between their labels, so "touch" is not reproduced. U12 is new.
