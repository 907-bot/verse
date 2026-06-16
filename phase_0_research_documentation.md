# 🌌 OmniVerse-X — Phase 0: Research & Foundation Documentation

> **Duration:** 1 Month  
> **Goal:** Build a complete architectural blueprint before writing any simulation or agent code.  
> **Hardware:** MacBook M5 Air, 16GB Unified Memory  
> **Output:** PRD + System Architecture + Tech Specs + DB Schema + Agent Hierarchy

---

## 📋 Table of Contents

1. [Product Requirements Document (PRD)](#1-product-requirements-document-prd)
2. [System Architecture](#2-system-architecture)
3. [Technical Specifications](#3-technical-specifications)
4. [Database Schema](#4-database-schema)
5. [Agent Hierarchy](#5-agent-hierarchy)
6. [Phase 0 Execution Plan](#6-phase-0-execution-plan)
7. [Risk Register](#7-risk-register)
8. [Glossary](#8-glossary)

---

## 1. Product Requirements Document (PRD)

### 1.1 Vision Statement

OmniVerse-X is a **persistent, AI-driven VR metaverse** where every entity — from individual NPCs to entire civilizations — is governed by autonomous AI agents. The world evolves continuously, even when no human is logged in.

### 1.2 Problem Statement

Current VR/gaming worlds suffer from:
- **Scripted NPCs** — predictable, shallow behavior
- **Static worlds** — no evolution without developer intervention
- **Single-universe limitation** — no cross-world travel or physics variance
- **No persistence** — worlds reset, nothing is remembered

### 1.3 Product Goals

| # | Goal | Success Metric |
|---|------|---------------|
| G1 | NPCs with persistent memory | NPC recalls past interaction after 7 days |
| G2 | Autonomous civilization evolution | Civilization creates new technology unprompted |
| G3 | Procedural universe generation | New universe generated in < 60 seconds |
| G4 | VR immersion | Stable 72fps in Meta Quest 3 |
| G5 | Cross-universe travel | Portal transition < 3 seconds |
| G6 | Real-world import | Room scan → VR world in < 10 minutes |

### 1.4 User Personas

#### 👤 Persona 1: The Explorer
- Wants to discover new universes
- Interacts with NPCs, learns lore
- Uses VR headset (Meta Quest 3)

#### 👤 Persona 2: The Architect
- Designs new universe rules and physics
- Uses Blender + procedural tools
- Monitors civilization evolution via dashboard

#### 👤 Persona 3: The Researcher
- Studies emergent AI civilization behavior
- Accesses logs, memory graphs, civilization timelines
- Uses desktop + analytics dashboard

### 1.5 Core Features (MVP Scope)

```
MVP = Universe Alpha
  ├── 1 persistent world
  ├── 100 AI-driven NPCs
  ├── Persistent memory per NPC
  ├── Simple economy (trade, resource)
  └── VR access via Meta Quest 3
```

### 1.6 Out of Scope (Phase 1+)

- Multiple universes (Phase 9)
- NeRF world capture (Phase 7)
- Samsung Watch gestures (Phase 8)
- Full civilization simulation (Phase 3)

### 1.7 Constraints

| Constraint | Detail |
|-----------|--------|
| Hardware | M5 Air 16GB — local dev machine |
| LLM Size | Max 8B parameter models locally |
| Budget | Minimal cloud spend during Phase 0–1 |
| Timeline | 12 months to first playable VR build |

---

## 2. System Architecture

### 2.1 High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         USER LAYER                              │
│                                                                 │
│    VR Headset (Meta Quest 3)     Desktop Dashboard              │
└───────────────────────┬─────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────────┐
│                    PRESENTATION LAYER                           │
│                                                                 │
│              Unreal Engine 5 (Rendering + Physics)              │
│         Nanite | Lumen | World Partition | Chaos Physics        │
└───────────────────────┬─────────────────────────────────────────┘
                        │  WebSocket / FastAPI
                        ▼
┌─────────────────────────────────────────────────────────────────┐
│                    SIMULATION LAYER                             │
│                                                                 │
│   World Tick Engine    ←→    Economy Engine                     │
│   (Python / Rust)             (Python)                          │
│         ↕                          ↕                            │
│   Environment Sim          Event Bus (NATS/Kafka)               │
└───────────────────────┬─────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────────┐
│                      AGENT LAYER                                │
│                                                                 │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐       │
│  │Perception│  │  Memory  │  │ Reasoning│  │ Planning │       │
│  │  Agent   │→ │  Agent   │→ │  Agent   │→ │  Agent   │       │
│  └──────────┘  └──────────┘  └──────────┘  └────┬─────┘       │
│                                                  ↓             │
│                                           ┌──────────┐         │
│                                           │  Action  │         │
│                                           │  Agent   │         │
│                                           └──────────┘         │
└───────────────────────┬─────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────────┐
│                    INTELLIGENCE LAYER                           │
│                                                                 │
│   Ollama (LLM Runtime)          LangGraph (Agent Orchestration) │
│   Models: gemma3:4b / qwen2.5:7b                               │
└───────────────────────┬─────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────────┐
│                     MEMORY LAYER                                │
│                                                                 │
│   Qdrant (Vector DB)    Neo4j (Graph DB)    Redis (Cache)       │
│   Episodic Memory       Relationships        Hot State          │
│   Semantic Memory       World Graph          Agent State        │
└───────────────────────┬─────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────────────┐
│                   PERSISTENCE LAYER                             │
│                                                                 │
│              PostgreSQL (Structured World State)                │
│              World events | Civilization history | Items        │
└─────────────────────────────────────────────────────────────────┘
```

### 2.2 Communication Architecture

```
Unreal Engine 5
      │
      │  REST / WebSocket
      ▼
FastAPI (Python Backend)
      │
      ├── /agent/action     → Agent Layer
      ├── /world/tick       → Simulation Layer
      ├── /memory/query     → Qdrant
      └── /event/publish    → NATS Message Bus
             │
             ├── agent.events.*
             ├── world.events.*
             └── civ.events.*
```

### 2.3 Data Flow — NPC Decision Cycle

```
World Event Occurs (e.g., enemy spotted)
        ↓
Perception Agent receives event
        ↓
Memory Agent queries Qdrant (similar past events)
Memory Agent queries Neo4j (who is this enemy? relationships?)
        ↓
Reasoning Agent calls LLM with context + memories
        ↓
Planning Agent creates goal: [flee / fight / negotiate]
        ↓
Action Agent executes: move(direction) / attack(target) / speak(text)
        ↓
Result stored back in Qdrant + Neo4j + PostgreSQL
```

---

## 3. Technical Specifications

### 3.1 Technology Stack (M5 Air Optimized)

#### Agent Layer
| Component | Technology | Version | Reason |
|-----------|-----------|---------|--------|
| Language | Python | 3.11+ | Ecosystem |
| Agent Orchestration | LangGraph | Latest | Stateful graph agents |
| LLM Framework | LangChain | Latest | Tool calling, chains |
| LLM Runtime | Ollama | Latest | Local Apple Silicon |
| Primary Model | gemma3:4b | Latest | 3GB — fits 16GB |
| Secondary Model | qwen2.5:7b | Latest | 5GB — better reasoning |

#### Memory Layer
| Component | Technology | Version | RAM Usage |
|-----------|-----------|---------|----------|
| Vector DB | Qdrant | Latest | ~200MB |
| Graph DB | Neo4j Community | 5.x | ~500MB |
| Cache | Redis Alpine | 7.x | ~50MB |
| Relational DB | PostgreSQL | 16 | ~200MB |

#### Simulation Layer
| Component | Technology | Reason |
|-----------|-----------|--------|
| World Tick | Python asyncio | Async agent ticks |
| High-perf sim | Rust (future) | Phase 2 performance |
| Distributed | Ray (future) | Multi-agent scale |

#### Message Bus
| Component | Technology | Reason |
|-----------|-----------|--------|
| Event Bus | NATS | Lightweight pub/sub |
| Stream (future) | Kafka | High-volume events |

#### Frontend / Rendering
| Component | Technology |
|-----------|-----------|
| 3D Engine | Unreal Engine 5.6 |
| Scripting | Blueprints + C++ |
| API Bridge | FastAPI + WebSocket |
| VR Targets | Meta Quest 3, Steam VR |

#### Asset Pipeline
| Component | Technology |
|-----------|-----------|
| 3D Modeling | Blender 4.x |
| Procedural Gen | Geometry Nodes |
| Export Format | GLTF 2.0 → UE5 |
| Automation | Python (bpy) |

#### Infrastructure (Local Dev)
| Component | Technology |
|-----------|-----------|
| Containerization | Docker Desktop (Apple Silicon) |
| Orchestration | Docker Compose (dev) |
| Source Control | GitHub |
| Documentation | Obsidian |

### 3.2 API Specifications

#### Agent Action Endpoint
```json
// POST /api/v1/agent/{agent_id}/perceive
{
  "event_type": "enemy_spotted",
  "event_data": {
    "entity_id": "npc_042",
    "distance": 15.3,
    "threat_level": "high"
  },
  "world_context": {
    "location": "forest_zone_3",
    "time_of_day": "night",
    "weather": "storm"
  }
}
```

**Response:**
```json
{
  "agent_id": "npc_001",
  "action": "flee",
  "direction": [0.7, 0.0, 0.7],
  "dialogue": "The storm... and now this. I must run.",
  "memory_stored": true
}
```

#### World Tick Endpoint
```json
// POST /api/v1/world/tick
{
  "tick_id": 10234,
  "delta_time": 1.0,
  "active_agents": ["npc_001", "npc_002"],
  "world_events": []
}
```

### 3.3 Performance Targets (M5 Air)

| Metric | Target | Notes |
|--------|--------|-------|
| Agent decision latency | < 2 seconds | gemma3:4b local |
| World tick interval | 1 second | 100 agents |
| Memory query (Qdrant) | < 50ms | Top-5 similar memories |
| Graph query (Neo4j) | < 100ms | 2-hop relationship |
| API response time | < 200ms | FastAPI |

---

## 4. Database Schema

### 4.1 PostgreSQL — Structured World State

```sql
CREATE TABLE agents (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            VARCHAR(100) NOT NULL,
    agent_type      VARCHAR(50) NOT NULL,  -- 'npc', 'civ', 'world'
    universe_id     UUID REFERENCES universes(id),
    location_x      FLOAT,
    location_y      FLOAT,
    location_z      FLOAT,
    health          INT DEFAULT 100,
    status          VARCHAR(20) DEFAULT 'active',
    personality     JSONB,                 -- traits, values, fears
    skills          JSONB,                 -- skill name → level
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE agent_memories (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    agent_id        UUID REFERENCES agents(id),
    memory_type     VARCHAR(30),           -- 'episodic', 'semantic', 'procedural'
    content         TEXT NOT NULL,
    importance      FLOAT DEFAULT 0.5,    -- 0.0 to 1.0
    emotional_tone  VARCHAR(20),          -- 'fear', 'joy', 'anger', 'neutral'
    location        VARCHAR(100),
    participants    JSONB,                -- other agent IDs present
    qdrant_id       UUID,                 -- link to vector embedding
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE worlds (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            VARCHAR(100) NOT NULL,
    universe_id     UUID REFERENCES universes(id),
    biome_type      VARCHAR(50),          -- 'forest', 'desert', 'ocean'
    gravity         FLOAT DEFAULT 9.8,
    time_scale      FLOAT DEFAULT 1.0,
    weather_system  JSONB,
    resource_map    JSONB,
    population      INT DEFAULT 0,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE universes (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            VARCHAR(100) NOT NULL,
    theme           VARCHAR(50),          -- 'medieval', 'cyberpunk', 'fantasy'
    physics_rules   JSONB,               -- gravity, time, light speed
    tech_level      INT DEFAULT 1,        -- 1=stone age, 10=interstellar
    age_ticks       BIGINT DEFAULT 0,
    status          VARCHAR(20) DEFAULT 'active',
    created_at      TIMESTAMPTZ DEFAULT NOW()
);
```

### 4.2 Qdrant — Vector Memory Schema

```json
{
  "collection_name": "agent_memories",
  "vector_size": 768,
  "distance": "Cosine",
  "payload_schema": {
    "agent_id": "keyword",
    "memory_type": "keyword",
    "importance": "float",
    "emotional_tone": "keyword",
    "created_at": "datetime",
    "content_preview": "text"
  }
}
```

### 4.3 Neo4j — Relationship Graph Schema

```cypher
// Create Agent Nodes and relationships
CREATE (:Agent {id: "npc_001", name: "Aldric", type: "npc", faction: "villagers"})
CREATE (:Location {id: "forest_zone_3", name: "Dark Forest", world_id: "world_001"})
CREATE (:Faction {id: "faction_001", name: "Iron Guild", type: "trade"})

// Relationships
(npc_001)-[:KNOWS {since_tick: 100, trust: 0.8}]->(npc_002)
(npc_001)-[:FEARS {intensity: 0.9}]->(npc_003)
(npc_001)-[:LIVES_IN]->(location_001)
```

---

## 5. Agent Hierarchy

### 5.1 Individual NPC Agent (5-Layer Stack)

Every character has a personality vector that influences LLM prompts:

```json
{
  "name": "Aldric",
  "personality": {
    "traits": {
      "courage": 0.8,
      "greed": 0.2,
      "loyalty": 0.9,
      "intelligence": 0.7,
      "aggression": 0.3
    },
    "values": ["family", "honor", "peace"],
    "fears": ["darkness", "losing_loved_ones"],
    "goals": [
      {"goal": "protect_village", "priority": 1.0},
      {"goal": "find_ancient_sword", "priority": 0.6}
    ],
    "backstory": "Former soldier who returned home after the war."
  }
}
```

### 5.2 LangGraph State Machine (NPC Agent)

```python
from langgraph.graph import StateGraph, END
from typing import TypedDict

class AgentState(TypedDict):
    agent_id: str
    incoming_event: dict
    memories: list
    reasoning: str
    goals: list
    action: dict

def build_npc_graph():
    graph = StateGraph(AgentState)

    graph.add_node("perceive",  perception_node)
    graph.add_node("remember",  memory_node)
    graph.add_node("reason",    reasoning_node)
    graph.add_node("plan",      planning_node)
    graph.add_node("act",       action_node)

    graph.set_entry_point("perceive")
    graph.add_edge("perceive", "remember")
    graph.add_edge("remember", "reason")
    graph.add_edge("reason",   "plan")
    graph.add_edge("plan",     "act")
    graph.add_edge("act",      END)

    return graph.compile()
```

---

## 6. Phase 0 Execution Plan

### Week 1 — Architecture & Research
- Draw system architecture diagram and state transition graphs.
- Define OpenAPI schemas and WebSocket payloads.
- Deep dive into LangGraph stateful graph agent orchestrations.

### Week 2 — Technical Specs & DB Schema
- Design relational database schema for world variables and tick logs.
- Map out vector payload structure and indexing requirements.
- Draft initial prompts and templates for LLM agents.

### Week 3 — Environment Setup
- Deploy Ollama, Qdrant, PostgreSQL, and Neo4j locally using Docker Compose.
- Establish baseline prompt response latency on Apple Silicon M5.
- Create dummy data sets to verify connection pipelines.

### Week 4 — PRD Finalization & Phase 1 Prep
- Write and format the final project specification documents.
- Configure repository structure, setup linters, and CI configurations.
- Prepare Phase 1 sprints.

---

## 7. Risk Register

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| M5 Air RAM too small for concurrent DBs + LLM | High | High | Limit container resource pools; start DBs only during active tests. |
| LLM responses too slow for real-time agents | Medium | High | Rely on lightweight models (e.g. gemma3:4b) and queue requests asynchronously. |
| LangGraph complexity for 100 concurrent agents | Medium | Medium | Run agent cycles on distinct staggered tick cycles instead of global ticks. |
| Scope creep | High | High | Rigidly adhere to the Universe Alpha target scope. |

---

## 8. Glossary

- **Agent**: Autonomous AI entity that perceives, reasons, and acts.
- **Tick**: One simulation loop iteration.
- **Episodic Memory**: Log of specific events experienced by the NPC.
- **Semantic Memory**: Static knowledge base defining how things work.
- **Graph Memory**: Database tracking agent relationships, locations, and affiliations.
- **Ollama**: CPU/GPU optimized local runner for LLMs.

---

## ✅ Phase 0 Exit Criteria

- [ ] System architecture diagram finalized
- [ ] PRD written and reviewed
- [ ] PostgreSQL schema designed
- [ ] Qdrant collection schema defined
- [ ] Neo4j graph model designed
- [ ] LangGraph state machine skeleton drafted
- [ ] Ollama installed and running `gemma3:4b`
- [ ] Qdrant, Neo4j, and PostgreSQL running in Docker
- [ ] Local latency benchmarking completed
- [ ] Phase 1 sprint plan created
