group: intro
title: What the robot sees: one slice, and what hides behind it
level: 1

<p><b>Why this matters.</b> The map shows you the whole floor at once, people included. The robot never has that view. It knows about a person only while its lidar's beams reach them. Behind a shelf, a pillar or a parked car, a person is gone for the robot, and its tracker can only guess where they went. This lesson uses the 3D view to look at the room the way the robot measures it.</p>
<p><b>The idea.</b> The lidar measures in one flat slice: 120 beams in a circle at one height, 10 times a second, out to 8 m. Each beam stops at the first surface it meets. This is <i>occlusion</i>: the robot sees the near face of a thing and nothing behind it. A person standing in the slice sends back a cluster of hits. The tracker (lesson “People in the way”) starts a track on it, drawn as a grey dotted ring. After three scans in a row the track is confirmed and the ring turns solid orange, with dashed rings where the person is predicted to be in 1 s, 2 s and so on. When the person goes out of sight, a confirmed track <i>coasts</i>: for up to 1 s the ring keeps moving at the person's last velocity. If they come out near that guess, the same track picks them up again. A short guess works. A person the robot has never seen has no track, so there is nothing to guess with.</p>
<p><b>What the lab does.</b> A 16 × 8 m room. The robot drives along the room to its goal. One person waits at the far wall until the robot comes near, then walks straight across its path at 1.2 m/s. The three experiments change only what stands between them: nothing, a thin pillar, or a shelf. The robot tracks people with its lidar and slows for them with the speed planner. It knows its own pose exactly here, so every hit lands on the surface it came from. In the 3D view, the lidar's slice is the faint amber sheet around the robot, and it is empty wherever no beam reaches. The heights are drawn for you, not sensed: the simulation is flat. Every obstacle stands from the floor to above a person's head, so whatever hides a person from the slice hides them from the robot's height too.</p>
<p><b>Where it comes from.</b> While a person is hidden for $\Delta t$, the track's guess is where their last velocity $v$ takes them:</p>
$$\hat p = p + v\,\Delta t$$
<p>When they come back into the slice, their new cluster joins the track only if it lies inside the track's gate around $\hat p$. A detection outside the gate starts a new track. Confirmation takes three hits one scan apart, so the third comes 0.2 s after the first. Derivation: <a class="chref" href="#notes=ch3/5-tracking-a-constant-velocity-kalman-filter">the tracker's gate and lifecycle: chapter 3 §5</a></p>

## Try: In the open
cfg: {"sim":true,"level":{"format":"nav-stack-lab-level","version":1,"name":"Open room","about":"One person waits at the far wall until the robot comes near, then walks across its path. Nothing stands between them.","size":[16,8],"walls":true,"shapes":[],"beacons":[[1,7],[15,7],[8,0.6]],"start":[1.5,2.5,0],"goals":[[14.5,2.5]],"people":[{"from":[12.6,7.2],"to":[12.6,0.8],"speed":1.2,"mode":"pause","wait":60,"trigger":{"near":[10.5,2.5],"r":1}}],"settings":{"agents":"lidar","spd":"st"}},"view":"3d","cam":"chase"}
Setup: The empty room in 3D, seen from behind the robot (Chase). The faint amber sheet around the robot is the lidar's slice; the amber dots on the walls are its hits.
See: The person stands at the far wall. At 5.55 s they come within the lidar's 8 m reach: a grey dotted ring appears around them, and at 5.75 s it turns solid orange. They start walking when the robot is about 3 m short of their path. At 10.65 s the robot slows for them, 4.8 m away (the event log: “Speed planner: yielding”), and it passes 1.0 m from them. No contact.
Shows: Nothing blocks the beams, so the robot finds the person as far away as its lidar reaches. It has a confirmed track four seconds before they start walking, and the crossing costs it only a slow-down. On seeds 2 to 5 the run is the same.
Why: Why did the robot have a confirmed track on the person four seconds before they moved?
- The planner knew the person's route from the level. :: No ring exists until the beams reach them at 5.55 s; before that the robot has no track.
- The robot saw them only once they began to walk. :: The ring was already solid at 5.75 s; they began to walk at 10.15 s, four seconds later.
- Nothing blocks the beams, so the lidar sees them at full reach. :: In the 3D view a dotted ring appears 8 m away at 5.55 s and turns solid at 5.75 s, long before they walk.
Answer: 2

## Try: Behind a pillar
cfg: {"sim":true,"level":{"format":"nav-stack-lab-level","version":1,"name":"Room with a pillar","about":"One person waits at the far wall until the robot comes near, then walks across its path. A pillar hides them for a moment.","size":[16,8],"walls":true,"shapes":[{"circle":[11.65,3.85,0.2]}],"beacons":[[1,7],[15,7],[8,0.6]],"start":[1.5,2.5,0],"goals":[[14.5,2.5]],"people":[{"from":[12.6,7.2],"to":[12.6,0.8],"speed":1.2,"mode":"pause","wait":60,"trigger":{"near":[10.5,2.5],"r":1}}],"settings":{"agents":"lidar","spd":"st"}},"view":"3d","cam":"orbit"}
Setup: The same room, person and walk, with a pillar 0.4 m wide between the person and the robot. Seen from above (Orbit), so you can watch the person and their ring while the robot cannot see them.
See: Behind the pillar the slice has a gap, a wedge of bare floor that no beam reaches. At 11.65 s the walking person enters it, and from 11.75 to 12.25 s no hits come back from them. Their track lives on: its solid ring keeps moving with them, drawn through the pillar and the person so you can follow it, and its dashed rings, where it predicts them, move on ahead. When hits come back, the same solid ring is around them, and no grey dotted ring appears. The robot slows for them at 10.65 s and passes 1.0 m from them, as in the open room.
Shows: For half a second the tracker had no data and kept guessing at their walking speed. The guess was close enough because the gap was short and the person kept walking straight. On seeds 2 to 5 it is the same.
Predict: The person passes behind the pillar. Their track…
- Is lost, and a new dotted ring starts when they come out
- Carries on: its ring stays solid and moves with them, and it picks them up again
- Stops where they were last seen, and its rings stand still
Answer: 1
Why: Why does the person's track survive the half second behind the pillar?
- The tracker keeps guessing their walking speed while no hits come back. :: No hits return from 11.75 to 12.25 s, yet the solid ring keeps moving through the pillar, and no new ring starts.
- The lidar sees past the pillar, so they were never hidden. :: The slice has a gap behind the pillar, and no hits come back from the person for half a second.
- The tracker lost them and restarted a new track on top. :: No dotted ring appears when they come out: the same solid ring is around them, so the track never ended.
Answer: 0

## Try: Out from behind a shelf
cfg: {"sim":true,"level":{"format":"nav-stack-lab-level","version":1,"name":"Room with a shelf","about":"One person waits at the far wall until the robot comes near, then walks across its path. A shelf hides them until they step out.","size":[16,8],"walls":true,"shapes":[{"rect":[9,3.2,3,3.8]}],"beacons":[[1,7],[15,7],[8,0.6]],"start":[1.5,2.5,0],"goals":[[14.5,2.5]],"people":[{"from":[12.6,7.2],"to":[12.6,0.8],"speed":1.2,"mode":"pause","wait":60,"trigger":{"near":[10.5,2.5],"r":1}}],"settings":{"agents":"lidar","spd":"st"}},"view":"3d","cam":"orbit"}
Setup: The same room, person and walk, with a shelf between them and the robot's path. From above you can see the person waiting behind it. The robot's slice stops at the shelf's face.
See: The person starts walking in the shelf's shadow, the bare floor that no beam reaches: no hits, no ring. At 12.55 s, 2.1 m away, a grey dotted ring appears as soon as the beams reach any part of them past the corner. It turns solid at 12.75 s, 1.8 m away. The robot slows a little but is still rolling when they meet at 13.65 s: the Collisions count in the status strip goes up, and the event log says “Contact with a person”.
Shows: The same person, walk and moment as in the open room, where the ring came 8 m away. Here the robot never saw them, so there was no track to carry through, and the first ring came 2.1 m away. From there, with 0.2 s to confirm and a person walking into its path at 1.2 m/s, there is no way left to stop clear of them. On seeds 2 to 5 it is the same contact (at 13.75 s on seed 5). A better tracker does not help here: a robot has to slow down where it cannot see, as a driver does at a blind corner.
Predict: When does a ring first appear around the person?
- While they are still in the shelf's shadow, out of the beams' reach
- As soon as the beams reach any part of them past the corner, dotted first
- Only when they reach the robot's path, right in front of it
Answer: 1
Why: Why did the robot make contact here, when it slowed in time in the open room?
- The tracker needs longer to confirm a person here. :: The ring turns from dotted to solid in 0.2 s, 12.55 to 12.75 s, exactly as in the open room.
- It first saw them 2.1 m away, too late to stop. :: The first grey ring appears at 12.55 s, 2.1 m away; the Collisions count goes up and the log says Contact with a person.
- This person walks faster than the one in the open room. :: It is the same person, route and moment as in the open room, so the walk is the same 1.2 m/s.
Answer: 1

## Think about
Q: From above (Orbit) you can see the person behind the shelf. Why can the robot not see them?
A: The camera that shows you the room is not a sensor. It is drawn for you, from wherever you put it. The robot senses people only with the lidar's one flat slice, and the shelf cuts that slice from the floor up. Press Robot's eye: from 0.6 m up, the shelf hides a person exactly as it hides them from the slice. The slice looks all the way round, though, and the camera only ahead.
Q: A real table stands on legs, with its top 0.75 m up. What would a real flat lidar at 0.40 m see of it?
A: Only the legs. The slice passes under the tabletop, so the robot would plan a path under a table it does not fit under. This lab does not simulate that: its simulation is flat, and every obstacle stands from the floor up. Real robots add a sensor that looks in height, such as a depth camera or a 3D lidar.
Q: The pillar worked and the shelf failed. What decides whether coasting carries a person through?
A: How long they are hidden and how straight they walk. The guess drifts from the person by the error in their velocity times the time hidden. Once the drift leaves the gate, they come out as a new dotted ring. The track also gives up after 1 s, so a person hidden longer than that is lost however straight they walk. And a person who was never seen has nothing to coast on.

## Check yourself
Q: A track is confirmed by three hits, one per scan, at 10 scans a second. How far does a person walking at 1.2 m/s move between the dotted ring and the solid one?
Answer: 0.24
Tolerance: 0.06
Unit: m
How: The third hit comes two scans after the first: 0.2 s × 1.2 m/s = 0.24 m. In the shelf experiment the ring appeared dotted at 12.55 s and turned solid at 12.75 s.
