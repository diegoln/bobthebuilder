# Architecture

## Pipeline (planned)

For robots that imitate something the user has seen, bobthebuilder is planned
as five components, each with its own spec. All of them are proposals; what
runs today is the design loop described further down.

```
reference media ──► 1. Description ──► RobotDescription
                                             │
                                             ▼
                        ┌──────────── 2. Designer ◄──────────── design-level findings ─┐
                        │           (modules, model, BOM)                               │
                        │                 │          │                                  │
                        │   BUILD_* ◄─────┤          ▼                                  │
                        │                 │   5. Program ──► main.py ──► 3. Simulator ──┤
                        │                 │   (ProgramSpec)   ▲                         │
                        │                 │        └──── program-level findings ◄───────┘
                        │                 ▼
                        └──► 4. Build model and instructions (renders, build order, PDF/HTML)
```

| # | Component | Spec | Turns | Into |
|---|---|---|---|---|
| 1 | Description | [description-stage.md](description-stage.md) | Photos, video, notes | A LEGO-free `RobotDescription` |
| 2 | Designer | [designer.md](designer.md) | Description + kit | `DesignProposal`: modules, placed 3D model, mechanism, BOM, coverage |
| 3 | Simulator | [simulator.md](simulator.md) | Design + program | `SimReport`: findings in the validator error shape |
| 4 | Build model and instructions | [build-instructions.md](build-instructions.md) | Placed model | Renders, buildability findings, `BuildPlan`, instructions |
| 5 | Program | [program.md](program.md) | Design + build invariants + description | `ProgramSpec` and the Pybricks `main.py` |

How they fit:

- **One source of truth.** The model, the mechanism, the build plan and the
  program all come from the same resolved design, so they cannot disagree.
- **Two loops around the simulator.** Findings about the body (falls,
  stalls, collisions) go to the designer; findings about behaviour (wrong
  reaction, wrong tempo) go to the program stage, which can fix them without
  touching the build. Buildability findings (`BUILD_*`) also go to the
  designer.
- **Shared contract.** Every check in every component returns
  `ValidationError{code, message, module, hint, severity}` and every attempt
  goes to `.bob/trace.jsonl`, so `Lessons` works across all of them.
- **Build invariants** (crank phase, start pose) are written by component 4,
  assumed by component 5 and used as the starting state by component 3.

## The design loop today

```
task prompt
   │
   ▼
LLM planner ──► RobotSpec (modules + params + port map)
   ▲                 │
   │ errors          ▼
   └────────── validators (inventory, connectivity, gears, torque, collisions)
                     │ ok
                     ▼
        ┌────────────┴────────────┐
        ▼                         ▼
  LDraw assembler            Pybricks codegen
  (.mpd, BOM, steps)         (ports, wheel size, ratios)
        │                         │
        ▼                         ▼
  render → vision review     simulator run
```

## Core contract

- `RobotSpec` is the only thing the LLM produces. It references modules by id
  and sets their parameters; it never emits raw part placements.
- Every validator is pure: `validate(spec, inventory) -> list[ValidationError]`.
  Errors carry a code, the offending module, and a fix hint the LLM can act on.
- Modules declare the parts they consume, their attachment points, and any
  motors/sensors they contribute (with the port they need).
- Codegen reads geometry (wheel diameter, axle track, gear ratios) from the
  spec, so design and program can't drift apart.

## Module contract (implemented)

`Module.resolve(params) -> ResolvedModule` with: `parts` (ldraw_id → qty),
`sockets` it offers (name, kind, load_capacity), `mounts_on` (socket kind it
needs, `None` for the root), `devices` (role → motor/sensor kind), `gear_pairs`
to check, and `geometry` numbers codegen reads. Param specs carry choices and
ranges so bad params fail in `resolve_with_defaults`, before any validator.

## Validation errors are the API between code and model

`ValidationError{code, message, module, hint, severity}`. The `hint` is written
for the proposer, not a human: "Set gear_center_distance_studs=1.5." Lessons
are literally the most frequent `(code, hint)` pairs in the trace.

## Open questions

- Attachment-point model: grid coordinates on Technic beams vs. named sockets.
  Proposed in [designer.md](designer.md#modules-extended): named sockets that
  carry grid poses.
- Simulator: GearsBot-style JS sim, MuJoCo, or Webots. Proposed in
  [simulator.md](simulator.md): MuJoCo, with module-level mechanism models.
- Instruction generation: LPub3D CLI vs. our own step ordering. Proposed in
  [build-instructions.md](build-instructions.md): our own step ordering
  (disassembly planning on module build orders), written as standard LDraw
  steps, with LPub3D or our own HTML laying out the pages.
- Program generation beyond set-up code. Proposed in [program.md](program.md):
  a `ProgramSpec` (bindings, module actions, behaviours as state machines,
  tunables, safety, tests) compiled to Pybricks and iterated against the
  simulator.
