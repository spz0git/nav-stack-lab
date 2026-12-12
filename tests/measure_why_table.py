import ast, json, re, sys
# Reads the output of tests/measure_why.sh and prints, for each of the 23 Foundations Tries, the right cause of its why
# block, the seeds checked, what was observed at each seed and a verdict (think-first s4). The conditions are the claims
# the why block's reasons make (docs/lessons/intro/01–11); a Try fails if any of them fails at any seed.
# Usage: sh tests/measure_why.sh > out.txt; python3 tests/measure_why_table.py out.txt     (exit 1 if any Try fails)
SEEDS = [7, 2, 3, 4, 5]
txt = open(sys.argv[1]).read()
sec = {}
for part in re.split(r'^### ', txt, flags=re.M)[1:]:
    name, body = part.split('\n', 1)
    sec[name.split()[0]] = body
def blocks(body, start='== '):
    return [b for b in re.split(r'^== ', body, flags=re.M)[1:]]
def pyd(line): return ast.literal_eval(line.strip())
def cases(body):
    """{(name without seed, seed): (head, [following lines])}"""
    out = {}
    for b in blocks(body):
        lines = b.split('\n'); head = lines[0]
        m = re.match(r'(.*?) (?:L\d+ )?seed (\d)', head) or re.match(r'(.*?) s(\d) ', head)
        if m: out[(m.group(1).strip(), int(m.group(2)))] = (head, lines[1:])
    return out
LOC = cases(sec['measure_loc.py']); DYN = cases(sec['measure_dyn.py']); PLAN = cases(sec['measure_plan.py'])
def loc(n, s):
    head, ls = LOC[(n, s)]; w = json.loads(next(l for l in ls if l.strip().startswith('why:')).split('why:', 1)[1])
    w['inside'] = float(re.search(r'inside2σ ([\d.]+)', head).group(1)); w['rms'] = float(re.search(r'poseRMS ([\d.]+)', head).group(1))
    w['win'] = w['windows[n,meanΔcm,shareRose]']; w['peak'] = max(w['peaksPer30s']); w['band'] = w['band2σ cm [mean,min,max]'][0]; return w
def dyn(n, s): return pyd(DYN[(n, s)][1][0])
def plan(n, s):
    head, ls = PLAN[(n, s)]; w = json.loads(next(l for l in ls if l.strip().startswith('why:')).split('why:', 1)[1])
    w['t'] = float(re.search(r"'t': ([\d.]+)", head).group(1)); w['coll'] = int(re.search(r"'coll': (\d+)", head).group(1))
    w['exp'] = int(re.search(r"'exp': (\d+)", head).group(1)); w['lens'] = [p['len'] for p in w['paths']]; return w
# measure_per.py: the mapping runs, then the L5 runs, then the occlusion Tries
PER = {}
for b in blocks(sec['measure_per.py']):
    lines = b.split('\n'); head = lines[0]
    m = re.match(r'occl intro:10 (.*) seed (\d)', head)
    if m: PER[('occl ' + m.group(1), int(m.group(2)))] = lines[1:]; continue
    m = re.match(r'(.*?) L\d seed (\d)', head)
    PER[(m.group(1), int(m.group(2)))] = (head, lines[1:])
def per_rows(n, s): return [pyd(l) for l in PER[(n, s)][1] if l.strip().startswith("{'t'")]
def per_paths(n, s):
    l = next(l for l in PER[(n, s)][1] if 'paths [' in l); trk = pyd(l.split('pose error so far]:', 1)[1].split(' · replans:')[0])
    rep = pyd(l.split('· replans:', 1)[1].split(' · largest')[0]); emax = float(l.rsplit(' ', 1)[1]); return trk, rep, emax
def per_rad(n, s):
    l = next(l for l in PER[(n, s)][1] if 'radar and weather' in l); return pyd(l.split('radar and weather:', 1)[1])
def per_head(n, s): return PER[(n, s)][0]
SAF = {}
for l in sec['measure_saf.mjs'].split('\n'):
    if l.startswith('{'): j = json.loads(l); SAF[(j['name'], j['seed'])] = j
def occl(n, s):
    ls = PER[('occl ' + n, s)]; t = '\n'.join(ls); o = {}
    o['hit'] = pyd(re.search(r'first lidar hit (\{.*?\})', t).group(1)); o['det'] = pyd(re.search(r'first track \(dotted\) (\{.*?\}) ·', t).group(1))
    o['conf'] = pyd(re.search(r'confirmed \(solid\) (\{.*?\})\n', t).group(1)); o['walk'] = float(re.search(r'starts walking at ([\d.]+)', t).group(1))
    o['hides'] = pyd(re.search(r'out of sight after first seen: (\[.*?\]) ·', t).group(1)); o['gaps'] = pyd(re.search(r'last seen, seen again\): (\[.*?\])\n', t).group(1))
    o['yield'] = pyd(re.search(r'first yield (\{.*?\}|None)', t).group(1)); o['contacts'] = int(re.search(r'contacts (\d+)', t).group(1))
    o['ring'] = round(o['conf']['t'] - o['det']['t'], 2); return o

rows = []
def check(lesson, label, cause, obs_cond):
    """obs_cond(seed) -> (observation text, ok)"""
    res = [obs_cond(s) for s in SEEDS]
    rows.append((lesson, label, cause, [r[0] for r in res], all(r[1] for r in res)))
S = SEEDS
# 01
check('01', 'Run L1: the whole loop', 'The path turns sharply; the robot needs a moment to swing round.',
      lambda s: (lambda d: (f"cte {d['cteCorner']} after a goal, {d['cteStraight']} elsewhere; {d['plans']} plans, replans {d['replans'] or 'none'}; pose error {d['poseErr']}",
                            d['cteCorner'] >= 0.4 and d['cteStraight'] <= 0.05 and d['plans'] == 4 and not d['replans'] and d['poseErr'] == 0))(dyn('01 L1', s)))
check('01', 'The same loop among shelves (L2)', 'A straight line to each goal would run into a shelf.',
      lambda s: (lambda p, q: (f"straight legs blocked {p['legsBlockedN']}/4; goal 1 path {p['paths'][0]['len']} m vs {q['paths'][0]['len']} m on L1; pose error {dyn('01 L2', s)['poseErr']}",
                               p['legsBlockedN'] == 4 and p['paths'][0]['len'] < q['paths'][0]['len'] and dyn('01 L2', s)['poseErr'] == 0))(plan('01 L2', s), plan('01 L1', s)))
# 02
check('02', 'Dead reckoning on noisy wheels', 'The robot steers by its estimate, so it never sees the gap.',
      lambda s: (lambda w: (f"believed lap within {w['estDev'][1]} m of the rectangle (rms {w['estDev'][0]}), true lap up to {w['trueDev'][1]} m off (rms {w['trueDev'][0]}); error peak {w['peak']} m",
                            w['estDev'][1] <= 0.3 and w['trueDev'][0] >= 0.7 and w['peak'] >= 3))(loc('02 DR', s)))
check('02', 'Calibrated wheels', 'Random noise still adds up, and nothing outside the robot corrects it.',
      lambda s: (lambda w: (f"error peak {w['peak']} m with bias ×0; believed lap within {w['estDev'][1]} m of the rectangle; true lap rms {w['trueDev'][0]} m off",
                            w['peak'] >= 2.5 and w['estDev'][1] <= 0.3 and w['trueDev'][0] >= 0.7))(loc('02 calibrated', s)))
# 03
check('03', 'EKF with beacons', 'Beacon readings every 0.2 s keep pulling the estimate back.',
      lambda s: (lambda w, d: (f"error peak {w['peak']} m (dead reckoning {d['peak']} m), rms {w['rms']} m, never 0; a beacon in reach in {w['win']['cov'][0]} of {w['win']['cov'][0]} windows",
                               w['peak'] <= 0.11 and w['rms'] > 0 and w['win']['gap'][0] == 0 and d['peak'] >= 3))(loc('03 EKF', s), loc('02 DR', s)))
check('03', 'Beacon reach 3 m', 'With no beacon in reach, the filter is just dead reckoning.',
      lambda s: (lambda w: (f"no beacon in reach: error rose in {int(100*w['win']['gap'][2])} % of 1 s windows (mean {w['win']['gap'][1]:+.0f} cm); beacon coming into reach: mean {w['win']['enter'][1]:+.0f} cm, rose in {int(100*w['win']['enter'][2])} %; in reach through a turn: mean {w['win']['covTurn'][1]:+.0f} cm",
                            w['win']['gap'][2] >= 0.6 and w['win']['gap'][1] > 0 and w['win']['enter'][1] < 0 and w['win']['enter'][2] <= 0.4 and abs(w['win']['covTurn'][1]) <= 2))(loc('03 reach3', s)))
# 04
check('04', 'EKF: the band and the error', "The filter's noise model matches reality, so its band is honest.",
      lambda s: (lambda w: (f"error inside the band {int(100*w['inside'])} % of the time; band top edge {w['band']} cm on average",
                            0.9 <= w['inside'] <= 0.99 and w['band'] <= 6))(loc('04 EKF band', s)))
check('04', 'Bias ×3, the filter not told', 'The filter does not know the extra bias; its band stays narrow.',
      lambda s: (lambda w, b: (f"inside the band {int(100*w['inside'])} % (was {int(100*b['inside'])} %); band {w['band']} cm (was {b['band']} cm); error peak {w['peak']} m",
                              w['inside'] <= 0.8 and b['inside'] - w['inside'] >= 0.15 and abs(w['band'] - b['band']) <= 1 and w['peak'] <= 0.12))(loc('04 bias x3', s), loc('04 EKF band', s)))
# 05
def c05a(s):
    r = per_rows('05 map', s); r10 = next(x for x in r if x['t'] == 10); trk, rep, em = per_paths('05 map', s)
    return (f"Floor seen {r10['floor']} % at 10 s, {r[-1]['floor']} % at 80 s; map precision {r10['prec']} at 10 s; largest pose error {em} m",
            r10['floor'] in (32, 33, 34) and r10['prec'] >= 0.98 and r[-1]['floor'] >= 95 and em <= 0.12)
check('05', 'Map the building', "The lidar only maps cells its beams reach from the robot's position.", c05a)
def c05b(s):
    trk, rep, em = per_paths('05 map', s); nb = sum(1 for r in rep if 'path blocked' in r[1]); head = per_head('05 map', s)
    return (f"first path {trk[0][1]} m, {trk[0][2]} m through unknown cells; {nb} Replan (path blocked); largest pose error {em} m; confirmed tracks {re.search(r'confMax (\d+)', head).group(1)}",
            trk[0][2] >= 3 and nb >= 2 and em <= 0.12 and re.search(r'confMax (\d+)', head).group(1) == '0')
check('05', 'Hide the true map', 'The planner treats grey, unknown cells as free.', c05b)
# 06
def c06a(s):
    p, d = plan('06 no band', s), plan('06 default', s)
    return (f"paths' closest approach {min(x['minClr'] for x in p['paths'])} m (band: {min(x['minClr'] for x in d['paths'])} m), inside the tint {sum(x['inBand'] for x in p['paths'])} m; Wall clearance {p['minObs']} m (band: {d['minObs']} m); collisions {p['coll']}",
            sum(x['inBand'] for x in p['paths']) == 0 and p['minObs'] <= 0.1 and p['coll'] == 0 and min(x['minClr'] for x in p['paths']) < min(x['minClr'] for x in d['paths']))
check('06', 'No band', 'The cheapest path is the shortest one, and it hugs the collars.', c06a)
def c06b(s):
    d, p = plan('06 default', s), plan('06 no band', s)
    return (f"every path crosses the tint ({', '.join(str(x['inBand']) for x in d['paths'])} m); mission {d['t']} s vs {p['t']} s without a band; collisions {d['coll']}",
            all(x['inBand'] > 0 for x in d['paths']) and d['t'] > p['t'] and d['coll'] == 0)
check('06', 'The default band, 0.6 m', 'The band is a cost the planner can pay, not a wall.', c06b)
# 07
def c07a(s):
    p = plan('07 eps1', s); sd = [x['side'] for x in p['paths']]; free = 35960
    return (f"closed cells per leg {[x['closed'] for x in sd]}; beyond 1.5 m of the path {[x['off15'] for x in sd]}; the largest search closes {round(100*sd[3]['closed']/free)} % of the free cells",
            min(x['closed'] for x in sd) >= 1000 and all(x['off15'] > 0 for x in sd) and sd[3]['closed'] / free < 0.3)
check('07', 'A*, ε = 1', 'A* must rule out cheaper routes through the side aisles first.', c07a)
def c07b(s):
    p, q = plan('07 eps3', s), plan('07 eps1', s); sd = [x['side'] for x in p['paths']]; se = [x['side'] for x in q['paths']]
    rel = max(abs(a - b) / b for a, b in zip(p['lens'], q['lens']))
    return (f"legs 3 and 4: {sd[2]['closed']} and {sd[3]['closed']} cells (ε=1: {se[2]['closed']} and {se[3]['closed']}), {sd[2]['off15']} and {sd[3]['off15']} beyond 1.5 m of the path; lengths within {round(100*rel,1)} % of ε=1",
            sd[2]['off15'] == 0 and sd[3]['off15'] == 0 and sd[2]['closed'] * 5 < se[2]['closed'] and sd[3]['closed'] * 5 < se[3]['closed'] and rel < 0.05)
check('07', 'A*, ε = 3', 'Heading straight for the goal is nearly always right on these legs.', c07b)
# 08, 09
check('08', 'Short lookahead, 0.2 m', 'A short lookahead steers stiffly at the line, and nothing delays it.',
      lambda s: (lambda a, b: (f"cte max {a['cteMax']} m, rms {a['cteRMS']}; mission {a['t']} s vs {b['t']} s with the long lookahead; {a['plans']} plans, same as the long run's first {b['plans']}",
                               a['cteMax'] <= 0.12 and a['plans'] == 4 and abs(a['t'] - b['t']) <= 0.3))(dyn('08 short', s), dyn('08 long', s)))
check('08', 'Long lookahead, 2 m', 'It aims 2 m ahead, so it turns late and swings wide.',
      lambda s: (lambda a: (f"cte up to {a['cteCorner']} m within 4 s after a goal; steering peak {a['wkMax']} rad/s (limit 1.8, time beyond 1.5: {a['wk15Pct']} %); pose error {a['poseErr']}",
                            a['cteCorner'] >= 0.9 and a['wkMax'] < 1.5 and a['poseErr'] == 0))(dyn('08 long', s)))
check('09', 'Short lookahead, 0.2 s of delay', 'The delay is about twice what this stiff loop can absorb.',
      lambda s: (lambda a, b: (f"steering flips {a['wkFlips']} (no delay: {b['wkFlips']}), beyond 1.5 rad/s {a['wk15Pct']} % of the time; {a['plans']} plans, replans {a['replans'] or 'none'}",
                               a['wkFlips'] >= 50 and b['wkFlips'] <= 2 and a['plans'] == 4 and not a['replans']))(dyn('09 short+delay', s), dyn('09 short nodelay', s)))
def c09b(s):
    a, n = dyn('09 long+delay', s), dyn('09 long nodelay', s)
    return (f"steering flips {a['wkFlips']}, peak {a['wkMax']} rad/s; mission {a['t']} s (no delay {n['t']} s)", a['wkFlips'] == 0 and a['wkMax'] <= 1.3 and abs(a['t'] - n['t']) <= 1)
check('09', 'Long lookahead, same delay', 'It can absorb 0.63 s of delay, far more than 0.2 s.', c09b)
# the Analyze numbers are seed-free: one line each
an = [pyd(l) for l in sec['measure_dyn.py'].split('\n') if l.strip().startswith("{'v0'")]
an_ok = (an[0]['stable'] is False and abs(0.2 + an[0]['DM'] - 0.105) < 0.005 and an[1]['stable'] and abs(0.2 + an[1]['DM'] - 0.63) < 0.01)
# 10
def c10a(s):
    j = SAF[('10 Speed planning', s)]; rad = per_rad('10 speed', s); turn = next(t for t in rad['turns'] if t[0] == 50)
    ct = float(re.match(r'([\d.]+)s', j['ev'][0]).group(1))
    return (f"{j['yields']} yields, {j['ped']} contact at {ct} s ({j['ev'][0].split('s ', 1)[1]}); the track took {turn[1]} s to follow the turn at 50 s ({turn[3]} m away, walking toward the robot, cos {turn[2]}); in-view people untracked {rad['aheadUntracked']}",
            j['yields'] >= 4 and j['ped'] == 1 and 51 <= ct <= 52 and 0.6 <= turn[1] <= 0.9 and turn[2] < -0.9 and (rad['aheadUntracked'] or 0) <= 0.03 and float(j['ev'][0].split()[2]) <= 1.12)
check('10', 'Speed planning', 'The tracker is slow to see a turn, and slowing cannot dodge.', c10a)
def c10b(s):
    j = SAF[('10 Ignore the people', s)]; k = SAF[('10 Speed planning', s)]; rad = per_rad('10 ignore', s); head = per_head('10 ignore', s)
    sp = [float(e.split()[2]) for e in j['ev']]; t1 = float(j['ev'][0].split('s ')[0]); t0 = float(k['ev'][0].split('s ')[0])
    return (f"{j['yields']} yields, {j['ped']} contacts at {', '.join(str(x) for x in sp)} m/s, first at {t1} s (speed-planning run: {t0} s); tracked {re.search(r'confMax (\d+)', head).group(1)} people at once, in-view people untracked {rad['aheadUntracked']}",
            j['yields'] == 0 and j['ped'] == 3 and min(sp) >= 1.3 and abs(t1 - t0) <= 0.5 and (rad['aheadUntracked'] or 0) <= 0.03)
check('10', 'Ignore the people', 'No one steps aside, and the robot never yields.', c10b)
# 11
check('11', 'In the open', 'Nothing blocks the beams, so the lidar sees them at full reach.',
      lambda s: (lambda o: (f"dotted ring at {o['det']['t']} s, {o['det']['d']} m away; solid at {o['conf']['t']} s; walk starts {o['walk']} s ({round(o['walk']-o['conf']['t'],1)} s later); contacts {o['contacts']}",
                            o['det']['d'] >= 7.5 and o['walk'] - o['conf']['t'] >= 4 and o['contacts'] == 0))(occl('In the open', s)))
check('11', 'Behind a pillar', 'The tracker keeps guessing their walking speed while no hits come back.',
      lambda s: (lambda o: (f"no hits {o['gaps']}; out of sight {o['hides'][0]['dur']} s, the same track id {o['hides'][0]['id']} kept, new rings started {len(o['hides'][0]['newIds'])}; contacts {o['contacts']}",
                            o['gaps'] == [[11.75, 12.25]] and o['hides'][0]['kept'] and not o['hides'][0]['newIds'] and o['contacts'] == 0))(occl('Behind a pillar', s)))
check('11', 'Out from behind a shelf', 'It first saw them 2.1 m away, too late to stop.',
      lambda s: (lambda o, p: (f"first hit {o['hit']['t']} s at {o['hit']['d']} m; ring dotted to solid in {o['ring']} s (open room {p['ring']} s); walk starts {o['walk']} s as in the open room ({p['walk']} s); contacts {o['contacts']}",
                              2.0 <= o['hit']['d'] <= 2.2 and o['ring'] == p['ring'] and o['walk'] == p['walk'] and o['contacts'] == 1))(occl('Out from behind a shelf', s), occl('In the open', s)))

print('Measured at seeds', ', '.join(map(str, SEEDS)), '- every Try pressed with its own cfg and a "seed" override.')
print('Analyze this loop (seed-free), 0.2 m lookahead with 0.2 s latency: stable', an[0]['stable'], ', delay margin', round(0.2 + an[0]['DM'], 3), 's in all; 1 m lookahead: stable', an[1]['stable'], ', margin', round(0.2 + an[1]['DM'], 3), 's:', 'ok' if an_ok else 'FAIL')
print()
ok_all = an_ok
for lesson, label, cause, obs, ok in rows:
    ok_all &= ok
    print(f"[{lesson}] {label}\n  right cause: {cause}\n  seeds checked: {', '.join(map(str, SEEDS))}")
    for s, o in zip(SEEDS, obs): print(f"    seed {s}: {o}")
    print('  verdict:', 'holds at all five seeds' if ok else 'FAILS')
print(f"\n{len(rows)} Tries, {sum(1 for r in rows if r[4])} hold at all five seeds.")
sys.exit(0 if ok_all and len(rows) == 23 else 1)
