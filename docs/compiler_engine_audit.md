# Compiler + Engine Architecture Audit

Date: 2026-03-19

This document is Part A of the two-part audit pack. It is a forensic audit of the current compiler and engine surfaces in the repo, based on the live code paths rather than the stale public docs.

## Scope

Audited surfaces:
- `compile_story.py`
- `compiler/`
- `main.py`
- `game_engine.py`
- `game/core/*`
- `game/multiplayer/*`
- `game/ui/ink*`
- `game/ui/vn/*`
- `compiler/exporters/renpy_exporter.py`

Repository-health baseline:
- Command run: `python -m pytest compiler/tests tests -q`
- Result observed on 2026-03-19: `879 passed, 3 failed`
- Failures were migration-drift failures, not broad instability:
  - `tests/test_core/test_config.py` expects `PlayerConfig.max_players == 4`, but `game/core/config.py:48-58` sets `max_players = 1`
  - `tests/test_entities/test_player.py` expects list-style inventory semantics, but `game/entities/player.py:65-80` now exposes an `Inventory` object and `game/entities/player.py:281-285` serializes both `legacy_inventory` and object inventory

## Executive Summary

The codebase now behaves like a platform with multiple partially overlapping products:
- a narrative compiler
- a legacy monolithic terminal engine
- a newer modular Python runtime
- a multiplayer-specific runtime
- an optional Ink UI path
- a separate browser-based VN runtime
- a Ren'Py export path

The biggest architectural issue is not a single bug. It is ownership drift:
- the compiler has no single authoritative intermediate representation
- the runtime has no single authoritative progression/state model
- the story schema is treated as canonical by name, but not by practice
- validation exists in several places with different acceptance rules
- legacy and modern paths are both live

## Current-State System Map

```mermaid
flowchart TD
    CLI1[compile_story.py] --> ORCH[compiler.orchestrator.Orchestrator]
    ORCH --> STORY[canonical story.json]
    ORCH --> MANIFEST[asset manifest sidecar]
    STORY --> RENPY[RenPyExporter]
    STORY --> MAIN[main.py]
    STORY --> VN[VN frontend fetch('/assets/story.json')]
    MAIN --> LEGACY[game_engine.py]
    MAIN --> MOD[game.core.engine.GameEngine]
    MAIN --> MP[game.multiplayer.engine.MultiplayerEngine]
    MAIN --> INK[GameEngine + InkRenderer]
    MOD --> SCENE[SceneManager]
    MOD --> STATE[GameState]
    MP --> SCENE
    MP --> STATE
    STORY --> PYRT[Python runtime consumers]
    STORY --> WEBRT[Browser VN consumer]
    STORY --> EXPORT[Ren'Py project]
```

## Compiler Flow

Evidence anchors:
- `compile_story.py:154-350`
- `compiler/orchestrator.py:1071-1365`
- `compiler/orchestrator.py:3047-3255`

```mermaid
flowchart TD
    A[compile_story.py] --> B{Input mode}
    B -->|PDF| C[PDFParser]
    B -->|Text file / text| D[compile_text]
    B -->|Existing story.json| E[repackage/export path]
    C --> D
    D --> F[ContentFilter]
    F --> G[SemanticChunker]
    G --> H[VectorStore indexing]
    H --> I[EntityExtractorAgent]
    I --> J[RelationshipMapperAgent]
    J --> K[NarrativeArchitectAgent + QuestSpine]
    K --> L[ContextDistributor + ChunkIndex]
    L --> M[RoomBuilderAgent]
    M --> N[NPCSpawnerAgent]
    N --> O[CombatDesignerAgent]
    O --> P[SceneIntegrator]
    P --> Q[AccuracyVerifierAgent]
    Q --> R[StoryAssembler validation]
    R --> S{Valid?}
    S -->|No| T[FixerAgent repair]
    T --> R
    S -->|Yes| U[VN scene planning]
    U --> V[ImageGeneratorAgent / SoundGeneratorAgent]
    V --> W[StoryAssembler + StoryOptimizer]
    W --> X[save_story]
    X --> Y[story.json + asset manifest]
    Y --> Z{target = renpy/both?}
    Z -->|Yes| AA[RenPyExporter]
```

## Runtime Topology

Evidence anchors:
- `main.py:57-98`
- `main.py:560-650`
- `game/core/engine.py:27-220`
- `game/multiplayer/engine.py:80-125`
- `game/ui/vn/src/App.tsx:27-38`
- `game/ui/vn/src/stores/gameStore.ts:86-104`
- `game/ui/vn/src/stores/gameStore.ts:317-367`

```mermaid
flowchart TD
    MAIN[main.py] -->|--legacy| LEGACY[game_engine.Game]
    MAIN -->|default| MOD[game.core.engine.GameEngine + RichRenderer]
    MAIN -->|--ink| INK[game.core.engine.GameEngine + InkRenderer]
    MAIN -->|multiplayer *| MP[game.multiplayer.engine.MultiplayerEngine]
    STORY[story.json] --> MOD
    STORY --> LEGACY
    STORY --> MP
    STORY --> VN[game/ui/vn frontend]
    MOD --> SM[SceneManager]
    MOD --> GS[GameState]
    MP --> SM
    MP --> GS
    VN --> VNSTORE[Zustand gameStore]
    VNSTORE --> DIRECT[Direct scene transitions from JSON]
```

## Scene and State Authority Diagram

This ambiguity is important enough to diagram directly.

Evidence anchors:
- `game/core/engine.py:152-170`
- `game/core/engine.py:203-220`
- `game/core/state.py:74-98`
- `game/core/state.py:241-298`
- `game/story/scene.py:101-227`
- `game/persistence/save_manager.py:71-137`

```mermaid
flowchart LR
    GE[GameEngine] --> SCM[SceneManager.current_scene_id]
    GE --> GST[GameState.story.current_scene]
    SCM --> PROG1[scene progression]
    GST --> PROG2[serialized story snapshot]
    SAVE[SaveManager.save_game] --> GST
    MP[MultiplayerEngine] --> SCM
    MP --> GST
    note1[Live loop reads SceneManager]
    note2[Persistence serializes GameState]
    SCM --- note1
    GST --- note2
```

## Contract Matrix

| Interface | Current owner(s) | Current consumers | Evidence | Drift |
| --- | --- | --- | --- | --- |
| Source ingestion | `compile_story.py` + `Orchestrator` | compiler only | `compile_story.py:154-272`, `compiler/orchestrator.py:1106-1155` | Input policy, checkpointing, export, and validation are all mixed into one path |
| Canonical story contract | nominally `compiler/schemas/game_schema.py`, practically merged dicts in `Orchestrator` | Python runtime, VN frontend, Ren'Py exporter | `compiler/orchestrator.py:3161-3226`, `compiler/exporters/renpy_exporter.py:1-55`, `game/ui/vn/src/stores/gameStore.ts:86-104` | "Canonical" story is not consumed uniformly |
| Scene progression authority | `SceneManager` in live runtime, `GameState.story` in serialized runtime state | modular runtime, multiplayer, save/load | `game/story/scene.py:101-227`, `game/core/state.py:74-98`, `game/core/state.py:269-298` | two competing authorities |
| Validation contract | compiler assembler, compiler validators, CLI validator, runtime loader validator | compile path, CLI, runtime | `compiler/orchestrator.py:3047-3105`, `main.py:227-290`, `game/story/loader.py:124-170` | duplicated acceptance rules |
| Export contract | `compile_story.py` + `RenPyExporter` | Ren'Py project generation | `compile_story.py:322-413`, `compiler/exporters/renpy_exporter.py:1-55` | canonical compiler output and export orchestration are tightly coupled |
| Asset manifest contract | `Orchestrator.save_story` | Ren'Py export, live-image validation, VN consumers | `compile_story.py:284-350`, `compiler/orchestrator.py:3248-3255` | Python runtime mostly ignores the richer asset surface |

## Module Status

| Module / area | Status | Why |
| --- | --- | --- |
| `compile_story.py` | live | compiler CLI and export router |
| `compiler/orchestrator.py` | live, overloaded | owns nearly every compiler concern |
| `compiler/exporters/renpy_exporter.py` | live | active export target |
| `game/core/*` | live | default Python runtime |
| `game_engine.py` | legacy but still live | still reachable via `main.py --legacy` |
| `game/multiplayer/*` | live | separate entrypath with duplicate orchestration |
| `game/ui/vn/*` | live, separate runtime | direct JSON consumer, bypasses Python engine |
| `game/ui/ink_renderer.py` + `game/ui/ink/*` | live optional path | launched via `main.py --ink` |
| `compiler/agents/quote_extractor.py` | orphaned/experimental | present in tree, not re-exported from `compiler/agents/__init__.py`, no live compile callsite found |
| `compiler/agents/path_architect.py` | orphaned/experimental | same pattern |
| `compiler/agents/item_generator.py` | orphaned/experimental | same pattern |
| `compiler/agents/combat_balancer.py` | orphaned/experimental | same pattern |
| `compiler/agents/context_manager.py` | orphaned/experimental | same pattern |

## Health Baseline

### Docs and README drift

Evidence:
- `README.md:5-6` still advertises Python `3.6+` and `68` tests
- `README.md:64-78` still claims `100%` coverage and `68/68` passing
- `technical_docs.md:14` still says ``test.py`` is the main engine
- `docs/PROGRESS.md:1-40` still reflects an early-phase 68-test project

Assessment:
- Public docs describe a much smaller and older system than the one now in the tree.
- Repo onboarding currently points engineers at the wrong architecture.

### Repo hygiene drift

Tracked backup/generated artifacts confirmed by `git ls-files`:
- `compiler/agents/base.py.backup`
- `compiler/llm/response_parser.py.backup2`
- `game/ui/ink/src/app.tsx.backup`
- `output/checkpoints/checkpoint.json`
- `output/checkpoints/checkpoint_418edee6.json`
- `output/checkpoints/checkpoint_418edee6.tmp`
- `output/checkpoints/checkpoint_4af61eb4.json`
- `output/checkpoints/checkpoint_4af61eb4.tmp`

`.gitignore` only excludes:
- `game/ui/ink/node_modules/`
- `game/ui/ink/dist/`
- `*.pyc`
- virtualenv/IDE noise

It does not exclude:
- `output/`
- checkpoint artifacts
- `tmp_out/`
- `tmp_assets/`

## Findings Ledger

### Critical

#### 1. The compiler orchestrator is a god object

Evidence:
- `compiler/orchestrator.py:1071-1365` executes most of the pipeline in one method
- the same class also owns validation, repair, VN planning, asset merging, and save/export preparation in `compiler/orchestrator.py:3047-3255`

Risk:
- hidden coupling across phases
- high regression risk for any change
- no clean seam for deterministic tests or partial reuse

Recommended action:
- `refactor`

Minimal corrective refactor:
- extract phase services with typed input/output contracts without changing behavior

Proper architectural refactor:
- make the compiler a pass pipeline over versioned IRs:
  - `SourceDocumentIR`
  - `OntologyIR`
  - `NarrativePlanIR`
  - `SceneGraphIR`
  - `PresentationIR`
  - `AssetPlanIR`

Tests required:
- full mocked compile pass test
- phase-to-phase contract tests
- resume/restart determinism tests

#### 2. Duplicate helper definitions create silent behavior override

Evidence:
- `compiler/orchestrator.py:387`
- `compiler/orchestrator.py:403`
- `compiler/orchestrator.py:422`
- `compiler/orchestrator.py:638`
- redefined later at:
  - `compiler/orchestrator.py:2296`
  - `compiler/orchestrator.py:2313`
  - `compiler/orchestrator.py:2334`
  - `compiler/orchestrator.py:2507`

Risk:
- earlier implementations are dead code
- behavior depends on file order rather than explicit choice
- future edits can "fix" the wrong implementation

Recommended action:
- `refactor`

Minimal corrective refactor:
- deduplicate now and add regression tests around the surviving implementation

Proper architectural refactor:
- move VN planning helpers into a dedicated presentation/asset planning module

Tests required:
- helper behavior regression tests
- snapshot tests for visual-scene planning

#### 3. There is no single canonical story contract across consumers

Evidence:
- compiler injects VN metadata and asset registries in `compiler/orchestrator.py:3161-3226`
- Ren'Py exporter explicitly consumes canonical story JSON in `compiler/exporters/renpy_exporter.py:1-55`
- browser VN runtime defines and consumes its own `StoryConfig` / `StoryData` in `game/ui/vn/src/stores/gameStore.ts:86-104`
- browser VN runtime fetches story JSON directly in `game/ui/vn/src/App.tsx:27-38` and `game/ui/vn/src/stores/gameStore.ts:317-367`
- default Python runtime only uses a smaller subset via `StoryLoader` and `SceneManager`

Risk:
- "canonical" is descriptive, not enforced
- consumers can drift without compile-time detection
- export/runtime bugs will show up as contract mismatches, not schema failures

Recommended action:
- `refactor`

Minimal corrective refactor:
- publish one schema owner and a compatibility matrix

Proper architectural refactor:
- separate:
  - `CanonicalStoryGraph`
  - `RuntimeProjection`
  - `PresentationProjection`
  - `ExportProjection`

Tests required:
- contract tests for:
  - compiler -> default runtime
  - compiler -> VN frontend
  - compiler -> Ren'Py export

#### 4. Runtime state authority is split between `SceneManager` and `GameState.story`

Evidence:
- `GameEngine` loads story and initializes `SceneManager` in `game/core/engine.py:152-170`
- the live loop reads `SceneManager` in `game/core/engine.py:203-220`
- `GameState.story` is a separate story snapshot in `game/core/state.py:74-98` and `game/core/state.py:241-298`
- `SaveManager` only saves a passed dictionary and has no knowledge of `SceneManager` state in `game/persistence/save_manager.py:71-137`

Risk:
- save/load and multiplayer can serialize stale or incomplete progression state
- scene authority bugs will be subtle and hard to reproduce

Recommended action:
- `refactor`

Minimal corrective refactor:
- make one side authoritative and have the other derive from it

Proper architectural refactor:
- define a single `SessionState` with progression, combat, voting, and persistence adapters

Tests required:
- save/load round-trip with scene progression
- multiplayer sync round-trip with scene progression

### High

#### 5. Legacy and modular engines are both first-class runtime paths

Evidence:
- `main.py:86-95` defines `--legacy` and `--ink`
- `main.py:580-602` routes to `game_engine.Game` or `game.core.engine.GameEngine`

Risk:
- double maintenance burden
- tests/docs can target different public surfaces
- no clear deprecation path

Recommended action:
- `deprecate`

#### 6. Multiplayer reimplements engine orchestration instead of extending it

Evidence:
- `game/multiplayer/engine.py:87-125` reconstructs config, events, state, combat, voting, effects, story loading, scene management, choice handling, and persistence
- this duplicates much of `game/core/engine.py:54-77`

Risk:
- behavior drift between local and multiplayer modes
- duplicated fixes across two runtime coordinators

Recommended action:
- `refactor`

#### 7. Validation is duplicated across compiler, CLI, and runtime loader

Evidence:
- compiler assembly validation in `compiler/orchestrator.py:3047-3105`
- CLI validation in `main.py:227-290`
- runtime loader validation in `game/story/loader.py:124-170`

Risk:
- inconsistent acceptance rules
- same invalid story may be accepted by one path and rejected by another

Recommended action:
- `refactor`

#### 8. Compiler integration coverage is shallower than the suite size suggests

Evidence:
- `compiler/tests/test_integration.py:61-70` only checks that `Orchestrator` initializes
- newer tests such as `compiler/tests/test_orchestrator_visuals.py:1-40` are valuable, but focus heavily on private helper behavior

Risk:
- a large suite can mask missing end-to-end contract coverage
- integration regressions will escape until manual runs

Recommended action:
- `refactor`

### Medium

#### 9. The compiler still has mixed sources of truth

Evidence:
- `_chunks`, `_ontology`, `_narrative_structure`, `_scenes`, and asset registries are in-memory state in `compiler/orchestrator.py`
- `VectorStore`, `OntologyStore`, and `FragmentStore` exist, but the live compile path still assembles mostly from in-memory dicts

Risk:
- unclear persistence semantics
- checkpoint semantics are harder to reason about

Recommended action:
- `refactor`

#### 10. Scalability and cost behavior are unstable by design

Evidence:
- compiler comments explicitly say "NO LIMITS", "ALL chunks", and "FULL text" in `compiler/orchestrator.py:1130-1152`, `compiler/orchestrator.py:1160-1181`, and `compiler/orchestrator.py:1185-1257`
- large per-agent token budgets are configured in `compiler/config.py:66-99`

Risk:
- latency spikes
- cost blowups on longer books
- recovery logic becomes more important than good planning

Recommended action:
- `research`

#### 11. `EntityExtractorAgent.extract_from_chunks()` is still sequential despite `batch_size`

Evidence:
- `compiler/agents/entity_extractor.py:170-209`
- inner loop awaits one chunk at a time, so `batch_size` controls grouping, not concurrency

Risk:
- misleading performance semantics
- harder to reason about throughput

Recommended action:
- `refactor`

#### 12. Repo hygiene and docs no longer encode the live architecture

Evidence:
- stale README and technical docs
- tracked backup files and tracked checkpoint artifacts
- `.gitignore` misses output/checkpoint directories

Risk:
- onboarding friction
- misleading maintenance decisions
- accidental coupling to generated state

Recommended action:
- `refactor`

## Refactor Proposal Pack

### Horizon 1: Stabilize Contracts and Hygiene

Goals:
- stop silent drift
- define authoritative surfaces
- improve auditability

Actions:
- freeze `game_engine.py` as legacy and mark it explicitly in docs/CLI help
- publish one canonical schema owner, preferably `compiler/schemas/game_schema.py`
- remove duplicate helper definitions in `compiler/orchestrator.py`
- classify orphaned compiler agents as `planned`, `experimental`, or `remove`
- add `.gitignore` coverage for generated output/checkpoints/tmp dirs
- update README and technical docs to match the actual architecture
- add real end-to-end contract tests

### Horizon 2: Extract Boundaries

Goals:
- reduce god objects
- make state and contracts explicit

Actions:
- split `Orchestrator` into phase services
- extract VN/presentation planning out of core compilation
- define a single runtime `SessionState`
- make `SceneManager` or `SessionState` authoritative, not both
- convert multiplayer into an adapter over shared engine services
- collapse validation behind one schema-driven validator entrypoint

### Horizon 3: Frontier Architecture

Goals:
- make the compiler provenance-first, retrieval-aware, and benchmarkable

Actions:
- adopt typed IR stages
- attach claim-level provenance to ontology and scene synthesis
- add adaptive retrieval and prompt compression
- add automated narrative-fidelity evaluation
- make asset generation a presentation pass, not a core story-construction side effect

## Bottom Line

The repo already contains the parts of a compelling platform, but they are not yet composed around one authoritative contract. The biggest wins now are not more features. They are:
- one story contract
- one runtime state authority
- one validation path
- one modern engine path
- one decomposed compiler architecture

Without those, the current complexity will keep converting new ideas into hidden coupling.
