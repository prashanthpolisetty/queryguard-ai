# Design decisions

## Why text to SQL?

PostgreSQL can combine relationships, apply precise filters, order prices and compute totals against current records. These operations fit structured data well. A vector index would require copying values and refreshing them after changes.

## Why two planning paths?

A local planner handles recognizable schema roles. It searches semantic tokens in identifiers, follows catalog paths and probes only matching labels. This keeps routine work fast and limits provider traffic. The provider can propose SQL when those rules do not recognize a question. Both paths share the validator and reader.

Gemini is optional. The default is gemini-3.6-flash, following [Google's migration notice](https://aistudio.google.com/docs/models/gemini-3.5-flash). Choose an available Flash model using [Google's model list](https://ai.google.dev/gemini-api/docs/models). A configured key permits real usage. Tests replace the provider and the unconfigured path escalates unsupported requests. SQL errors can trigger at most two new plans. Provider failures return a handoff. A 429 places planning on a short cooldown.

## Why deterministic responses?

A price or a delivery date can be reproduced from a specific cell. Discounts and calendar deadlines can be recomputed. Returning these small statements avoids exposing raw data to a second model. A missing match gives insufficient evidence for an unavailable claim. A measured zero or an exhausted, complete colour set can justify one.

## Tradeoffs

The planner can confuse similar concepts and cannot interpret every naming convention. A field called balance could refer to money or quantity. Inferred links can be coincidental. The catalog is a snapshot and schemas with over 10,000 discovered columns are refused. Queries returning more than the permitted window may be handed off. Free-form policy text is only partially understood. Multiple reads in a turn can see different commits. Native database privileges remain essential.

## Request boundaries

```mermaid
sequenceDiagram
 participant U as Customer
 participant A as API
 participant G as Gemini
 participant P as PostgreSQL
 U->>A: Question and session
 A->>P: Parameterized label probes
 P-->>A: Matching candidates
 opt Local plan unsupported
 A->>G: Masked task and filtered metadata
 G-->>A: Typed plan
 end
 A->>P: Validated bounded SELECT
 P-->>A: Temporary evidence
 A->>A: Recalculate and check claims
 A-->>U: Plain answer and handoff flag
```
