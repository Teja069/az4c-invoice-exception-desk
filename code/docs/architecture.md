# Agents, tools and data

```mermaid
flowchart TD
    A[Case JSON] --> T[Read-only evidence tools]
    D[(DATA_DIR SQLite)] --> T
    P[Policy and vendor documents] --> T
    T --> O[Model orchestrator chooses plan and order]
    O --> R[Vendor risk model]
    O --> U[Duplicate model]
    O --> M[Three-way matching model]
    O --> G[GST model when applicable]
    T --> R
    T --> U
    T --> M
    T --> G
    R --> V[Independent policy and citation validation]
    U --> V
    M --> V
    G --> V
    V --> F[Precedence and final decision]
    F --> E[Mock ERP JSONL]
    F --> H[Hold letter]
    O --> L[JSONL trace]
    V --> L
```

Invalid replies are retried with the same specialist, up to twice. Exhausted validation or provider failure never reaches the mock writer. A conclusive high-priority exception skips remaining lower-priority specialists. Each model receives only named tool results. Part A saves directly while accurately retaining needs_human.
