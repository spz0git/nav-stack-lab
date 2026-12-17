# Nav Stack Lab

A robot navigation simulator that runs in your browser. It is one HTML file: nothing to install, works offline,
works on a phone.

**Try it:** open the live page at **https://spz0git.github.io/nav-stack-lab/**. It is the file at the head of this
repository, deployed on every merge. To keep a copy, download [`dist/nav-stack-lab.html`](dist/nav-stack-lab.html)
(or the file attached to the [latest release](https://github.com/spz0git/nav-stack-lab/releases/latest)) and open it
in a browser; it works without a network.

**New here?** Three short videos, about two minutes each, with captions and no sound: a first run (in 2D and 3D), how
changing one setting changes the robot's path, and how the lessons work. [Watch the intro videos](https://spz0git.github.io/nav-stack-lab/videos/).

<a href="https://spz0git.github.io/nav-stack-lab/videos/"><img src="docs/videos/intro-1-first-run.jpg" width="32%" alt="Video 1: your first run"></a>
<a href="https://spz0git.github.io/nav-stack-lab/videos/"><img src="docs/videos/intro-2-change-a-setting.jpg" width="32%" alt="Video 2: change one setting, watch the path change"></a>
<a href="https://spz0git.github.io/nav-stack-lab/videos/"><img src="docs/videos/intro-3-lessons.jpg" width="32%" alt="Video 3: lessons, predict, run, look"></a>

![The busy floor level: a particle filter tracks the robot while the speed planner yields to people](docs/readme/hero.png)

## What it does

A small robot drives missions on seven floors, from an empty room to a parking lot and a moose test. You choose how
it localizes (dead reckoning, EKF, particle filter, EKF-SLAM), how it maps (known map or lidar occupancy), how it
plans (A*, RRT*, Hybrid A*, space-time A*) and how it steers (pure pursuit, Stanley, rear-wheel feedback, PID, DWA,
MPC). You can also write your own controller, planner, localizer or predictor in JavaScript and drop it in. There
are people walking around, another vehicle, sensor noise, latency, and a car model with tyre slip.

The page has two modes, Simulate and Learn, and a loop analysis view:

- **Simulate** is the lab itself. It opens in **Basic**: the map, the four subsystems (Localize, Perceive, Plan,
  Control) with their main settings, one plot and three metrics. **Advanced** (top right) adds the Sensors, Mission
  and Vehicle tabs, every setting, the tools (Experiments, Train, Safety, Code), more plots, the event log and runs you
  can keep and compare.
- **Loop analysis** opens from the Control tab (Analyze this loop, or the A key). It linearizes the steering loop for
  the controller and vehicle you set, shows how fast the robot comes back to the path after a push, how much it
  overshoots and how much delay it tolerates (with Bode and Nyquist plots and poles you can drag for control
  engineers), then checks the linear model against the real simulation.
- **Learn** has 64 lessons in six groups and nine chapters. The first group, Foundations, is written for an
  engineering undergraduate, one idea per lesson; the others go to graduate level, with the math folded under
  "Show the math". Each lesson has buttons that set the lab up and run the experiment
  for you, and shows the code behind what it teaches: the page's own function, with the lesson's lines marked, and an
  "Edit and run" button that puts a plain version of it in the Code tab for you to change. The numbers in the lessons
  come from the simulator, not from a textbook. A learning track has begun: a learned people detector and an
  end-to-end driving policy, both trained in PyTorch on the simulator's own ground truth (`training/`) and run in the page
  as plain JavaScript, with lessons that measure where each works and where it does not. A Safety group teaches the
  ideas of the safety standards for automated vehicles (ISO 26262, ISO 21448, ISO/PAS 8800, UL 4600) by measuring
  them: the operating domain, hazards rated by the speed of each contact, the situations that make a stack with
  nothing broken fail, faults with their time budget, and a search for the failures nobody wrote down (Tools → Safety).

It is meant for students and engineers who want to see localization, perception, planning and control interact,
change one thing, and watch what happens. Design notes, known limits and what comes next are in
[docs/roadmap.md](docs/roadmap.md).

## Run it locally

```sh
git clone https://github.com/spz0git/nav-stack-lab.git
cd nav-stack-lab
./build.sh
open dist/nav-stack-lab.html
```

You need Node 20 or newer. The page has no runtime dependencies and the build needs nothing but Node; the lint and
format checks (`npm run lint`, `npm run fmt:check`) use ESLint and Prettier, which `npm ci` installs.

## Tests

```sh
npm test                    # Node only, 69 tests, about 35–55 s (after ./build.sh)
python3 tests/run_all.py --changed   # the browser tests this change needs (smoke test about 40 s)
python3 tests/run_all.py             # all thirteen browser tests, about 14 min
```

The browser tests need Playwright and a Chromium once:
`python3 -m venv .venv && source .venv/bin/activate && pip install -r tests/requirements.txt && playwright install chromium`.
What each test checks is in [CONTRIBUTING.md](CONTRIBUTING.md).

## Contributing

Issues and pull requests are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) explains what kind of change fits and the
tests every PR runs; [docs/good-first-issues.md](docs/good-first-issues.md) has a few small ones to start with;
[src/README.md](src/README.md) is the map of the source.

If you use the lab in a course or a paper, [CITATION.cff](CITATION.cff) has the citation.

## Licence

MIT, see [LICENSE](LICENSE). The embedded fonts and the vendored TeX converter keep their own licences, listed in
[NOTICE](NOTICE).
