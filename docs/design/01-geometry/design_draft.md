# Step 1, geometry: the drive base as real parts

*   **Author:** Elephant (Claude), for Diego
*   **Status:** Draft, in Goldfish review (EGM stages 5 to 9, consolidated
    flow). Approved version will move to `docs/design/01-geometry.md`.
*   **Date:** 2026-12-03
*   **Inputs:** [brainstorm_intake.md](brainstorm_intake.md) (context, spike,
    the owner's four brainstorm answers),
    [concepts_brief.md](concepts_brief.md) (eight Goldfish reviews and the
    owner's four decisions), [architecture.md](../../architecture.md) (shared
    contracts this step extends).

--------------------------------------------------------------------------------

## Overview

Today `drivebase.2wd` is a list of part counts. Nothing says where any part
sits, so nothing can check whether the robot can be built. Step 1 gives the
drive base and one sensor module real positions, built from real LEGO part
geometry, and adds checks that read those positions: is every intended joint
held by a pin or an axle, do two parts occupy the same space, do two gears
mesh. The result is a `model.mpd` file that an LDraw viewer opens and the
owner recognises as a drive base built from the 31313 kit, plus a validator
that approves it and rejects deliberately broken copies, naming the part and
the hole.

The step also prepares the learning loop for what comes in step 3: geometry
findings use the shared finding format, and only the findings the LLM can act
on ever reach it or its lessons.

## The Problem

Three things are wrong or missing today.

1.  **No geometry.** Modules declare part counts by hand. The inventory check
    compares counts against a kit list that was written from memory. Nobody,
    human or code, can see the robot, and no check can catch two parts in the
    same place or a pin that holds nothing.
2.  **A wrong gear rule.** The validator, the prompt and the part catalog use
    `(t1 + t2) / 32` studs for the distance between meshing gears. The real
    Technic rule is `(t1 + t2) / 16` (a 12-tooth and a 36-tooth gear sit 3
    studs apart, not 1.5). Every past run that tripped this check wrote a
    wrong lesson into `.bob/trace.jsonl`, and `Lessons` will keep putting it
    in front of the LLM.
3.  **A loop that cannot tell whose mistake a finding is.** `Lessons` counts
    every error that has a hint, and the loop retries on every error. A bug in
    a module's own placement is not something the LLM can fix, so it would
    burn all six attempts and teach a lesson that does nothing.

The proposed solution: a small `geometry/` package of pure-Python types and
checks; a committed table of per-part geometry (connectors and collision
boxes) extracted once from the LDraw and LDCad shadow libraries with
pyldraw3; a `place()` function on modules that writes part positions and the
joints it intends; and a route on every finding that sends module bugs to the
module author instead of to the LLM.

## Goals

*   **G1. A viewable drive base.** `bob validate examples/reference.json
    --out out/reference` writes `out/reference/model.mpd` with no LLM call and
    no API key. The file opens in BrickLink Studio on the owner's Mac, and the
    owner confirms once, by eye, that it is a two-wheel drive base with the
    EV3 brick, two large motors, a rear caster and an IR sensor on top.
*   **G2. Real parts only.** Every part in that file is in the real 31313
    inventory, imported from one pinned source and committed.
*   **G3. Approval.** The validator returns no hard finding for the reference
    spec, and the library-backed acceptance test on the owner's machine agrees
    with the committed geometry table.
*   **G4. Rejection with location.** Three broken copies are rejected, each
    finding naming the instance, the part and, where there is one, the hole:
    a pin removed (`GEOM_CONNECTION_MISSING`), a part pushed into another
    (`GEOM_COLLISION`), and two gears at the wrong distance on a separate
    two-gear model (`GEOM_GEAR_MESH`).
*   **G5. The right audience for each finding.** Findings from inside one
    module are routed to the module author: the proposer never sees them,
    `Lessons` never counts them, and the loop stops at once instead of
    retrying.
*   **G6. The gear rule fixed everywhere at once,** with lessons from before
    the fix ignored.
*   **G7. Tests that run in the cloud.** Every geometry check runs from
    committed files, so the sessions that write the code can run the tests. The
    owner's local run with the full libraries stays the acceptance check.

## Non-Goals

*   A physical build.
*   Design iteration: the LLM learning from geometry findings is step 3. Step
    1 only makes sure the findings already have the right shape and route.
*   Geared drive bases. The reference is direct drive (owner's decision 4);
    the gear rule is tested on a separate two-gear model.
*   Placing modules other than `drivebase.2wd` and `sensor.ir_front`. The
    other library modules keep their hand-written part counts and get a
    warning that they were not placed.
*   Extracting the loop engine and check registry that
    [architecture.md](../../architecture.md#how-the-step-design-docs-hang-off-this-one)
    lists for step 1. This doc defers it, as architecture.md allows; step 1
    adds only `rules_version` and `checks_run` to the trace.
*   Cable reach and cable choice. They need routed cable lengths, which come
    with the build planner (`BUILD_CABLE`, step 5).
*   Retention (an axle stopped at both ends) and rigidity (a link held by two
    pins). Both are listed under Future Improvements.
*   Angled sockets (45°, triangle liftarms, turntables). Step 1 sockets are
    axis-aligned; the pose type is written so angles can be added.
*   CI. Geometry tests run on the owner's machine and in cloud sessions from
    committed data; a CI job comes later (owner's answer 3).
*   Renaming the project to Botspawn. That happens after step 1.

## Open Questions

*   **Q1. Source and terms for the real 31313 inventory.** The plan imports
    the set's parts list from Rebrickable's public CSV downloads (the
    `inventories`, `inventory_parts` and `parts` files, plus LDraw ids from
    the `part_relationships` and external-id data), pinned by download date
    and SHA-256. Before committing the result, the implementer reads
    Rebrickable's terms for those downloads and records them in
    `data/inventories/NOTICE.md`. If the terms do not allow a committed
    derivative, the fallback is LEGO's own parts list printed at the back of
    the 31313 building instructions, typed in by hand and checked twice.
    This must be settled in implementation stage 2, before the drive base's
    part list is changed.
*   **Q2. Does 31313 contain the caster and wheels the module uses?** The
    caster `32474` + `92911` and the wheel `56145c02` were chosen from the seed
    inventory, which was written from memory. The import in stage 2 answers
    this. If a part is missing, stage 2 picks the closest part the set has
    (for example a smooth beam skid instead of a ball caster) and records the
    change here.
*   **Q3. Viewer.** G1 names BrickLink Studio because it runs on macOS and
    opens `.mpd` files. If the owner prefers another viewer, the only change
    is the README line that says which one to use.

## Critical User Journeys (CUJs)

### CUJ 1: The owner looks at the drive base once

*   **Given**: the repository checked out on the owner's Mac, `uv sync
    --extra geometry` run once, and BrickLink Studio installed.
*   **When**: the owner runs `bob validate examples/reference.json --out
    out/reference`.
*   **Then**: the command prints `OK` and the list of checks that ran; it
    writes `model.mpd`, `bom.json` and `findings.json` to `out/reference/`;
    `model.mpd` opens in Studio as one model with the drive base and the IR
    sensor as two sub-models; the owner says whether it looks right. This is a
    one-time sign-off. Later changes are covered by the tests.

### CUJ 2: A broken model is rejected and the finding says where

*   **Given**: a copy of `out/reference/model.mpd` with one pin line deleted
    (by hand, or by the test that builds the same copy).
*   **When**: `bob check broken.mpd`.
*   **Then**: exit code 1 and a line such as `ERROR GEOM_CONNECTION_MISSING
    [drive]: joint drive/beam_left hole 3 to drive/motor_left hole 1 has no
    pin (drive/pin_07 missing)`. The finding's `location` field holds the
    instance, both parts, the hole index and the position in LDU, so a test
    asserts on fields, not text.

### CUJ 3: The designer only hears what it can fix

*   **Given**: a scripted proposer whose spec puts `sensor.ir_front` on
    `drive.top` twice.
*   **When**: the design loop runs.
*   **Then**: `SOCKET_CROWDED` (route `designer`) goes back to the proposer and
    into the trace, and `Lessons` counts it. A module bug, simulated in a test
    by a `place()` that leaves out a pin, produces `GEOM_CONNECTION_MISSING`
    with route `module_author`: the loop stops after that attempt with
    `stopped_reason="module_fault"`, the trace records it, and `Lessons`
    ignores it.

### CUJ 4: A cloud session changes geometry code and runs the tests

*   **Given**: a cloud session with no access to library.ldraw.org.
*   **When**: it runs `pytest`.
*   **Then**: every geometry test that reads `data/geometry/parts.json` runs and
    passes or fails for real. Only the tests marked `ldraw_library` (the ones
    that compare the committed table against the full libraries) are skipped,
    and the skip message names the missing path and says the owner's local run
    is the acceptance check.

### CUJ 5: The owner refreshes the part data after a library update

*   **Given**: a new LDraw release or shadow-library commit worth adopting.
*   **When**: the owner edits the pins in `data/geometry/lock.json`, runs `bob
    geometry setup`, then `bob geometry extract`, then `bob geometry accept`.
*   **Then**: `parts.json` is regenerated, `pytest` runs in full, and
    `data/geometry/acceptance.json` records the date and versions. The owner
    commits the three files; the diff shows exactly which parts changed.

## Technical Plan (Architecture)

### Where the pieces sit

```text
 data/geometry/parts.json  ◄── bob geometry extract ◄── pyldraw3 + LDraw library
 (committed, ~15 parts)                                  + LDCad shadow library
        │                                                + data/overrides/ev3.json
        │  read by (pure Python, no pyldraw3)            (owner's machine only)
        ▼
 geometry/  ──────────────────────────────────────────────────────────────┐
   pose.py     Pose, 24 rotations, compose, inverse                       │
   types.py    Connector, PartGeometry, PlacedPart, Joint, GearMesh,      │
               SubModel, Assembly, Location                               │
   table.py    load parts.json, fingerprint                               │
   seat.py     place a part by one of its connectors                      │
   assemble.py sub-models at socket poses -> one Assembly                 │
   checks.py   joints, unconnected, collisions, gears, not placed         │
   mpd.py      write and read model.mpd with !BOB meta lines              │
   extract.py  pyldraw3 adapter, imported lazily (owner's machine)        │
        ▲                                                                 │
        │ place(params) -> SubModel                                       │
 modules/library.py: drivebase.2wd, sensor.ir_front                       │
        │                                                                 │
        ▼                                                                 ▼
 validators/base.py: resolve_spec -> ResolvedSpec(+assembly) -> validate -> findings
        │
        ▼
 loop.py: proposer sees route=designer only; stop on module_author;
          trace gets rules_version, checks_run, geometry_fingerprint
```

### Units, frame and poses

*   **Units.** Inside `geometry/` and in every placed artifact, LDraw units
    (LDU): 1 stud = 20 LDU = 8 mm; a half stud = 10 LDU. Plate and brick
    heights (8 and 24 LDU) do not occur in step 1, because 31313 is studless.
    Module parameters the LLM sees are in studs or named choices. The
    constants live in `geometry/units.py`; architecture.md's `core/units.py`
    is created when a second package needs them.
*   **Frame.** LDraw's axes, unchanged: right-handed, −Y up, −Z toward the
    robot's front. The simulator converts to its own frame in step 4 with a
    proper rotation (determinant +1); a mirror would swap left and right
    motors and their ports.
*   **Pose.** An integer position `(x, y, z)` in LDU and a rotation that is
    one of the 24 axis-aligned proper rotations, stored as an index into a
    fixed table and exposed as an exact integer 3×3 matrix. Composition and
    inversion are exact, so there is no float noise and equality is equality.
    Every part, socket and mount in step 1 fits this type. When step 2 or 3
    needs an angled part, `Pose` gains a float form and the checks gain the
    one tolerance already defined for them (`POSE_TOLERANCE_LDU = 0.5`).
*   **Grid.** Sockets and mounts must sit on the 10 LDU grid on all three axes.
    This is checked when the `Socket` or `Mount` object is built (a pydantic
    validator), so an off-grid socket fails the module's own tests and never
    becomes a runtime finding. Part origins are not on a grid: an LDraw part's
    origin is wherever its author put it, so parts are placed by their
    connectors (see `seat` below), not by their origins.

### Per-part geometry: the committed table

`data/geometry/parts.json` holds, for each LDraw part a placed module uses
(about 15 parts in step 1):

*   `connectors`: a list, each with `kind` (`pin`, `pin_hole`, `axle`,
    `axle_hole`, `round_hole_axle_ok`, `ball`, `ball_socket`), a position in
    the part's own frame (LDU, rounded to 0.5), an axis direction, and a
    `length` along that axis. Pin holes in a beam are numbered from one end;
    the numbering is the order in this list and is what findings print.
*   `boxes`: one to four axis-aligned boxes in the part's frame that cover its
    solid volume. A straight beam has one box. An L-beam has two. The large
    motor and the brick have up to four, so their empty corners are not
    counted as solid.
*   `anchor`: the index of the connector `seat` uses by default.
*   `gear`: for gears only, `teeth`, `kind` (`spur`, `double_bevel`, `worm`)
    and the face width in LDU.
*   `source`: where each connector came from (`shadow`, `override`) and the
    hash of the input file, so a reviewer can trace any number back.

Connectors come from the LDCad shadow library through pyldraw3. The EV3
electronics, the wheels and the caster have no shadow data (spike finding),
so their connectors come from `data/overrides/ev3.json`, a file we own with
its own `schema_version`. `bob geometry extract` checks each override
connector against the official part's hole primitives (`peghole`, `axlehole`
sub-files) and refuses to write the table if an override hole does not sit on
a primitive within 0.5 LDU.

Boxes are computed by `extract` from the part's triangles: one box for the
whole part, then, for parts listed in `data/overrides/boxes.json`, the
listed split planes produce two to four boxes. The split planes are written by
hand for the few parts that need them (L-beams, motors, brick), and a test
checks that the boxes cover at least 90% of the part's triangle vertices.

`data/geometry/lock.json` pins the inputs: pyldraw3 version, the LDraw
library release and the SHA-256 of its archive, the shadow library commit, and
the SHA-256 of both override files. `table.py` exposes a
`geometry_fingerprint()` (SHA-256 of `parts.json`) that every trace attempt
and every `model.mpd` header records.

Licences: the table is derived from the LDraw library (CC BY, per the notice
in the pinned release) and the LDCad shadow library (CC BY-SA 4.0).
`data/geometry/NOTICE.md` gives both attributions and states that
`parts.json` and `overrides/` are distributed under CC BY-SA 4.0, separate
from the GPL-3.0 code.

### Placement

The module contract gains one optional function:

```text
Module.place: Callable[[dict[str, Any]], SubModel] | None
```

`place(params)` is pure Python. It reads only the committed table and never
imports pyldraw3. It returns a `SubModel`:

```text
SubModel
  module_id: str
  parts: list[PlacedPart]           # local id, ldraw id, colour, Pose
  joints: list[Joint]               # intended connections
  gears: list[GearMesh]             # gear pairs that must mesh (empty in step 1's drive base)
  allowed_contacts: list[tuple[str, str]]   # part pairs that may touch without a joint, each with a reason
  sockets: list[PosedSocket]        # Socket + Pose + slots
  mount: Pose | None                # where this module attaches, in its own frame
  devices: list[PosedDevice]        # Device + the placed part it is + a Pose for where it points
  measured: dict[str, float]        # geometry numbers measured from the placed parts
```

A `Joint` names two placed parts and one connector index on each, plus the
joining part when there is one: `Joint(a="beam_left", a_hole=3,
b="motor_left", b_hole=1, via="pin_07", kind="pin")`. Kinds: `pin`, `axle`
(locked), `turn` (axle in a round hole), `ball`. A joint is held when the
`via` part exists and its connectors coincide with both holes (positions
within `POSE_TOLERANCE_LDU`, axes parallel), or, for a direct joint with no
`via`, when the two connectors coincide and their kinds fit.

`seat(table, part_id, connector, at: Pose) -> Pose` returns the pose that
puts the given connector of a part at a target frame. Module code places a
pin by seating it in a hole, a beam by seating its hole 1 on a motor's mount
hole, and so on. Most coordinates in `place()` are then hole numbers and
grid steps, not raw LDU.

`resolve()` stays the single entry point the validators use. For a module that
has `place`, `resolve` calls it, counts parts from the placed list (one source
of truth for the bill of materials), copies `measured` into
`ResolvedModule.geometry`, and stores the `SubModel` on the new field
`ResolvedModule.placed`. For a module without `place`, nothing changes.

### The two placed modules

**`drivebase.2wd`.**

*   Parameters change. `gear_ratio` and `gear_center_distance_studs` are
    removed (direct drive only, owner's decision 4). `axle_track_mm` (a float
    from 80 to 200) is replaced by `axle_track_studs`, an integer with the
    choices `place()` can build from the kit's beams; the list is fixed in
    implementation stage 5 and each choice must pass the module tests. Specs
    that use the old parameters get `BAD_PARAMS` with a hint naming the new
    one; there are no saved user specs to migrate.
*   `measured` gives `wheel_diameter_mm` (from the wheel part), `axle_track_mm`
    (distance between the placed wheel centres), `drive_gear_ratio = 1.0` and
    `mass_g` (unchanged estimate). Codegen keeps reading the same keys, now
    measured instead of echoed, so the program and the model agree.
*   Sockets get poses: `top` (a beam face over the brick, `beam_face`, one
    slot), `rear` (`beam_face`, one slot), `front` (`front_mount`, one slot).
    Each socket frame follows the convention below.
*   The caster ball sits in its socket with a `ball` joint; the wheels sit on
    the motor hubs through an axle with `axle` joints. These pairs are not
    collisions because they are joints.

**`sensor.ir_front`** (owner's decision 1). The IR sensor, one 5-hole beam
and four pins. Its mount sits on the beam's face. It is the only module that
exercises a socket pose, the attach formula and checks between two modules in
step 1. The IR sensor (`95654c01`) needs override connectors, which the
override file has to cover anyway for the motors and brick.

### Attaching a module to a socket

Convention, stated once and tested:

*   A socket frame's +Z axis points out of its own module, away from its
    parts; its origin is the centre of the first hole the mount uses.
*   A mount frame's +Z axis points out of its own module toward the parent; its
    origin is the centre of the hole that lands on the socket's origin.
*   Attaching module B with mount M to socket S of module A, whose pose in the
    robot frame is P_A:

    ```text
    P_B = P_A ∘ S ∘ Rx(180°) ∘ inverse(M)
    ```

    `Rx(180°)` turns B's mount to face A's socket. The test that guards the
    convention: after attaching `sensor.ir_front` to `drive.top`, every IR
    sensor part has a smaller Y (higher, since −Y is up) than every brick part,
    and the sensor's mount holes coincide with the socket's holes.
*   Rotation about the socket normal is fixed by the socket: a socket may list
    up to four allowed turns (0°, 90°, 180°, 270° about its Z), each with a
    name; step 1 sockets allow one. The LLM never picks a turn in step 1.

`geometry/assemble.py` walks the spec from the root, places each instance
that has a `SubModel`, prefixes every part id with the instance id
(`drive/beam_left`) and every joint with the same prefix, and adds one
cross-module joint per mount hole (the mount's pins seat in the socket's
holes). The result is an `Assembly` on `ResolvedSpec.assembly`. Instances
without `place` are listed in `Assembly.unplaced`.

### Checks

All checks are pure functions over the `ResolvedSpec` and its `Assembly`,
registered in `DEFAULT_VALIDATORS` after the existing ones, and run only when
the earlier checks found no `UNKNOWN_MODULE`, `BAD_PARAMS` or
`ATTACH_*` error (geometry of a spec that does not resolve is noise).

| Code | Fires when | Route | Severity |
|---|---|---|---|
| `GEOM_CONNECTION_MISSING` | A declared joint is not held: the `via` part is missing, or the connectors do not coincide | `module_author` if both parts belong to one instance; `designer` for a mount joint between instances | error |
| `GEOM_UNCONNECTED` | A placed part has no path of held joints to the root module's brick | same rule | error |
| `GEOM_COLLISION` | Two placed parts' boxes overlap by more than `COLLISION_TOLERANCE_LDU = 2` on every axis, and the pair is neither joined nor in `allowed_contacts` | same rule | error |
| `GEOM_GEAR_MESH` | A declared spur pair with parallel axes is not `(t1 + t2) × 1.25` LDU apart (that is `(t1 + t2) / 16` studs), within 0.5 LDU, or the two gears' faces do not overlap along the axis by at least half the face width | same rule | error |
| `GEOM_GEAR_UNCHECKED` | A declared pair is not two parallel spur gears (a right-angle double-bevel mesh, a worm) | same rule | warning |
| `GEOM_NO_GEOMETRY_DATA` | A placed part has no entry in `parts.json` | `module_author` | error |
| `GEOM_NOT_PLACED` | An instance's module has no `place()`; its parts are not geometry-checked | `designer` | warning |
| `DESIGN_CHECK_FAILED` | Any check raised an exception; the message names the check and the exception | `module_author` | error |

Notes on the table:

*   **Why joints and not a graph alone.** Most joints in a Technic frame have
    two pins. Removing one leaves the frame connected, so reachability would
    say nothing. A declared joint names the exact hole. `GEOM_UNCONNECTED`
    stays as the backstop for a part with no held joint at all.
*   **Why no "skipped" finding.** The brief proposed `GEOM_SKIPPED` and a
    `BOB_REQUIRE_GEOMETRY` switch for when the LDraw library is absent. With
    the committed table (decision 2), the checks never depend on the library,
    so they never skip. The one gap left is a part missing from the table,
    which is `GEOM_NO_GEOMETRY_DATA`, an error.
*   **Gears in step 1.** The reference drive base has no gears. The gear check
    runs on a two-gear test model built in the test file (two 7-hole beams,
    two axles, a 12-tooth and a 36-tooth gear): at 3 studs it passes, at 1.5
    it fails with `GEOM_GEAR_MESH` naming both gears.
*   **Hints.** Every hint is a fixed template per code and route, built only
    from the module type, socket name or parameter name, so `Lessons` can
    count repeats. Part ids, hole numbers and positions go in `message` and
    `location`. Examples: `GEOM_COLLISION` between instances: "Attach
    {module_type} to another socket than {socket}." Inside one module: "Module
    bug in {module_type}: fix place()." (never shown to the LLM).
*   **One finding per mistake.** Collision findings are reported once per pair
    of parts. A missing pin produces one `GEOM_CONNECTION_MISSING` per joint
    that pin was meant to hold, and the `GEOM_UNCONNECTED` backstop is
    suppressed for parts that already have a `GEOM_CONNECTION_MISSING`.

### The finding shape

`ValidationError` gains the optional fields architecture.md proposes, plus
one, all with defaults so old traces load unchanged:

```text
stage: str = "designer"
route: str | None = None       # None means the default for the code prefix
evidence: list[str] = []       # e.g. ["model.mpd"]
location: Location | None = None
  Location: instance: str | None, parts: list[str], hole: int | None,
            at_ldu: tuple[float, float, float] | None
```

`model_config = ConfigDict(extra="forbid")`, so a misspelled field fails a
test instead of vanishing. The property `effective_route` returns `route` or
the prefix default. `module_author` is a new route value: architecture.md's
finding-format section is changed first to add it and `location`, as its
process requires.

`__str__`, which is what the LLM reads, stays the same one line. It does not
print `location`.

### The loop

Changes to `loop.py`, kept small because the engine extraction is deferred:

*   `RULES_VERSION = 1`. `Attempt` gains `rules_version: int = 0`,
    `checks_run: list[CheckRun] = []` (name, status `ran` or `failed`,
    seconds) and `geometry_fingerprint: str | None = None`. Old trace lines
    load as version 0.
*   `Lessons.rules()` counts only findings from attempts with the current
    `rules_version`, with severity `error`, a hint, and `effective_route ==
    "designer"`. Old lessons built on the /32 rule are ignored without
    touching the trace file.
*   After `validate`, if any hard finding has route `module_author`, the loop
    records the attempt and returns with `ok=False` and
    `stopped_reason="module_fault"`. The proposer's `previous_errors` only ever
    holds route-`designer` findings.
*   `run_id` becomes `run-<unix time>-<4 random hex digits>`, so two runs in
    the same second do not share an id.
*   `render_prompt`'s rules line about gear distance is removed: no LLM
    parameter sets a gear distance any more.

`validate()` wraps each check in `try/except`. An exception becomes a
`DESIGN_CHECK_FAILED` finding, the remaining checks still run, and the attempt
is still recorded. Each check's run time goes into `checks_run`.

### The gear fix, all sites at once

*   `Part.pitch_radius_studs` returns `teeth / 16` (an 8-tooth gear has a
    pitch radius of half a stud, a 24-tooth gear 1.5 studs), so the centre
    distance of a pair, the sum of the two radii, is `(t1 + t2) / 16`. The
    docstring is corrected to say both.
*   `check_gears` (`GEAR_MESH_DISTANCE`, `GEAR_DISTANCE_UNBUILDABLE`) uses
    `/ 16`. The gear-distance parameter is removed from `arm.gripper` and
    `arm.lift` too: their `resolve` computes the distance from the chosen
    ratio, so `GEAR_MESH_DISTANCE` can only fire on a module bug and is routed
    `module_author`. `GEAR_DISTANCE_UNBUILDABLE`'s hint changes from "a
    multiple of 16" to "a tooth sum that is a multiple of 8" (half-stud
    steps). The code names stay, so lesson counts are not split.
*   The two tests that assert 1.5 studs for 12:36 change to 3.
*   `rules_version` makes `Lessons` ignore the old hints.

### Inventory

*   `scripts/import_31313.py` (a one-off script, not a runtime module) reads
    the pinned source (Q1), maps each part to an LDraw id through
    `data/idmap.json`, and writes `data/inventories/31313.json` with
    `source` set to the source name, download date and SHA-256. Spare parts
    are excluded. Colour is ignored: counts are per part, summed over
    colours, because no check in step 1 needs colour; `PlacedPart.colour` is
    used only for the viewer.
*   `data/idmap.json` maps Rebrickable ids to LDraw ids where they differ
    (assemblies such as `95658c01`, variants such as `32123b`) and names the
    cables, which are inventory lines with no LDraw file and are never placed.
    The made-up ids `ev3cable25/35/50` are replaced by the real ones.
*   `load_inventory` stops raising when the inventory lists a part the catalog
    lacks. The catalog only has to cover parts that modules use; a test checks
    that every part used by any module is in the catalog, the inventory, and,
    for placed modules, the geometry table.
*   `inventory/rebrickable.py`, which architecture.md lists, is not created:
    the import runs once and its output is committed.

### Files written

*   `model.mpd`: our own writer, so the format is ours to test. Header lines
    give `0 !BOB SCHEMA 1`, the spec name, the geometry fingerprint and the
    `lock.json` versions. One `0 FILE` sub-model per instance, named
    `<instance>.ldr` (no "/" in names). Before each type-1 part line, a `0 !BOB
    ID <instance>/<part>` line; after the parts, one `0 !BOB JOINT ...` line
    per joint and `0 !BOB GEAR ...` per gear pair. Integer coordinates and
    matrices, so the file round-trips exactly through our reader.
*   `bob check model.mpd` reads that file back into an `Assembly` and runs the
    geometry checks alone. This is how a hand-edited broken copy is checked.
    A plain LDraw file without `!BOB` lines gets one warning
    (`GEOM_NOT_PLACED`) and only the collision check, since it declares no
    joints.
*   `bom.json` keeps today's shape (`total_parts()`), now derived from placed
    parts for placed modules.
*   `findings.json`: the findings as a JSON list.
*   `bob validate SPEC --out DIR` writes the three files; without `--out` it
    behaves as today. `bob design` writes `model.mpd` next to its other
    outputs on success.

### pyldraw3 and the owner's machine

pyldraw3 is imported only in `geometry/extract.py` and in tests marked
`ldraw_library`, both lazily. The `geometry` extra pins `pyldraw3==1.7.0`.

*   `bob geometry setup` downloads the LDraw release named in `lock.json` from
    library.ldraw.org, checks its SHA-256, unpacks it into
    `.bob/cache/ldraw/<release>/`, and shallow-clones the shadow library at the
    pinned commit into `.bob/cache/ldraw/shadow-<commit>/`. It is idempotent.
    `--check` only reports what is present.
*   `bob geometry extract` regenerates `data/geometry/parts.json` for every
    part used by a placed module and checks overrides against the official
    hole primitives.
*   `bob geometry accept` runs `pytest -m ldraw_library` and, if it passes,
    writes `data/geometry/acceptance.json` (date, versions, test count). The
    library-backed tests:
    *   for every part in the table, pyldraw3's connectors agree with the
        table's (count, kinds, positions within 0.5 LDU);
    *   the reference `model.mpd` loads in pyldraw3 and every declared joint
        is in pyldraw3's confirmed connections;
    *   the three broken copies are rejected by our checks and pyldraw3 agrees
        that the removed pin's holes are empty.

Only the owner's machine can run these, because library.ldraw.org is blocked
from cloud sessions. Cloud sessions cannot regenerate `parts.json`; they
can only change code that reads it.

## Alternatives Considered

### Alternative A: Call pyldraw3 from the checks at run time

*   **Pros**: no extraction step; any LDraw part works without regenerating a
    table.
*   **Cons**: the core install and every cloud session could not run the
    checks; the validator would accept a spec on one machine and reject it on
    another; `place()` would need pyldraw3 to know hole positions.
*   **Reason for Rejection**: Rejected by author, with the owner's decision 2:
    checks must behave the same everywhere and run in cloud sessions.

### Alternative B: Commit raw LDraw and shadow files instead of a derived table

*   **Pros**: no extractor to maintain; pyldraw3 could read them in the cloud.
*   **Cons**: the official parts pull in many sub-files and primitives (a motor
    references hundreds); the checks would still need pyldraw3 at run time;
    more licensed files to attribute.
*   **Reason for Rejection**: Rejected by author: the derived table is
    smaller, reviewable in a diff, and keeps pyldraw3 out of the run-time path.

### Alternative C: Build the reference by hand in Studio or LDCad and load it

*   **Pros**: a person sees and approves the shape before any code; fewer
    coordinates written in Python.
*   **Cons**: someone has to build it; a parametric axle track means splitting
    the file into pieces that code moves anyway; joints would still have to be
    declared by hand.
*   **Reason for Rejection**: Rejected by the owner (decision 3): the code
    writes the base and the owner looks once.

### Alternative D: Keep the gear-distance parameter and only fix the divisor

*   **Pros**: smallest code change.
*   **Cons**: a number the LLM chooses would contradict the gears that code
    places; two sources of truth; the parameter's maximum already forbids a
    legal ratio (20:36 needs 3.5 studs).
*   **Reason for Rejection**: Rejected by author: code places gears, so code
    computes their distance.

### Alternative E: Only checks between modules in `validate()`, checks inside a module only in module tests

*   **Pros**: the loop never sees module bugs at all.
*   **Cons**: G4 needs the validator itself to reject a broken drive base, and
    a broken `model.mpd` read by `bob check` has no module test to run.
*   **Reason for Rejection**: Rejected by author: all checks run in
    `validate()`, and the route keeps module bugs away from the LLM. Module
    tests also sweep every parameter choice, so a module bug should never
    reach a real run.

### Alternative F: Extract the loop engine and check registry now

*   **Pros**: matches architecture.md's plan; every later step plugs into it.
*   **Cons**: a refactor of `loop.py` with no second user yet; doubles the size
    of step 1.
*   **Reason for Rejection**: Rejected by author: deferred until a second
    check family arrives (step 2's kinematic checks), as architecture.md
    allows. Step 1 adds only the two trace fields the new checks need.

### Alternative G: Oriented boxes or mesh collision from the start

*   **Pros**: fewer false collisions on odd-shaped parts.
*   **Cons**: more code and a heavy dependency (trimesh or python-fcl) before
    knowing whether axis-aligned boxes split by hand are enough for 15 parts.
*   **Reason for Rejection**: Rejected by author for step 1: measure on the
    reference first. If hand-split boxes give false hits, add a finer shape for
    those parts only.

--------------------------------------------------------------------------------

## Non-Functional Requirements

*   **Performance.** `validate()` on the reference spec, with the table loaded
    once per process, takes under 1 second; a test asserts it. The collision
    check compares about 60 parts pairwise (under 2,000 pairs), each pair a
    handful of box tests.
*   **LLM tokens.** No new LLM calls. Module-author findings never reach the
    prompt; the loop stops on them instead of spending up to five more calls.
*   **Storage.** `parts.json` is expected under 200 KB. The full libraries
    (about 0.5 GB) live only in `.bob/cache/ldraw/` on the owner's machine,
    which `.gitignore` already covers through `.bob/`.
*   **Compatibility.** Old `.bob/trace.jsonl` lines load (new fields have
    defaults; a committed fixture of an old line is tested). Specs using
    `gear_ratio`, `gear_center_distance_studs` or `axle_track_mm` on the drive
    base, or the gear distance on the gripper and lift, fail with `BAD_PARAMS`
    naming the replacement. There are no saved user specs.
*   **Licensing.** Derived part data is CC BY-SA 4.0 with attribution in
    `data/geometry/NOTICE.md`; code stays GPL-3.0-or-later. pyldraw3 is
    GPL-3.0, used only in the extractor and local tests.
*   **Rollout.** The new findings are errors from the first commit. No LLM
    designer depends on them until step 3, so there is nothing to protect with
    a warning-only phase.

--------------------------------------------------------------------------------

### Additional Resources

*   [architecture.md](../../architecture.md): shared finding format, package
    layout, step table.
*   [designer.md](../../designer.md): module contract and the "LLM composes,
    code places" principle.
*   [prior-art.md](../../prior-art.md): pyldraw3, LDCad shadow library,
    Rebrickable, licences.
*   [spikes/01-geometry-pyldraw3/README.md](../../../spikes/01-geometry-pyldraw3/README.md):
    what pyldraw3 did and did not show without the LDraw library.

### Future Improvements

*   **Retention and rigidity warnings**: an axle needs a stop at both ends; a
    rigid link needs two non-colinear pins or an axle plus a pin.
*   **Cable reach and choice**: route lengths, and matching devices to the
    kit's seven cables (step 5, `BUILD_CABLE`).
*   **Angled sockets and float poses** for turrets, triangle liftarms and legs.
*   **Finer collision shapes** if the hand-split boxes give false hits.
*   **Finding caps for the prompt**: group findings per module pair and send at
    most five per attempt once the LLM designer exists (step 3).
*   **Trace path from the project root** instead of the current directory.
*   **CI** running the cloud-safe tests on every push.

--------------------------------------------------------------------------------

## Detailed Implementation Plan

Stages run in this order. Each stage ends with `pytest` green in a cloud
session, except stages 4 and 6, which need the owner's machine. Stage 4 is
placed before the placement work because `place()` needs the real hole
positions.

1.  Findings, loop and the gear fix (cloud).
2.  Real inventory (cloud if the source in Q1 is reachable, otherwise the
    owner runs the script).
3.  Pure geometry package and checks, tested on a small synthetic test table
    (cloud).
4.  Extractor, setup and the first real `parts.json` (written in the cloud,
    run once on the owner's machine).
5.  `place()` for `drivebase.2wd` and `sensor.ir_front`, `bob validate --out`,
    `bob check` (cloud).
6.  Acceptance on the owner's machine and one look in the viewer.

### Target Files to Create/Modify

#### 1. `docs/architecture.md` (Modify)

*   **Type / Scope**: shared contracts, changed first.
*   **Proposed Changes**: in "The shared finding format", add `location` and
    the route value `module_author` (findings from inside one module; never
    sent to a proposer; never counted by `Lessons`; the loop stops on them).
    State that `GEOM_` findings use `stage: "designer"`. In "Package layout",
    note that step 1 creates `geometry/` with the files named in this doc and
    does not create `core/units.py` or `inventory/rebrickable.py`. In the step
    table, step 1's loop row becomes "`rules_version`, `checks_run` and
    `geometry_fingerprint` in the trace; routes; `GEOM_*` checks. The engine
    and check registry move to step 2." Close open question 1 with a link to
    this doc.

#### 2. `pyproject.toml` (Modify)

*   **Type / Scope**: build configuration.
*   **Proposed Changes**: add `geometry = ["pyldraw3==1.7.0"]` to
    `[project.optional-dependencies]`; register the pytest marker
    `ldraw_library` in `[tool.pytest.ini_options]`.

#### 3. `src/bobthebuilder/validators/base.py` (Modify)

*   **Type / Scope**: finding type, resolution, validators.
*   **Proposed Changes**:
    *   `ValidationError`: add `stage`, `route`, `evidence`, `location` with
        defaults; `extra="forbid"`; property `effective_route` (prefix
        default: everything is `designer` today). New model `Location`.
    *   `ResolvedSpec`: add `assembly: Assembly | None = None`. `resolve_spec`
        calls `geometry.assemble` after resolving modules when at least one
        instance is placed and no resolution error occurred.
    *   `validate()`: wrap each check; an exception becomes
        `DESIGN_CHECK_FAILED`; time each check; return the `checks_run` list
        on `ResolvedSpec` (new field `checks_run: list[CheckRun]`). Skip the
        geometry checks when the spec has `UNKNOWN_MODULE`, `BAD_PARAMS`,
        `DUPLICATE_INSTANCE_ID` or `ATTACH_*` errors, and record them as not
        run.
    *   `check_gears`: divisor 16; hint text for `GEAR_DISTANCE_UNBUILDABLE`;
        route `module_author` for `GEAR_MESH_DISTANCE`.
    *   `check_attachments`: `SOCKET_CROWDED` applies to every socket, using
        the socket's `slots` (default 1), not only `front_mount`.
    *   `DEFAULT_VALIDATORS`: append the geometry checks from
        `geometry/checks.py`.
    *   `INVENTORY_SHORT`'s hint drops the instance list (it made the hint
        unique per design); the instances go in `location.parts`.

#### 4. `src/bobthebuilder/modules/base.py` (Modify)

*   **Type / Scope**: module contract.
*   **Proposed Changes**: `Module` gains `place: Callable | None = None`.
    `ResolvedModule` gains `placed: SubModel | None = None`. `Socket` gains
    `slots: int = 1`. `Device` gains `part: str | None` (local id of the placed
    part) and `pose: Pose | None`. `GearPair` keeps its fields for unplaced
    modules. `resolve_with_defaults` is unchanged; when `place` exists,
    `Module.resolve` is a wrapper that calls `place`, derives `parts` and
    `geometry`, and sets `placed`.

#### 5. `src/bobthebuilder/modules/library.py` (Modify)

*   **Type / Scope**: module library.
*   **Proposed Changes**:
    *   `drivebase.2wd`: new parameter `axle_track_studs` (int, choices fixed
        in stage 5); remove `gear_ratio`, `gear_center_distance_studs`,
        `axle_track_mm`; add `_place_drivebase_2wd(params) -> SubModel`
        building the brick, two large motors, wheels on the motor hubs, the
        frame beams and pins, and the caster, with every joint declared;
        sockets posed per the convention; update the part list to the real
        inventory (stage 2 outcome, Q2).
    *   `sensor.ir_front`: add `_place_ir_front() -> SubModel` (sensor, 5-hole
        beam, four pins, mount pose, device pose pointing −Z).
    *   `arm.gripper`, `arm.lift`: remove `gear_center_distance_studs`;
        `resolve` sets `GearPair.center_distance_studs` from the ratio with
        `/ 16`.
    *   Summaries and parameter descriptions: remove every "/32" mention;
        describe the new drive-base parameter.

#### 6. `src/bobthebuilder/inventory/parts.py` (Modify)

*   **Type / Scope**: catalog types.
*   **Proposed Changes**: `pitch_radius_studs` returns `teeth / 16`; the
    docstring states the radius and the centre distance `(t1 + t2) / 16`;
    a comment on `PartKind.CABLE` says cables are inventory lines that are
    never placed.

#### 7. `src/bobthebuilder/inventory/catalog.py` (Modify)

*   **Type / Scope**: data loading.
*   **Proposed Changes**: `load_inventory` no longer raises on parts missing
    from the catalog; `Catalog` unchanged.

#### 8. `src/bobthebuilder/loop.py` (Modify)

*   **Type / Scope**: design loop.
*   **Proposed Changes**: `RULES_VERSION = 1`; `Attempt` fields
    `rules_version`, `checks_run`, `geometry_fingerprint`; `Lessons` filters
    by version, severity, hint and `effective_route == "designer"`;
    `run_design_loop` stops on a `module_author` hard finding with
    `stopped_reason="module_fault"` on `LoopResult` (new field, default
    `None`); `previous_errors` filtered to `designer` route; unique `run_id`;
    `render_prompt` loses the gear-distance rule.

#### 9. `src/bobthebuilder/cli.py` (Modify)

*   **Type / Scope**: command line.
*   **Proposed Changes**: `bob validate SPEC [--out DIR]` prints the findings,
    the checks that ran and `OK`; with `--out` writes `model.mpd`, `bom.json`,
    `findings.json`. New `bob check MODEL.mpd`. New group `bob geometry`
    with `setup [--check]`, `extract`, `accept`, each importing its module
    lazily and printing a one-line error naming the missing extra if
    pyldraw3 is absent. `bob design` also writes `model.mpd` when the design
    has placed modules.

#### 10. `src/bobthebuilder/geometry/__init__.py` (Create)

*   **Type / Scope**: package marker; exports the pure types. Imports nothing
    from pyldraw3.

#### 11. `src/bobthebuilder/geometry/units.py` (Create)

*   **Type / Scope**: constants. `LDU_PER_STUD = 20`, `MM_PER_STUD = 8`,
    `GRID_LDU = 10`, `POSE_TOLERANCE_LDU = 0.5`, `COLLISION_TOLERANCE_LDU = 2`,
    conversion helpers.

#### 12. `src/bobthebuilder/geometry/pose.py` (Create)

*   **Type / Scope**: `Pose` (int position, rotation index), the table of 24
    rotations generated once and checked (orthonormal, determinant +1),
    `compose`, `inverse`, `apply(point)`, named rotations (`RX180`, `RY90`,
    ...).

#### 13. `src/bobthebuilder/geometry/types.py` (Create)

*   **Type / Scope**: pydantic models `Connector`, `PartGeometry`,
    `PlacedPart`, `Joint`, `GearMesh`, `PosedSocket` (grid validator),
    `Mount`, `PosedDevice`, `SubModel`, `Assembly` (parts with prefixed ids,
    joints, gears, allowed contacts, `unplaced: list[str]`, instance of each
    part).

#### 14. `src/bobthebuilder/geometry/table.py` (Create)

*   **Type / Scope**: `load_table(path=data/geometry/parts.json)` with
    `lru_cache`; `geometry_fingerprint()`; a test hook to load a different
    table file.

#### 15. `src/bobthebuilder/geometry/seat.py` (Create)

*   **Type / Scope**: `seat(table, part_id, connector_index, at: Pose) ->
    Pose` and `connector_world(table, placed_part, index) -> (point, axis)`.

#### 16. `src/bobthebuilder/geometry/assemble.py` (Create)

*   **Type / Scope**: `assemble(rs) -> Assembly`: root first, then each
    attached instance at `P_A ∘ S ∘ RX180 ∘ inverse(M)`; prefixes; mount
    joints between instances; unplaced list.

#### 17. `src/bobthebuilder/geometry/checks.py` (Create)

*   **Type / Scope**: `check_joints`, `check_unconnected`,
    `check_collisions`, `check_gear_meshes`, `check_geometry_data`,
    `check_not_placed`, each `(rs) -> list[ValidationError]`, plus
    `check_assembly(assembly, table)` used by `bob check`. Route rule: both
    parts in one instance gives `module_author`, otherwise `designer`.

#### 18. `src/bobthebuilder/geometry/mpd.py` (Create)

*   **Type / Scope**: `write_mpd(assembly, header) -> str` and
    `read_mpd(text) -> Assembly`, using the `!BOB` lines described above.

#### 19. `src/bobthebuilder/geometry/extract.py` (Create)

*   **Type / Scope**: the only run-time importer of pyldraw3, imported inside
    functions. `extract(part_ids, lock, overrides) -> table`; box splitting;
    override check against hole primitives.

#### 20. `src/bobthebuilder/geometry/setup.py` (Create)

*   **Type / Scope**: download and verify the pinned LDraw archive; shallow
    clone of the shadow library; `--check` report.

#### 21. `data/geometry/parts.json` (Create, generated)

*   **Type / Scope**: committed table for the parts used by the two placed
    modules. Generated by stage 4 on the owner's machine.

#### 22. `data/geometry/lock.json` (Create)

*   **Type / Scope**: pins for pyldraw3, the LDraw release and its SHA-256,
    the shadow commit, override hashes.

#### 23. `data/geometry/NOTICE.md` (Create)

*   **Type / Scope**: attributions and licence of the derived data.

#### 24. `data/geometry/acceptance.json` (Create, generated)

*   **Type / Scope**: stamp written by `bob geometry accept`.

#### 25. `data/overrides/ev3.json` (Create)

*   **Type / Scope**: hand-written connectors for the brick, large motor, IR
    sensor, wheel and caster parts, with `schema_version: 1`.

#### 26. `data/overrides/boxes.json` (Create)

*   **Type / Scope**: split planes for the parts that need more than one box.

#### 27. `data/idmap.json` (Create)

*   **Type / Scope**: Rebrickable id to LDraw id, and the cable entries.

#### 28. `data/inventories/31313.json` (Modify, generated)

*   **Type / Scope**: real inventory from the pinned source, replacing the
    seed.

#### 29. `data/inventories/NOTICE.md` (Create)

*   **Type / Scope**: source, date, SHA-256 and terms of the inventory data.

#### 30. `data/parts.json` (Modify)

*   **Type / Scope**: catalog entries for any part the updated drive base uses
    that is not there yet, and the real cable ids.

#### 31. `scripts/import_31313.py` (Create)

*   **Type / Scope**: one-off importer; prints a mapping report (parts mapped,
    parts unmapped, cables).

#### 32. `examples/reference.json` (Create)

*   **Type / Scope**: the reference `RobotSpec`: `drivebase.2wd` with default
    parameters and `sensor.ir_front` on `drive.top`, ports set.

#### 33. `tests/conftest.py` (Create)

*   **Type / Scope**: fixtures: the synthetic test table
    (`tests/fixtures/test_parts.json`), a temporary trace path, and the skip
    rule for `ldraw_library` tests (skip with a message naming the missing
    `.bob/cache/ldraw` path).

#### 34. `tests/fixtures/test_parts.json` (Create)

*   **Type / Scope**: a synthetic table (a 5-hole beam, a pin, an axle, two
    gears) with hand-computed connectors, so the checks are tested before the
    real table exists.

#### 35. `tests/fixtures/trace_v0.jsonl` (Create)

*   **Type / Scope**: one trace line in today's format, with a /32 gear hint.

#### 36. `tests/test_pose.py` (Create)

*   **Type / Scope**: 24 rotations distinct and proper; compose and inverse
    exact; `RX180` twice is identity; off-grid socket raises.

#### 37. `tests/test_geometry_checks.py` (Create)

*   **Type / Scope**: on the synthetic table: a held pin joint passes; a
    removed pin gives `GEOM_CONNECTION_MISSING` with `location.hole`; a part
    pushed 10 LDU into another gives `GEOM_COLLISION`; touching faces (0
    overlap) pass; a joined pair overlapping passes; 12 and 36 teeth at 60 LDU
    (3 studs) pass, at 30 LDU fail; offset along the axis by 20 LDU fails;
    perpendicular pair gives `GEOM_GEAR_UNCHECKED`; a crashing check gives
    `DESIGN_CHECK_FAILED` and the others still run.

#### 38. `tests/test_findings.py` (Create)

*   **Type / Scope**: `trace_v0.jsonl` loads; unknown field raises;
    `effective_route` defaults; `str()` unchanged.

#### 39. `tests/test_placed_modules.py` (Create)

*   **Type / Scope**: for every choice of `axle_track_studs`: no hard
    finding; part counts equal the placed list; `measured.axle_track_mm`
    equals the wheel-centre distance; every part is in the catalog, the
    inventory and the table. `sensor.ir_front` on `drive.top` and
    `drive.rear`: sensor outside the base (the convention test), mount holes
    coincide with socket holes.

#### 40. `tests/test_broken_models.py` (Create)

*   **Type / Scope**: builds the reference, writes `model.mpd`, reads it back
    identical; deletes one pin line and asserts `GEOM_CONNECTION_MISSING`
    naming the pin and both holes; moves a beam into the brick and asserts
    `GEOM_COLLISION` naming both; the two-gear model at the wrong distance
    asserts `GEOM_GEAR_MESH`; `bob check` exit codes.

#### 41. `tests/test_inventory.py` (Create)

*   **Type / Scope**: every part used by any module is in the catalog and the
    inventory; `source` names a date and hash; no made-up cable ids.

#### 42. `tests/test_ldraw_library.py` (Create)

*   **Type / Scope**: marked `ldraw_library`: table agrees with pyldraw3 per
    part; reference joints confirmed by pyldraw3; overrides sit on hole
    primitives.

#### 43. `tests/test_loop.py` (Modify)

*   **Type / Scope**: gear values from 1.5 to 3 studs where they remain;
    lessons test uses a current-version trace; new tests: old-version lessons
    ignored, module-author finding stops the loop after one attempt and is not
    counted, `SOCKET_CROWDED` reaches the proposer.

#### 44. `tests/test_validators.py` (Modify)

*   **Type / Scope**: the gear tests move to the gripper (computed distance,
    no parameter); drive-base specs use `axle_track_studs`; a test that
    `validate` on the reference spec takes under 1 s.

#### 45. `README.md` (Modify)

*   **Type / Scope**: a "Geometry" section: the three `bob geometry` commands,
    the acceptance run, the viewer (Q3), and that cloud sessions run
    everything except `ldraw_library` tests.

#### 46. `docs/design/README.md` (Modify)

*   **Type / Scope**: index row for step 1 points to the approved doc.

#### 47. `docs/design/01-geometry.md` (Create)

*   **Type / Scope**: the approved version of this draft, per the design
    index's folder convention.

### Verification Plan

*   **Build**: `uv sync` (core) and `uv sync --extra geometry` both succeed;
    `python -c "import bobthebuilder.geometry"` works without pyldraw3.
*   **Unit tests**: `pytest` passes in a cloud session with only the
    `ldraw_library` tests skipped.
*   **Acceptance (owner's machine)**: `bob geometry setup && bob geometry
    accept` passes and writes `acceptance.json`; `bob validate
    examples/reference.json --out out/reference` prints `OK`; the owner opens
    `out/reference/model.mpd` in Studio and confirms it looks right.
*   **Static analysis**: `ruff check` if the repo adopts it; not required by
    this step.
*   **Done when**: G1 to G7 hold, and `acceptance.json` and the owner's
    sign-off are recorded in this doc's Status line.

--------------------------------------------------------------------------------

*Drafted with EGM*
