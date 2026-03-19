# Compiler + Engine Research Brief

Date: 2026-03-19

This document is Part B of the two-part audit pack. It maps concrete research ideas to the repo's actual architectural weaknesses and proposes a future-state design that could make the system meaningfully differentiated rather than just incrementally cleaner.

## Thesis

The highest-upside move is to stop treating the compiler as a large prompt-driven script and start treating it as a provenance-first, multi-pass narrative compiler with typed intermediate representations.

That future architecture should:
- preserve source faithfulness at the claim/event level
- separate planning from drafting from verification
- expose one canonical story graph to all consumers
- generate presentation/runtime/export projections from that graph
- benchmark narrative fidelity, not just schema validity

## Research Selection Method

Selection criteria:
- primary source only
- directly relevant to a repo weakness
- useful for implementable architecture, not just inspiration

## Paper-to-Problem Map

| Paper | Why it matters here | Repo weakness it addresses |
| --- | --- | --- |
| [Self-RAG](https://arxiv.org/abs/2310.11511) | retrieval plus self-critique | the compiler currently retrieves or processes too much text without structured critique |
| [G-Retriever](https://arxiv.org/abs/2402.07630) | graph-aware retrieval over structured data | entity, relationship, and scene grounding should not depend only on flat chunk search |
| [LongLLMLingua](https://aclanthology.org/2024.acl-long.91/) | prompt compression for long-context efficiency | current "ALL chunks / FULL text" strategy is expensive and unstable |
| [RAGChecker](https://arxiv.org/abs/2408.08067) | fine-grained RAG diagnosis | current pipeline has little claim-level diagnostics for retrieval/generation failure |
| [DOC](https://aclanthology.org/2023.acl-long.190/) | detailed outline control for long-story coherence | current quest-spine / scene generation is coherent in intent but not isolated as a planner |
| [StoryWriter](https://arxiv.org/abs/2506.16445) | multi-agent outline, planning, and writing separation | current orchestrator collapses planner, writer, and verifier into one object |
| [LongStoryEval](https://aclanthology.org/2025.acl-long.799/) | evaluation for long generated stories | current quality gates focus on graph validity, not narrative quality over length |
| [AIStorySimilarity](https://aclanthology.org/anthology-files/pdf/conll/2024.conll-1.13.pdf) | similarity and narrative comparison | useful for source-faithfulness and adaptation-drift measurement |
| [OpenToM](https://aclanthology.org/2024.acl-long.466/) | theory-of-mind evaluation | useful for checking character motivation and relationship consistency |
| [MMToM-QA](https://arxiv.org/abs/2401.08743) | multimodal theory-of-mind QA | relevant once story, assets, and scene framing are evaluated together |

## What These Papers Suggest For This Repo

### 1. A Provenance-First Compiler IR

Current weakness:
- the compiler builds in-memory dicts across phases and only later validates/repairs
- retrieval and scene synthesis are not tied to claim-level provenance

Research leverage:
- Self-RAG suggests critique-aware retrieval and generation
- G-Retriever suggests graph/subgraph retrieval once entities and relationships exist
- RAGChecker suggests failure modes should be measured explicitly

Concrete proposal:
- introduce typed IRs with provenance fields:
  - `SourceChunkIR`
  - `ClaimIR`
  - `EntityIR`
  - `RelationIR`
  - `EventIR`
  - `SceneGraphIR`
  - `PresentationIR`
- every generated scene, relationship, and asset requirement should point back to:
  - source chunk ids
  - claim ids
  - confidence
  - verification status

Why this could be revolutionary:
- the product stops being "LLM turned book into JSON" and becomes "narrative compiler with traceable semantic provenance"

Minimal path:
- add provenance metadata to ontology entities, scene drafts, and fixes

Proper path:
- make provenance mandatory in the IR and use it for verification, UX, and debugging

### 2. Planner / Writer / Verifier Separation

Current weakness:
- `Orchestrator` currently does planning, construction, validation, repair, and asset planning in one place

Research leverage:
- DOC shows long-range coherence improves when planning is explicit and detailed
- StoryWriter shows multi-agent separation between outlining, planning, and writing

Concrete proposal:
- split compiler passes into:
  - `IngestionService`
  - `OntologyService`
  - `NarrativePlanner`
  - `SceneWriter`
  - `Verifier`
  - `RepairPlanner`
  - `PresentationPlanner`
  - `Exporter`
- enforce phase I/O contracts

Why this could be revolutionary:
- the compiler becomes composable and benchmarkable
- different planning strategies can be swapped without rewriting the whole pipeline

Minimal path:
- extract services but keep current data structures

Proper path:
- service graph over typed IRs with explicit pass boundaries

### 3. Adaptive Retrieval Instead of "ALL Chunks"

Current weakness:
- the compiler explicitly processes "ALL chunks" and "FULL text", which does not scale well

Research leverage:
- LongLLMLingua suggests compression before large-context calls
- Self-RAG suggests retrieving and critiquing only what is needed
- G-Retriever suggests using structured graph context, not only flat top-k text

Concrete proposal:
- build a retrieval hierarchy:
  - graph neighborhood first
  - claim set second
  - compressed text context third
  - full-text fallback only when confidence is low
- use a verifier to request more context rather than always paying for it up front

Why this could be revolutionary:
- novel-scale source adaptation becomes cost-aware and auditable instead of brute-force

Minimal path:
- use prompt compression on long calls and record retrieval provenance

Proper path:
- graph-aware adaptive retrieval over entities, events, locations, and unresolved claims

### 4. One Canonical Story Graph, Many Projections

Current weakness:
- the Python runtime, browser VN, and Ren'Py export all consume slightly different notions of the "same" story

Research leverage:
- the papers above all favor explicit structures and evaluation targets over hidden merged dicts

Concrete proposal:
- define:
  - `CanonicalStoryGraph` as the only source of truth
  - `PythonRuntimeProjection`
  - `VNPresentationProjection`
  - `RenPyProjection`
  - `MultiplayerProjection`
- generators produce projections, not ad hoc merged fields

Why this could be revolutionary:
- the system becomes a true multi-target narrative compiler, not a JSON format with opportunistic consumers

Minimal path:
- publish a compatibility matrix and projection builders

Proper path:
- forbid consumers from reading raw compiler-only fields directly

### 5. A Narrative Fidelity Evaluation Harness

Current weakness:
- current acceptance is mostly structural validity plus a few targeted tests

Research leverage:
- LongStoryEval suggests evaluating long-form story quality explicitly
- AIStorySimilarity suggests measuring adaptation/similarity drift
- OpenToM and MMToM-QA suggest character and mental-state consistency checks

Concrete proposal:
- add a benchmark harness that scores:
  - source faithfulness
  - plot coherence
  - character consistency
  - relationship consistency
  - mental-state tracking
  - scene-to-scene continuity
- use the harness for compiler regression testing

Why this could be revolutionary:
- quality stops being anecdotal and becomes measurable

Minimal path:
- add offline evaluation jobs over a small curated corpus

Proper path:
- integrate evaluation scores into compile reports and CI

### 6. Asset Generation as a Presentation Compiler Pass

Current weakness:
- asset planning and generation currently live inside the main story compiler and mutate story output directly

Research leverage:
- multimodal evaluation papers make it clear that image/text consistency should be judged jointly

Concrete proposal:
- move assets into a dedicated presentation pass:
  - derive shot list / sprite list / background list from `PresentationIR`
  - generate assets from stable style bible + character sheets + scene shot plan
  - verify alignment against the canonical story graph

Why this could be revolutionary:
- consistent multimodal adaptation becomes a first-class feature, not a side effect

Minimal path:
- isolate asset planning and generation from core scene construction

Proper path:
- make presentation planning a standalone compiler target with its own evaluator

## Future-State Architecture Recommendation

```mermaid
flowchart TD
    A[SourceDocumentIR] --> B[OntologyIR]
    B --> C[ClaimGraphIR]
    C --> D[NarrativePlanIR]
    D --> E[SceneGraphIR]
    E --> F[VerificationPass]
    F --> G[CanonicalStoryGraph]
    G --> H[PythonRuntimeProjection]
    G --> I[VNPresentationProjection]
    G --> J[RenPyProjection]
    G --> K[MultiplayerProjection]
    I --> L[AssetPlanIR]
    L --> M[Image/Audio generation]
    M --> N[Multimodal coherence evaluation]
```

## What To Keep, What To Change

Keep:
- chunking/filtering as a dedicated ingress stage
- ontology extraction intent
- quest spine idea
- scene integration as a dedicated pass
- Ren'Py export target
- optional multiple runtimes

Refactor:
- orchestrator ownership
- runtime state ownership
- validation ownership
- export coupling
- asset generation placement

Deprecate or freeze:
- `game_engine.py` as a primary user-facing path
- unclassified orphaned compiler agents without an owner

Research:
- claim-level provenance
- graph-aware retrieval
- planner/writer/verifier compiler architecture
- automated narrative evaluation harness
- multimodal story-consistency scoring

## Roadmap

### Horizon 1: Stabilize

Duration:
- 1 to 2 sprints

Outcomes:
- one published schema owner
- one published runtime authority
- duplicate helper cleanup
- orphaned module classification
- docs and repo hygiene cleanup
- end-to-end contract tests

### Horizon 2: Modularize

Duration:
- 3 to 6 sprints

Outcomes:
- phase services extracted from `Orchestrator`
- projection builders for Python runtime, VN, Ren'Py, and multiplayer
- multiplayer built on shared engine abstractions
- asset generation isolated behind presentation planning

### Horizon 3: Differentiate

Duration:
- 2 to 4 quarters

Outcomes:
- provenance-first narrative compiler
- adaptive graph retrieval
- planner/writer/verifier orchestration
- benchmark suite for adaptation quality
- multimodal consistency evaluation

## Recommended North-Star Bet

If only one ambitious bet is pursued, it should be this:

Build a provenance-first, multi-target narrative compiler whose canonical output is a versioned story graph with explicit claims, events, characters, and source citations, and whose runtimes/exporters are all generated projections from that graph.

That is the change most likely to turn this repo from an interesting prototype into something genuinely distinctive.
