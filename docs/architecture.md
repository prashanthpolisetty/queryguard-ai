# Architecture

A single asynchronous worker owns a source registry and a session map. Each successful registration gets a random source ID, a pool and catalog metadata. Session keys pair that ID with the caller's conversation ID.

```mermaid
flowchart TD
 C[POST /connect] --> D[Validate destination and pin IP]
 D --> P[Create isolated pool]
 P --> S[Read catalog and check relationships]
 S --> R[In-memory source registry]
 Q[POST /chat] --> L[Acquire session lock]
 R --> L
 L --> I[Normalize and classify]
 I -->|Unsafe| H[Human handoff]
 I --> T[Select metadata and join paths]
 T --> A[Local plan]
 A --> V[Validate SQL AST]
 A -->|Unsupported| G[Gemini masked planning]
 G --> V
 V -->|Allowed| X[Bounded read-only query]
 V -->|Invalid generated plan| B{Retries left?}
 X -->|Generated query error| B
 B -->|Yes| G
 B -->|No| H
 X --> E[Local evidence and policy checks]
 E -->|Verified| F[Update filters and reply]
 E -->|Missing or unsafe| H
```

Four LangGraph nodes in `app/agents/workflow.py` combine related steps. The typed state is request-scoped. No persistent graph checkpointer is configured. Entity probes and the final lookup share the same validation and timeout boundary.

Catalog queries discover regular and partitioned tables. Key pairs preserve composite column order. Breadth-first search walks edges in either direction. Without a declared foreign key, the mapper checks compatible names, types, target uniqueness and live referential coverage for a bounded set of candidates. This verifies observed matches at registration time. The business meaning remains uncertain.

A local plan matches public labels and binds filters. Recognized policy phrases drive date or numerical comparisons. The renderer checks cited cells by identity, replays calculations and checks output vocabulary and numbers. Coverage counts those claims. Semantic relevance and policy interpretation require separate review.

The local console uses a separate fixture adapter. Official responses contain no traces.
