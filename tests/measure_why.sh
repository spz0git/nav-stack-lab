#!/bin/sh
# The measurements behind the Foundations lessons' why blocks (think-first s4): every Try of docs/lessons/intro/01–11 pressed
# with its own cfg at seeds 7, 2, 3, 4 and 5, through the existing measure scripts (the cases are in tests/why_cases/).
# Run from the repository root after ./build.sh, with the venv active for the Python scripts; the output goes to stdout
# (docs/specs/think-first.measure.txt holds a run and the table read from it).
cd "$(dirname "$0")" || exit 1
echo '### measure_loc.py (lessons 02, 03, 04)';  python3 measure_loc.py @why_cases/loc.json
echo '### measure_dyn.py (lessons 01, 08, 09)';  python3 measure_dyn.py @why_cases/dyn.json
echo '### measure_plan.py (lessons 01, 06, 07)'; python3 measure_plan.py @why_cases/plan.json
echo '### measure_per.py (lessons 05, 10, 11)';  python3 measure_per.py @why_cases/per.json
echo '### measure_saf.mjs (lesson 10)'
node measure_saf.mjs '[{"name":"10 Speed planning","cfg":{"level":4},"seeds":[7,2,3,4,5],"secs":300},{"name":"10 Ignore the people","cfg":{"level":4,"set":{"spd":"none"}},"seeds":[7,2,3,4,5],"secs":300}]'
