"""
Persona agents that play the level (obstacle generator evaluation).

The level is turned into a graph of standing spots: (column, surface row) for the
ground and for floating platforms.  Edges are walks (same row, next column) and
jumps limited by Tux's jump reach.  Each persona is a Dijkstra search over that
graph with its own step costs (procedural personas in the style of
Holmgard et al. 2014 and Liapis et al. 2015), then the chosen path is replayed to record what happened.

Rules (deliberately simple and documented, so results are explainable):
  * walking into a spot with an enemy = damage; landing on it from a jump =
    stomp (enemy defeated), except un-stompable enemies, which always hurt
  * a spot with spikes on it = damage
  * a coin is collected if the path passes its column within 4 rows above
    the standing spot (Tux can jump up and grab it)
  * the level is finished if a path reaches the finish column
"""
import heapq

JUMP_UP = 4          # max rise in tiles
JUMP_DX = 7          # max horizontal reach in columns (running jump clears a 6-tile pit)
RISKY_PIT = 4        # a jump over a pit this wide (or spikes, or a rise >= 3) is risky
UNSTOMPABLE = {"spiky", "stalactite", "short_fuse", "flame", "iceflame", "ghostflame",
               "kugelblitz", "dart", "dartrap"}
COIN_REACH = 4


class LevelGraph:
    def __init__(self, layout):
        self.L = layout
        self.spots = {}                                  # (x, r) -> True
        for x, r in enumerate(layout.ground):
            if r is not None:
                self.spots[(x, r)] = True
        for ix, ir, iw in layout.islands:
            for x in range(ix, ix + iw):
                self.spots[(x, ir)] = True
        self.by_col = {}
        for (x, r) in self.spots:
            self.by_col.setdefault(x, []).append(r)
        spikes = set(map(tuple, layout.spikes))
        self.spiky = {s for s in self.spots if (s[0], s[1] - 1) in spikes or s in spikes}
        self.enemy_at = {}
        for e in layout.enemies:
            if e.flying:
                # a flyer threatens standing spots just below it
                for (x, r) in self.spots:
                    if abs(x - e.x) <= 1 and 0 <= r - e.row <= 3:
                        self.enemy_at.setdefault((x, r), e)
            else:
                for dx in (-1, 0, 1):
                    s = (e.x + dx, e.row)
                    if s in self.spots:
                        self.enemy_at.setdefault(s, e)
        self.coins = {}
        for cx, cr in layout.coins:
            self.coins.setdefault(cx, []).append(cr)
        for b in layout.bonus:
            self.coins.setdefault(b.x, []).append(b.row)
        self.ceiling = layout.ceiling

    def headroom(self, x, r):
        return self.ceiling is None or self.ceiling[x] < r - 1

    def moves(self, s):
        x, r = s
        if (x + 1, r) in self.spots:
            yield (x + 1, r), "walk", 1
        if (x - 1, r) in self.spots:
            yield (x - 1, r), "walk", 1
        for dx in range(-JUMP_DX - 3, JUMP_DX + 4):
            if dx == 0:
                continue
            for r2 in self.by_col.get(x + dx, ()):
                rise = r - r2
                if rise > JUMP_UP:
                    continue
                reach = JUMP_DX - (1 if rise >= 2 else 0) + (max(0, -rise) // 2)
                if abs(dx) > min(reach, JUMP_DX + 3):
                    continue
                if abs(dx) == 1 and r2 == r:
                    continue                         # that's a walk
                if not self.headroom(x + dx, r2):
                    continue
                yield (x + dx, r2), "jump", abs(dx)

    def coins_near(self, x, r):
        return sum(1 for cr in self.coins.get(x, ()) if 0 <= r - cr <= COIN_REACH)


def risky(g, a, b, how):
    if how != "jump":
        return False
    lo, hi = sorted((a[0], b[0]))
    pit = sum(1 for x in range(lo + 1, hi) if g.L.ground[x] is None)
    over_spikes = any((x, r) in g.spiky for x in range(lo + 1, hi) for r in g.by_col.get(x, ()))
    return pit >= RISKY_PIT or over_spikes or a[1] - b[1] >= 3


def _event(graph, node, how):
    e = graph.enemy_at.get(node)
    if e is None:
        return None
    if how == "jump" and e.type not in UNSTOMPABLE:
        return "stomp"
    return "hit"


PERSONAS = {
    # name: step cost(graph, frm, to, how, dist)
    "rusher": lambda g, a, b, how, d: d + (0.3 if how == "jump" else 0)
                                       + (3 if _event(g, b, how) == "hit" else 0)
                                       + (3 if b in g.spiky else 0),
    "cautious": lambda g, a, b, how, d: d + (1 if how == "jump" else 0)
                                         + (60 if _event(g, b, how) else 0)
                                         + (100 if b in g.spiky else 0)
                                         + (8 if risky(g, a, b, how) else 0),
    "collector": lambda g, a, b, how, d: d + (0 if g.coins_near(*b) else 1.5)
                                          + (6 if _event(g, b, how) == "hit" else 0)
                                          + (20 if b in g.spiky else 0),
    "fighter": lambda g, a, b, how, d: d + (0 if _event(g, b, how) == "stomp" else 1.2)
                                        + (6 if _event(g, b, how) == "hit" else 0)
                                        + (20 if b in g.spiky else 0),
}


def play(layout, persona):
    """Run one persona; returns a dict of recorded measures."""
    g = LevelGraph(layout)
    cost_fn = PERSONAS[persona]
    start = tuple(layout.spawn)
    if start not in g.spots:
        start = min(g.spots, key=lambda s: abs(s[0] - start[0]) + abs(s[1] - start[1]))
    dist, prev = {start: 0.0}, {start: None}
    pq = [(0.0, start)]
    goal = None
    while pq:
        c, s = heapq.heappop(pq)
        if c > dist.get(s, 1e18):
            continue
        if s[0] >= layout.finish_x:
            goal = s
            break
        for t, how, d in g.moves(s):
            nc = c + cost_fn(g, s, t, how, d)
            if nc < dist.get(t, 1e18):
                dist[t], prev[t] = nc, (s, how, d)
                heapq.heappush(pq, (nc, t))
    finished = goal is not None
    end = goal or max(dist, key=lambda s: s[0])
    path = []
    s = end
    while prev[s] is not None:
        p, how, d = prev[s]
        path.append((p, s, how, d))
        s = p
    path.reverse()

    jumps = [d for _, _, how, d in path if how == "jump"]
    risky_n = sum(1 for a, b, how, d in path if risky(g, a, b, how))
    hits = stomps = spike_hits = 0
    defeated, coins_got = set(), set()
    visited_cols = set()
    for a, b, how, d in path:
        ev = _event(g, b, how)
        e = g.enemy_at.get(b)
        if ev == "stomp" and id(e) not in defeated:
            stomps += 1
            defeated.add(id(e))
        elif ev == "hit" and id(e) not in defeated:
            hits += 1
        if b in g.spiky:
            spike_hits += 1
        lo, hi = sorted((a[0], b[0]))
        for x in range(lo, hi + 1):
            for cr in g.coins.get(x, ()):
                if 0 <= max(a[1], b[1]) - cr <= COIN_REACH:
                    coins_got.add((x, cr))
            visited_cols.add(x)
    total_coins = sum(len(v) for v in g.coins.values())
    damage = hits + spike_hits
    return {
        "persona": persona,
        "finished": int(finished),
        "progress": round(end[0] / max(1, layout.finish_x), 3),
        "path_tiles": sum(d for *_, d in path),
        "jumps": len(jumps),
        "longest_jump": max(jumps, default=0),
        "risky_jumps": risky_n,
        "enemy_hits": hits,
        "spike_hits": spike_hits,
        "damage": damage,
        "survives": int(finished and damage <= 2),     # small Tux + one power-up
        "enemies_stomped": stomps,
        "enemies_defeated_pct": round(100 * stomps / max(1, len(layout.enemies)), 1),
        "coins_pct": round(100 * len(coins_got) / max(1, total_coins), 1),
    }


def enjoyment(r):
    """Per-persona enjoyment score 0..1 (deck slide 39): what each persona wants."""
    if not r["finished"]:
        return 0.0
    p = r["persona"]
    if p == "rusher":
        # a rusher wants an uninterrupted run, so every enemy on the path and every hit costs
        interruptions = r["enemies_stomped"] + r["enemy_hits"]
        return max(0.0, 1 - 0.15 * r["damage"] - 0.03 * interruptions)
    if p == "cautious":
        return max(0.0, 1 - 0.25 * r["damage"] - 0.05 * r["risky_jumps"])
    if p == "collector":
        return r["coins_pct"] / 100 * max(0.0, 1 - 0.15 * r["damage"])
    if p == "fighter":
        return r["enemies_defeated_pct"] / 100 * max(0.0, 1 - 0.15 * r["damage"])
    return 0.0
