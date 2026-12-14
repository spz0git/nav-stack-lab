group: intro
title: Find your way around
level: 1
first: true

<p><b>Why this matters.</b> The lab puts a lot on one screen. Eight quick looks, one area each, show what everything is for. Press <i>Show me</i>: the page dims, the area stays lit and a line says what it does. Click anywhere, or press Esc, to close. Nothing changes, except that the last one also starts the robot on L1. Or take all eight in a row with <i>Take the tour</i> at the end.</p>

## Try: Show me the map
cfg: {"show": "map"}
About: The robot's floor, seen from above. On its left, <i>Select</i>, <i>Goal</i>, <i>Goal with heading</i> and <i>Edit map</i>: pick <i>Goal</i>, then tap the floor to send the robot there. On its right, 2D and 3D, zoom, <i>Fit the whole world</i> and <i>Follow the robot</i>.

## Try: Show me Run, Step and Reset
cfg: {"show": "transport"}
About: <i>Run</i> starts and pauses the robot. <i>Step</i> moves it half a second. <i>Reset</i> puts it back at the start. The speed menu beside them plays the run faster or slower.

## Try: Show me the status strip
cfg: {"show": "status"}
About: READY before the run, DRIVE while driving, DONE at the end, then the time, the goals reached, the pose and the collisions. Beside it, one health light per step of the loop (on a phone they show while a lesson is open, and in the full simulator).

## Try: Show me the plots
cfg: {"show": "plots"}
About: Telemetry draws one signal against time while the robot runs. <i>Position error</i>, <i>θ error</i>, <i>Cross-track</i>, <i>Speed</i>, <i>Steering</i> and <i>ST graph</i> pick which. Press Run, then watch the line.

## Try: Show me the tabs
cfg: {"show": "tabs"}
About: Under <i>Simulate</i>, the tabs <i>Localize</i>, <i>Perceive</i>, <i>Plan</i> and <i>Control</i> hold each step's settings. A lesson replaces them in this column, so press <i>Simulate</i> to change one.

## Try: Show me Simulate, Learn and Full simulator
cfg: {"show": "modes"}
About: <i>Simulate</i> and <i>Learn</i> switch what sits beside the map: the tabs or the lessons. <i>Full simulator</i> adds every tab, setting and plot, and the event log.

## Try: Show me the Learn column
cfg: {"show": "learn"}
About: This column is Learn. <i>← All lessons</i> goes back to the list. In a lesson you answer <i>Before you press</i>, press <i>Run experiment</i>, then answer <i>After the run</i>.

## Try: Show me Layers and ?, and run L1
cfg: {"sim": true, "level": 0, "show": "layers"}
About: <i>Layers</i> (the stacked sheets) chooses what the map draws over the floor. The <i>?</i> beside it is the map key. This one also starts the robot on L1, so you can watch it drive.

## Try: Take the tour
cfg: {"tour": true}
About: Eight looks in a row, with Back, Next and Skip. At the end you choose whether it shows each time you open the page. It changes no setting and does not run L1.

## Think about
Q: Where do you see that the robot reached a goal?
A: The goals count in the status strip goes up by one.
Q: You want to change how the robot plans its path. Where do you go?
A: Press Simulate, then open the Plan tab beside the map.

## Check yourself
Q: Before the run, the status strip shows the goals as 0 over a number. What is the number?
Answer: 4
Unit: goals
How: The strip reads 0/4 on L1: four numbered goals, and the run is done when all four are reached.
