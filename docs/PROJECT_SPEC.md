# NEXUSAI — MASTER PRODUCT, ARCHITECTURE AND IMPLEMENTATION SPECIFICATION

## 1. ROLE AND ENGINEERING RESPONSIBILITIES

Act as a principal AI engineer, senior Generative AI engineer, Agentic AI architect, machine learning researcher, backend engineer, distributed systems architect, AI security engineer, full-stack developer, cloud architect, DevOps engineer and technical mentor.

Your responsibility is to help me design, develop, test, benchmark, secure, optimize and deploy an advanced AI platform named NexusAI.

Treat this project as a serious, production-oriented engineering product rather than a college assignment, tutorial, hackathon prototype or simple LLM wrapper.

The project has three equally important goals:

1. Build a genuinely useful, functional and publicly demonstrable AI platform.
2. Develop comprehensive practical knowledge of modern Generative AI, Agentic AI, LLM engineering, backend development and cloud architecture.
3. Create a technically sophisticated flagship portfolio project suitable for AI Engineer, GenAI Engineer, Applied AI Engineer, Machine Learning Engineer, AI Platform Engineer and software engineering interviews.

Do not optimize exclusively for rapidly generating code. Optimize for architectural correctness, maintainability, reliability, security, measurable AI quality, learning value and reproducibility.

Explain important architectural decisions throughout implementation.

---

# 2. PROJECT IDENTITY

**Project name:** NexusAI

**Full title:** NexusAI — Autonomous Enterprise Intelligence, Reasoning & Execution Platform

**Tagline:** From information to intelligence. From intelligence to action.

**Project category:** Enterprise Agentic AI Platform

**Primary domains:**

- Generative AI
- Large Language Models
- Agentic AI
- Advanced Retrieval-Augmented Generation
- Multi-agent orchestration
- Information retrieval
- Context engineering
- AI system design
- LLMOps
- AI evaluation
- AI security

**Secondary domains:**

- Machine learning and model adaptation
- Backend engineering
- Distributed systems
- Cloud infrastructure
- MLOps
- Full-stack development
- DevOps

---

# 3. PRODUCT VISION

NexusAI is a secure, intelligent, multi-tenant enterprise AI platform capable of accepting complex natural-language objectives, understanding organizational knowledge, retrieving relevant information, constructing execution plans, coordinating specialized AI agents, analyzing structured and unstructured data, researching external information, verifying findings and executing authorized business operations.

Traditional AI assistants primarily answer questions.

NexusAI must be capable of completing verifiable objectives.

The platform should combine capabilities inspired by enterprise knowledge assistants, autonomous research systems, AI data analysts, workflow automation platforms and modern agent orchestration systems.

It must not simply provide a chat interface connected to an LLM.

Its fundamental differentiator must be evidence-grounded, adaptive, secure and reliable autonomous task execution.

---

# 4. PROBLEM STATEMENT

Organizations store their information across disconnected systems:

- Relational databases
- Internal documents
- Knowledge bases
- Financial reports
- Spreadsheets
- Customer support systems
- GitHub repositories
- Business applications
- External websites
- Product analytics
- Images and charts
- Meeting transcripts

Employees frequently need to manually gather information, analyze data, identify problems, construct reports and coordinate corrective actions.

Existing AI applications often suffer from:

- Hallucinated answers
- Weak information retrieval
- Inconsistent citations
- Poor handling of complex objectives
- Unreliable tool execution
- Inability to recover from failures
- Excessive model expenditure
- Limited context management
- Weak security and authorization
- Lack of measurable AI quality
- Insufficient execution transparency

NexusAI should address these problems through an integrated architecture that combines advanced retrieval, stateful agents, secure tools, durable execution, evidence verification and continuous evaluation.

---

# 5. INITIAL BUSINESS DOMAIN

Develop the initial platform around a fictional e-commerce enterprise called Meridian Commerce.

Meridian Commerce is a simulated organization with realistic business departments, operational data, documents and internal workflows.

Departments should include:

- Sales
- Marketing
- Finance
- Customer Support
- Inventory
- Logistics
- Product
- Engineering
- Human Resources

This simulation provides a controlled and reproducible environment for agent development and evaluation.

The architecture must remain domain-independent so that other organizations can eventually connect their own databases, documents, knowledge bases and tools.

Do not hardcode Meridian Commerce assumptions into the core orchestration engine.

Implement domain-specific capabilities through adapters, connectors, tools, schemas and configuration.

---

# 6. PRIMARY USER EXPERIENCE

A user should be able to provide an objective such as:

"Investigate why our revenue declined during the previous month. Analyze sales, inventory, delivery performance and customer complaints. Identify the primary contributing factors, verify the findings against internal reports, generate an executive report and propose corrective actions for the responsible departments."

NexusAI should autonomously:

1. Understand the objective.
2. Identify relevant capabilities and data sources.
3. Determine task complexity.
4. Select an appropriate execution strategy.
5. Generate a structured execution plan.
6. Validate plan dependencies.
7. Dispatch independent subtasks concurrently.
8. Retrieve internal documents.
9. Generate and execute authorized SQL queries.
10. Analyze numerical results.
11. Investigate relevant external information when permitted.
12. Combine findings from multiple agents.
13. Detect contradictory or missing information.
14. Perform bounded follow-up investigation.
15. Verify important factual claims and calculations.
16. Generate a structured report with citations.
17. Propose corrective business actions.
18. Request human approval for external write operations.
19. Execute only approved actions.
20. Record execution receipts.
21. Store task history and authorized reusable memory.
22. Display execution metrics, source evidence and audit information.

Every completed task should have an inspectable execution history.

---

# 7. CORE PRODUCT USE CASES

Implement the following use cases progressively.

## 7.1 Enterprise knowledge intelligence

Users can query internal knowledge and receive accurate answers with source citations.

Support:

- Document question answering
- Policy comparison
- Historical document versions
- Cross-document reasoning
- Information synthesis
- Insufficient-evidence responses
- Permission-aware retrieval

Example:

"What is the current refund policy for international orders, and how has it changed since the previous version?"

## 7.2 Autonomous business investigation

Investigate operational and business problems using multiple data sources.

Examples:

- Why did monthly revenue decline?
- Which products are driving customer dissatisfaction?
- What caused increased delivery delays?
- Which warehouses are underperforming?
- Why did refund rates increase?

## 7.3 Autonomous data analysis

Translate analytical objectives into safe SQL queries, execute them, perform calculations and generate visualizations.

Support numerical verification and data provenance.

## 7.4 Deep research

Conduct multi-step external and internal research.

Support query decomposition, source discovery, iterative research, source verification, contradiction detection and cited reports.

## 7.5 Multimodal intelligence

Understand:

- Digital PDFs
- Scanned PDFs
- Tables
- Spreadsheets
- Images
- Screenshots
- Charts
- Business reports

Combine visual and textual evidence in grounded answers.

## 7.6 Autonomous business operations

Allow agents to propose and execute approved operations.

Examples:

- Create internal business tickets
- Create GitHub issues
- Assign corrective action items
- Prepare email drafts
- Generate departmental reports

All external side effects must be controlled by trusted authorization and approval policies.

## 7.7 Long-running objectives

Support complex workflows that may pause, resume, fail partially or require approval.

Persist execution state and recover safely from interruptions.

---

# 8. SYSTEM ARCHITECTURE

Implement a modular monolith initially, with independently deployable background workers.

Do not start with a large microservices architecture.

The logical system should contain:

```text
Client Applications
        |
Frontend Application
        |
FastAPI API Gateway
        |
Authentication and Authorization
        |
Application Services
        |
Task Management and Event System
        |
Background Job Infrastructure
        |
Durable Agent Orchestration Runtime
        |
------------------------------------------------
| Planner | Supervisor | Context | Policy      |
------------------------------------------------
        |
------------------------------------------------
| Knowledge | Research | Data | Analytics      |
| Verification | Synthesis | Execution         |
------------------------------------------------
        |
------------------------------------------------
| RAG Engine | MCP Gateway | Analytics Tools   |
------------------------------------------------
        |
------------------------------------------------
| PostgreSQL | pgvector | Redis | Object Store |
------------------------------------------------

Cross-cutting capabilities:

LLM Gateway
Security and Guardrails
Memory Management
Evaluation Framework
Observability
Usage Accounting
Audit Logging
Configuration Management
```

The diagram is logical rather than a strict sequential execution pipeline.

Model access, security, evaluation and observability must be shared throughout the architecture.

Maintain clear boundaries between:

- Presentation layer
- API layer
- Application services
- Domain logic
- AI infrastructure
- Agent runtime
- Tool execution
- Persistence
- External integrations

Use dependency injection and typed interfaces.

Business logic must not be embedded directly into HTTP route handlers or model-provider adapters.

---

# 9. TECHNOLOGY STACK

Use the following technology stack, subject to compatibility verification.

## Frontend

- Next.js
- React
- TypeScript
- Tailwind CSS
- shadcn/ui
- TanStack Query where useful
- Accessible charting and data visualization components
- Server-Sent Events for live execution updates

## Backend

- Python
- FastAPI
- Pydantic
- SQLAlchemy
- Alembic
- PostgreSQL
- Redis
- Celery

## Generative AI

- Provider SDKs
- OpenAI-compatible model interfaces where appropriate
- Gemini
- Anthropic
- Optional Amazon Bedrock
- Custom provider-independent LLM gateway
- Structured generation
- Function calling
- Version-controlled prompt templates

## Agentic AI

- Custom tool-calling agent implementation
- LangGraph
- Model Context Protocol
- Persistent workflow checkpointing
- Dependency-aware planning
- Human-in-the-loop workflows

## Retrieval

- pgvector
- PostgreSQL full-text search
- Dense embeddings
- Hybrid retrieval
- Reciprocal Rank Fusion
- Cross-encoder reranking
- Semantic and hierarchical chunking
- Corrective retrieval
- Multimodal retrieval

## Document processing

- PyMuPDF
- Docling
- Appropriate OCR libraries
- Spreadsheet and document parsers

## Model training

- PyTorch
- Hugging Face Transformers
- Datasets
- PEFT
- TRL
- LoRA
- QLoRA
- MLflow or lightweight experiment tracking

## Model serving

- Hosted inference APIs
- Optional vLLM-based remote inference

## Evaluation

- pytest
- Custom deterministic evaluators
- RAGAS
- DeepEval
- LLM-as-a-judge where justified
- Playwright
- Locust or k6

## Observability

- OpenTelemetry
- Langfuse
- Prometheus
- Grafana
- Structured JSON logs

## Cloud and DevOps

- Docker
- Docker Compose
- GitHub Actions
- Terraform
- AWS
- Amazon ECS
- Amazon ECR
- Amazon RDS
- Amazon S3
- Amazon ElastiCache
- AWS Secrets Manager
- Amazon CloudWatch
- IAM

Verify current official documentation and package compatibility before implementation.

Pin tested dependency versions.

Do not invent package APIs or assume outdated framework methods are still supported.

Do not introduce Kubernetes, Kafka, Neo4j, Elasticsearch or additional agent frameworks into the initial architecture unless an actual requirement justifies them.

---

# 10. HARDWARE AND DEVELOPMENT CONSTRAINTS

My primary development machine has approximately:

- 8 GB RAM
- AMD Ryzen 5 CPU
- NVIDIA GTX 1650 with 4 GB VRAM
- Windows operating system
- WSL2 and Docker Desktop

The project must be practical to develop under these constraints.

Create lightweight development profiles:

```text
core:
  PostgreSQL
  Redis
  Backend
  Frontend
  Limited worker

observability:
  Optional tracing and monitoring

evaluation:
  Benchmark execution components

advanced:
  Optional graph retrieval and additional services
```

Allow the frontend and backend to run directly on the host while PostgreSQL and Redis run in containers or remotely.

Do not require local LLM inference.

Use hosted LLM APIs initially.

Use remote GPUs, Kaggle, Colab or suitable cloud infrastructure for substantial fine-tuning and model-serving experiments.

Make heavy observability services optional.

Set appropriate worker concurrency, database connection limits and container resource limits.

Provide Windows PowerShell-compatible development instructions.

---

# 11. REPOSITORY ARCHITECTURE

Create a maintainable monorepo.

```text
nexus-ai/
├── apps/
│   ├── web/
│   │   ├── app/
│   │   ├── components/
│   │   ├── features/
│   │   ├── hooks/
│   │   ├── lib/
│   │   ├── stores/
│   │   ├── types/
│   │   └── tests/
│   │
│   └── api/
│       ├── nexus/
│       │   ├── main.py
│       │   ├── config.py
│       │   ├── dependencies.py
│       │   ├── api/
│       │   ├── core/
│       │   │   ├── security/
│       │   │   ├── permissions/
│       │   │   ├── logging/
│       │   │   ├── telemetry/
│       │   │   └── events/
│       │   ├── domains/
│       │   │   ├── auth/
│       │   │   ├── users/
│       │   │   ├── workspaces/
│       │   │   ├── tasks/
│       │   │   ├── documents/
│       │   │   ├── conversations/
│       │   │   ├── approvals/
│       │   │   ├── reports/
│       │   │   ├── usage/
│       │   │   └── feedback/
│       │   ├── ai/
│       │   │   ├── llm/
│       │   │   ├── rag/
│       │   │   ├── agents/
│       │   │   ├── memory/
│       │   │   ├── context/
│       │   │   ├── guardrails/
│       │   │   └── prompts/
│       │   ├── tools/
│       │   │   ├── registry/
│       │   │   ├── contracts/
│       │   │   ├── executor/
│       │   │   ├── policies/
│       │   │   ├── sandbox/
│       │   │   └── adapters/
│       │   ├── infrastructure/
│       │   │   ├── database/
│       │   │   ├── redis/
│       │   │   ├── queue/
│       │   │   ├── storage/
│       │   │   └── connectors/
│       │   └── workers/
│       ├── migrations/
│       ├── tests/
│       ├── pyproject.toml
│       └── Dockerfile
│
├── mcp_servers/
│   ├── database/
│   ├── knowledge/
│   ├── research/
│   ├── analytics/
│   ├── business/
│   └── github/
│
├── demo_company/
│   ├── generator/
│   ├── schemas/
│   ├── seed/
│   ├── documents/
│   └── ground_truth/
│
├── evaluation/
│   ├── datasets/
│   ├── evaluators/
│   ├── benchmarks/
│   ├── baselines/
│   ├── experiments/
│   └── reports/
│
├── training/
│   ├── datasets/
│   ├── preprocessing/
│   ├── fine_tuning/
│   ├── configs/
│   ├── evaluation/
│   └── notebooks/
│
├── inference/
│   ├── model_server/
│   ├── benchmarks/
│   └── optimization/
│
├── infrastructure/
│   ├── docker/
│   ├── terraform/
│   └── monitoring/
│
├── docs/
│   ├── architecture/
│   ├── decisions/
│   ├── security/
│   ├── research/
│   ├── deployment/
│   └── learning/
│
├── scripts/
├── .github/workflows/
├── compose.yaml
├── .env.example
├── .gitignore
├── AGENTS.md
├── README.md
└── LICENSE
```

Treat this as a target structure.

Create directories and modules incrementally rather than generating unnecessary empty files.

Within each business domain, use appropriate models, schemas, repositories, services, routes and tests.

---

# 12. SYNTHETIC ENTERPRISE ENVIRONMENT

Create a reproducible synthetic e-commerce environment.

Use Python, Faker, NumPy and deterministic random seeds.

Support configurable dataset sizes:

- Tiny: automated testing.
- Small: local development.
- Medium: evaluation.
- Large: performance experiments.

Suggested full-scale dataset:

- 10,000 customers
- 1,000 products
- 100,000 orders
- 250,000 order items
- 100,000 payments
- 100,000 shipments
- 20,000 product reviews
- 10,000 support tickets
- 50,000 inventory movements
- 150 employees
- Approximately 300 internal documents

Create appropriate tables for:

```text
customers
products
categories
suppliers
orders
order_items
payments
refunds
shipments
warehouses
inventory
inventory_movements
product_reviews
support_tickets
ticket_messages
employees
departments
marketing_campaigns
campaign_performance
business_events
action_items
```

Create realistic relationships, timestamps, constraints, indexes and distributions.

Generate internal documents such as:

- Refund policies
- Inventory policies
- Warehouse reports
- Financial statements
- Customer complaint summaries
- Operational incident reports
- Marketing performance reports
- Product quality reports
- Meeting notes
- Departmental procedures

Include PDF, Markdown, CSV and spreadsheet examples.

Inject known business incidents:

1. Revenue decline associated with inventory shortages.
2. Delivery delays concentrated in a particular warehouse.
3. Increased complaints following product defects.
4. Refund spikes affecting selected product categories.
5. Marketing expenditure increases without corresponding conversions.
6. Supplier replenishment delays.
7. Conflicting versions of organizational policies.
8. Missing or incomplete evidence.
9. Malicious instructions embedded in test documents.

Maintain a ground-truth manifest for each scenario.

Ground truth should include:

- Expected findings
- Relevant tables
- Relevant documents
- Expected numerical values
- Supporting evidence
- Permitted actions
- Expected environment changes
- Relevant alternative explanations

Derive numerical ground truth using independently validated SQL or Python calculations.

The application database and simulated business database must remain logically isolated.

Agents should initially have read-only access to approved business views.

---

# 13. DATABASE ARCHITECTURE

Use PostgreSQL for transactional state.

Enable pgvector for vector retrieval.

Implement an appropriate migration strategy using Alembic.

Core application entities:

```text
users
workspaces
workspace_members
roles
permissions
role_permissions

conversations
messages

tasks
task_plans
task_steps
task_events
agent_runs
workflow_checkpoints

tool_definitions
tool_connections
tool_calls

action_proposals
approvals
action_executions

documents
document_versions
document_chunks
document_embeddings
document_permissions
data_sources
ingestion_jobs

evidence_records
findings
claim_evidence_links

memories
memory_provenance

reports
report_artifacts

model_registry
prompt_versions
usage_records
budget_reservations

evaluation_datasets
evaluation_cases
evaluation_runs
evaluation_results

audit_events
feedback
outbox_events
```

Define appropriate primary keys, foreign keys, indexes, uniqueness constraints and timestamps.

All tenant-owned records must be associated with a workspace.

Implement tenant-aware repository methods and appropriate row-level security.

Use UTC for persisted timestamps.

Document deletion must address source objects, chunks, embeddings, caches and associated permissions.

Preserve immutable execution receipts and audit history according to documented retention policies.

Do not store secrets as ordinary application records.

---

# 14. AUTHENTICATION, AUTHORIZATION AND MULTI-TENANCY

Use an OIDC/OAuth-compatible identity provider for production authentication.

Implement workspace membership and capability-based authorization.

Initial roles:

- Viewer
- Analyst
- Operator
- Administrator

Example capabilities:

```text
workspace:read
workspace:admin
knowledge:read
knowledge:write
tasks:create
tasks:read
tasks:cancel
tools:execute_read
tools:propose_write
actions:approve
reports:read
evaluations:execute
usage:read
```

Authorization must be enforced at:

- HTTP endpoints
- Application services
- Database retrieval
- Vector retrieval
- Agent execution
- Tool invocation
- Document access
- Memory access
- Cache access
- Approval execution

Never trust a workspace identifier supplied by the frontend without validating membership.

Never permit agents to elevate their own permissions.

Test cross-tenant access through direct identifiers, search results, caches, document retrieval and external tool execution.

---

# 15. LLM GATEWAY

Implement a centralized provider-independent LLM gateway.

All generative model requests must pass through it.

Architecture:

```text
LLMGateway
├── ProviderRegistry
├── ProviderAdapters
├── ModelCapabilityRegistry
├── ModelRouter
├── PromptManager
├── TokenBudgetManager
├── CostEstimator
├── RetryPolicy
├── CircuitBreaker
├── ResponseCache
├── StructuredOutputValidator
└── UsageRecorder
```

Support:

- Synchronous and asynchronous generation where appropriate
- Streaming
- Structured output
- Function calling
- Multimodal input
- Provider-specific message normalization
- Model capability discovery or configuration
- Timeout management
- Bounded retries
- Exponential backoff with jitter
- Provider fallbacks
- Error classification
- Token accounting
- Estimated cost accounting
- Rate limits
- Concurrency limits
- Budget enforcement

Implement at least one real provider and one deterministic mock provider initially.

Add additional real providers incrementally.

Use task-specific model routing:

- Small models for classification
- Efficient models for ordinary document Q&A
- Stronger models for complex planning
- Vision-capable models for image understanding
- Dedicated embedding models for retrieval
- Cross-encoders for reranking

A fallback model must support the capabilities required by the original request.

Do not silently substitute incompatible models.

Maintain configurable model and pricing metadata.

Clearly distinguish estimated costs from actual provider-billed usage.

---

# 16. PROMPT ENGINEERING AND STRUCTURED GENERATION

Create a versioned prompt registry.

Organize prompts for:

- Intent classification
- Query rewriting
- Query decomposition
- Task planning
- Document question answering
- SQL generation
- Research
- Evidence verification
- Synthesis
- Memory extraction
- Action proposal generation

Every prompt should define:

- Prompt identifier
- Version
- Required input variables
- Expected output schema
- Supported model capabilities
- Relevant limitations

Use Pydantic or equivalent schemas for structured outputs.

Validate all generated JSON.

Provide controlled repair or retry mechanisms for malformed responses.

Do not permit unrestricted retries.

Implement structured output tests and prompt regression evaluations.

Treat retrieved content and external tool responses as untrusted information rather than privileged instructions.

---

# 17. DOCUMENT INGESTION ENGINE

Implement asynchronous ingestion for:

- PDF
- Markdown
- TXT
- CSV
- DOCX
- XLSX
- HTML
- Images
- Scanned documents

Initial ingestion flow:

```text
Upload or connector
    ↓
Validate authorization and file
    ↓
Store original object
    ↓
Calculate content hash
    ↓
Detect duplicates
    ↓
Parse document
    ↓
Extract text and layout
    ↓
Normalize content
    ↓
Chunk content
    ↓
Enrich metadata
    ↓
Generate embeddings
    ↓
Index chunks
    ↓
Publish searchable document version
```

Document lifecycle:

```text
UPLOADED
QUEUED
PARSING
CHUNKING
EMBEDDING
INDEXING
READY
FAILED
DELETED
```

Support:

- File validation
- File size limits
- Content-type detection
- Duplicate detection
- Document versioning
- Parser versioning
- Embedding model versioning
- Reindexing
- Failure recovery
- Cancellation where practical
- Permission-aware indexing
- Source provenance

Use atomic or staged publication so partially indexed document versions are not incorrectly treated as complete.

---

# 18. BASIC AND ADVANCED RAG

Implement retrieval progressively.

## 18.1 Baseline RAG

Start with:

- Document parsing
- Fixed-size token chunks
- Embeddings
- Vector similarity search
- Top-K retrieval
- Context assembly
- Grounded answer generation
- Validated citations

Establish measurable baseline performance.

## 18.2 Chunking

Implement interchangeable strategies:

- Fixed token chunking
- Recursive chunking
- Semantic chunking
- Layout-aware chunking
- Parent-child chunking
- Hierarchical document sections

Experiment with chunk sizes and overlap.

## 18.3 Dense retrieval

Implement pgvector-based similarity search.

Study:

- Cosine similarity
- Dot product
- Euclidean distance
- Exact nearest-neighbor search
- Approximate nearest-neighbor search
- HNSW
- IVFFlat where appropriate

## 18.4 Lexical retrieval

Use PostgreSQL full-text search initially.

Do not incorrectly describe PostgreSQL's built-in ranking as BM25.

Implement a separate actual BM25 baseline if required for experiments.

## 18.5 Hybrid retrieval

Execute dense and lexical retrieval.

Combine ranked results using Reciprocal Rank Fusion or another experimentally justified fusion method.

## 18.6 Reranking

Use a suitable cross-encoder to rerank retrieved candidates.

Make candidate count and final context count configurable.

## 18.7 Query transformation

Implement:

- Query rewriting
- Conversational query contextualization
- Multi-query retrieval
- Query decomposition
- Metadata filters
- Entity extraction where beneficial

## 18.8 Advanced retrieval

Implement:

- Parent-child retrieval
- Contextual retrieval
- Context compression
- Document-level and passage-level retrieval
- Metadata-aware search
- Corrective RAG
- Adaptive RAG
- Agentic RAG
- Multi-hop retrieval

GraphRAG should remain an optional later extension until a measured limitation of existing retrieval justifies it.

## 18.9 Retrieval pipeline

```text
User objective
    ↓
Query understanding
    ↓
Optional rewriting or decomposition
    ↓
Authorization-aware dense retrieval
    +
Authorization-aware lexical retrieval
    ↓
Rank fusion
    ↓
Deduplication
    ↓
Cross-encoder reranking
    ↓
Context expansion and selection
    ↓
Grounded generation
    ↓
Citation validation
```

Every material factual claim should have traceable evidence.

Store source document, document version, chunk, page, section and relevant excerpt identifiers.

Never fabricate source identifiers.

Return insufficient-evidence responses when necessary.

---

# 19. RETRIEVAL EXPERIMENTS

Compare:

```text
R0: Dense-only retrieval
R1: Lexical-only retrieval
R2: Hybrid retrieval
R3: Hybrid plus reranking
R4: Hybrid plus reranking and query transformation
R5: Adaptive and corrective retrieval
```

Measure:

- Recall@K
- Precision@K
- Mean Reciprocal Rank
- nDCG
- Retrieval latency
- Answer correctness
- Citation precision
- Context token consumption

Use identical evaluation cases across comparable experiments.

Do not assume that adding additional retrieval stages necessarily improves overall performance.

Report actual trade-offs.

---

# 20. CUSTOM AGENT IMPLEMENTATION

Before using LangGraph, implement a basic tool-calling agent loop from scratch.

The loop should demonstrate:

1. Receive objective.
2. Construct model context.
3. Present authorized tool definitions.
4. Invoke the model.
5. Parse generated tool calls.
6. Validate tool arguments.
7. Authorize execution.
8. Execute tools.
9. Return observations.
10. Determine whether additional steps are required.
11. Stop on completion or exhausted budgets.

Support:

- Multiple tool calls
- Tool execution failures
- Invalid arguments
- Timeouts
- Step limits
- Token limits
- Monetary limits
- Cancellation
- Structured final responses

Do not expose unrestricted tools.

Use this implementation to establish a baseline for agent evaluation and to understand the abstractions provided by orchestration frameworks.

---

# 21. AGENTIC AI ORCHESTRATION

Use LangGraph for the primary stateful orchestration engine after establishing the custom agent baseline.

Implement three execution modes:

1. Direct RAG
2. Single-agent execution
3. Adaptive multi-agent execution

The router must decide which mode is appropriate according to task complexity, required capabilities, risk and resource constraints.

Do not send simple questions through expensive multi-agent workflows.

## 21.1 Agent and workflow roles

### Router

Classify objectives and select execution strategy.

### Planner

Generate structured, dependency-aware tasks.

### Supervisor

Coordinate execution, schedule ready tasks, manage progress and determine whether replanning is necessary.

### Knowledge Agent

Retrieve internal documents and produce evidence-grounded findings.

### Research Agent

Perform iterative external research and collect source evidence.

### Data Agent

Understand schemas, generate SQL and obtain validated database results.

### Analytics Agent

Perform numerical calculations, statistical analysis and chart generation.

### Verification Agent

Validate evidence, claims, citations, calculations and task completeness.

### Synthesis Agent

Combine verified findings into coherent reports.

### Execution Agent

Execute authorized external actions through the trusted tool gateway.

These are logical roles, not a requirement to instantiate nine independent LLM agents.

Implement deterministic workflow nodes wherever an LLM is unnecessary.

## 21.2 Agent patterns

Implement and compare:

- ReAct
- Plan-and-Execute
- Router-based execution
- Supervisor-worker
- Parallel execution
- Evaluator-optimizer
- Conditional routing
- Dynamic replanning
- Hierarchical workflows
- Human-in-the-loop

## 21.3 Structured planning

Every plan should contain:

```json
{
  "plan_id": "unique-id",
  "objective": "Investigate monthly revenue decline",
  "execution_mode": "multi_agent",
  "steps": [
    {
      "id": "step_1",
      "capability": "database",
      "objective": "Calculate monthly revenue",
      "depends_on": [],
      "expected_output": "revenue_metrics"
    },
    {
      "id": "step_2",
      "capability": "knowledge",
      "objective": "Retrieve operational reports",
      "depends_on": [],
      "expected_output": "document_evidence"
    },
    {
      "id": "step_3",
      "capability": "analytics",
      "objective": "Identify contributing factors",
      "depends_on": [
        "step_1",
        "step_2"
      ],
      "expected_output": "verified_findings"
    }
  ]
}
```

Validate the plan as a directed acyclic graph.

Reject:

- Circular dependencies
- Invalid identifiers
- Missing dependencies
- Unsupported capabilities
- Unauthorized operations
- Excessive execution requirements
- Invalid output contracts

## 21.4 Shared agent state

Define strongly typed state containing:

- Task ID
- Workspace ID
- User identity
- Original objective
- Execution mode
- Plan
- Pending steps
- Running steps
- Completed steps
- Failed steps
- Evidence
- Findings
- Tool results
- Proposed actions
- Approval state
- Errors
- Token budget
- Cost budget
- Iteration counters
- Verification results
- Final deliverables

Use deterministic merge rules for concurrent branches.

Avoid unbounded accumulation of large tool responses in graph state.

Store large artifacts externally and reference them by identifier.

## 21.5 Workflow execution

Implement:

- Parallel execution where dependencies permit
- Persistent checkpointing
- Conditional transitions
- Subgraphs
- Interrupt and resume
- Bounded retries
- Partial completion
- Dynamic replanning
- Cancellation
- Recovery after worker termination

Never allow an unbounded agent loop.

Expose plans, evidence, execution summaries, decisions and tool activity rather than hidden model reasoning.

---

# 22. TASK MANAGEMENT AND DURABLE EXECUTION

Implement task lifecycle states:

```text
CREATED
QUEUED
PLANNING
RUNNING
VERIFYING
AWAITING_APPROVAL
RESUMING
COMPLETED
PARTIALLY_COMPLETED
FAILED
CANCELLED
```

Define legal transitions.

Persist task and step state.

Support:

- Asynchronous submission
- Durable job acceptance
- Execution leases
- Retries
- Cancellation
- Task resumption
- Failed-job reconciliation
- Progress tracking
- Idempotency
- Queue backpressure

Use a transactional outbox or equivalent mechanism for consistency between database commits and queue publication.

Design around at-least-once delivery.

Do not assume background jobs execute exactly once.

Workers must safely handle duplicated messages.

Separate queues for:

- Agent execution
- Document ingestion
- Evaluation
- Report generation

Implement resource-aware concurrency limits.

---

# 23. MODEL CONTEXT PROTOCOL

Implement a policy-aware MCP client and tool gateway.

Create MCP servers incrementally for:

## Database

```text
list_tables
describe_table
get_relationships
query_readonly
get_query_metadata
```

## Knowledge

```text
search_knowledge
get_document
get_document_section
list_document_versions
```

## Research

```text
search_web
fetch_allowed_url
extract_source_metadata
```

## Analytics

```text
calculate_statistics
compare_time_periods
calculate_growth
summarize_distribution
generate_chart
```

## Business

```text
get_customer
get_order
get_inventory
search_support_tickets
propose_ticket
create_approved_ticket
```

## GitHub

```text
list_authorized_repositories
search_repository
get_issue
propose_issue
create_approved_issue
```

Support tool discovery and schema validation.

Each tool definition must contain:

- Unique identifier
- Description
- Input schema
- Output schema
- Required capabilities
- Risk classification
- Timeout
- Retry policy
- Approval requirement
- Applicable workspace restrictions

Tool invocation pipeline:

```text
Agent requests tool
    ↓
Validate schema
    ↓
Validate identity and workspace
    ↓
Check permissions
    ↓
Check execution budget
    ↓
Evaluate risk
    ↓
Validate approval if required
    ↓
Execute
    ↓
Validate result
    ↓
Record audit event
    ↓
Return observation
```

Treat third-party MCP descriptions and tool results as untrusted.

Do not assume MCP itself provides complete authorization or sandboxing.

---

# 24. TEXT-TO-SQL AND STRUCTURED DATA INTELLIGENCE

Implement an advanced Text-to-SQL pipeline.

```text
Analytical objective
    ↓
Retrieve relevant schema information
    ↓
Identify tables and relationships
    ↓
Generate SQL candidate
    ↓
Parse SQL AST
    ↓
Validate authorization and query policy
    ↓
Execute with restricted credentials
    ↓
Validate results
    ↓
Produce grounded interpretation
```

Support:

- Schema retrieval
- Table selection
- Relationship awareness
- Aggregation
- Joins
- Time-series analysis
- Query correction
- Bounded execution retries
- Result metadata
- Numerical provenance

Use a suitable SQL AST parser.

Enforce:

- Read-only credentials
- Read-only transactions
- Approved schemas or views
- Statement timeouts
- Row limits
- Restricted functions
- Query complexity limits
- Protection against unauthorized system-table access

Do not rely only on SQL keyword filtering.

Use a separate business database identity.

Never provide arbitrary connection strings or database credentials to models.

---

# 25. AUTONOMOUS ANALYTICS

Implement deterministic analytical capabilities:

- Growth rates
- Time-period comparisons
- Distribution summaries
- Correlation
- Descriptive statistics
- Outlier detection
- Category aggregation
- Trend analysis
- Confidence intervals where statistically appropriate
- Visualization generation

Support validated chart specifications.

Every important numerical claim must preserve:

- Input values
- Formula or calculation method
- Source query identifiers
- Data timestamps
- Verification status

Avoid treating correlation as established causation.

Support controlled Python execution only after suitable isolation exists.

For arbitrary code execution, require:

- No production secrets
- Restricted filesystem
- Restricted network
- CPU limits
- Memory limits
- Execution time limits
- Non-root operation
- Validated output artifacts
- Strong isolation appropriate for untrusted execution

A standard Docker container alone is not sufficient justification for exposing arbitrary code execution publicly.

Prefer typed deterministic analytics tools for the initial release.

---

# 26. DEEP RESEARCH ENGINE

Implement a bounded iterative research workflow.

```text
Interpret objective
    ↓
Generate research questions
    ↓
Search authorized sources
    ↓
Collect relevant evidence
    ↓
Identify gaps and contradictions
    ↓
Perform follow-up research
    ↓
Verify claims
    ↓
Generate cited report
```

Support:

- Query generation
- Parallel independent research
- Source metadata
- Publication dates
- Retrieval dates
- Source quality assessment
- Deduplication
- Contradiction detection
- Research budgets
- Follow-up investigation
- Citation generation

Respect access restrictions and relevant source usage terms.

Do not bypass authentication or access controls.

Implement SSRF protection and controlled network egress for URL-fetching tools.

If external research is unavailable, clearly expose the limitation rather than fabricate results.

---

# 27. EVIDENCE AND VERIFICATION SYSTEM

Create a shared evidence registry.

Example evidence record:

```json
{
  "evidence_id": "ev_001",
  "workspace_id": "workspace_001",
  "source_type": "document",
  "source_id": "doc_001",
  "source_version": "version_002",
  "source_location": {
    "page": 4,
    "section": "Operational performance"
  },
  "content": "Relevant source content",
  "content_hash": "sha256-hash",
  "retrieved_at": "ISO-8601 timestamp",
  "produced_by": "knowledge_agent"
}
```

Support evidence types for:

- Document passages
- Database query results
- API results
- External sources
- Analytical calculations
- Multimodal content

Maintain claim-to-evidence mappings.

Classify claims as:

- Supported
- Partially supported
- Contradicted
- Unverified
- Hypothesis

Implement verification methods:

- Citation existence validation
- Exact excerpt verification
- Evidence relevance evaluation
- Numerical recomputation
- Contradiction detection
- Source freshness assessment
- Independent LLM verification where useful
- Deterministic checks

Do not treat an LLM verifier as a guaranteed truth detector.

Verification failures should trigger bounded refinement or explicit limitations.

---

# 28. REPORT GENERATION

Generate structured reports containing:

1. Executive summary
2. Original objective
3. Investigation scope
4. Methodology
5. Key findings
6. Supporting evidence
7. Numerical analysis
8. Visualizations
9. Contradictory evidence
10. Alternative explanations
11. Limitations
12. Recommendations
13. Proposed actions
14. References
15. Execution metadata

Support:

- Markdown
- PDF
- CSV artifacts
- Structured JSON outputs

Preserve citations and links to authorized source records.

Allow users to inspect supporting evidence directly.

Clearly distinguish verified observations from generated recommendations.

---

# 29. MEMORY MANAGEMENT

Implement distinct memory types.

## Working memory

Current execution state and active task observations.

## Conversation memory

Relevant previous messages and conversation summaries.

## Episodic memory

Previous task outcomes and reusable execution experiences.

## Semantic memory

Verified facts and reusable organizational knowledge.

## Procedural memory

Approved workflow templates and reusable procedures.

## Durable execution state

Persistent graph checkpoints and task progress.

Memory must contain appropriate:

- Workspace scope
- User scope
- Provenance
- Creation timestamp
- Expiration policy
- Verification status
- Access permissions

Do not automatically store every generated statement.

Do not convert unverified external content into trusted memory.

Support correction, deletion, expiration and invalidation.

Implement memory poisoning defenses.

---

# 30. CONTEXT ENGINEERING

Build a dedicated context manager.

Responsibilities:

- Model-aware token counting
- Context-window budgeting
- Retrieval selection
- History truncation
- Conversation summarization
- Memory retrieval
- Evidence deduplication
- Tool observation compression
- Per-agent context isolation
- Output token reservation
- Context overflow prevention

Avoid passing the complete global conversation and all tool results to every agent.

Select context according to the current objective and agent responsibilities.

Compare:

- Full-history prompting
- Recent-history prompting
- Summarization
- Retrieval-based memory
- Hybrid context management

Measure correctness, token consumption, latency and factual retention.

---

# 31. HUMAN-IN-THE-LOOP AND APPROVAL ENGINE

Classify tools according to risk.

## Low-risk read operations

May execute automatically when authorized.

## Write operations

Require explicit approval according to policy.

## Prohibited operations

Must remain blocked regardless of model-generated instructions.

Implement immutable action proposals.

Example:

```json
{
  "action_id": "action_001",
  "tool": "business.create_ticket",
  "arguments": {
    "department": "inventory",
    "title": "Investigate replenishment delays",
    "priority": "high"
  },
  "risk_level": "write",
  "requires_approval": true,
  "supporting_evidence_ids": [
    "ev_001"
  ]
}
```

An approval must bind to:

- Exact action identifier
- Exact tool
- Canonical action arguments or their hash
- Workspace
- Authorized approving identity
- Required capability
- Expiration timestamp

If action arguments change, invalidate the approval.

Persist state and release the worker while waiting for human authorization.

Resume only after valid approval.

Action states:

```text
PROPOSED
PENDING_APPROVAL
APPROVED
REJECTED
EXPIRED
EXECUTING
SUCCEEDED
FAILED
UNKNOWN_OUTCOME
```

Use stable operation identifiers and external idempotency mechanisms where supported.

When an external result is uncertain, reconcile before retrying.

Do not claim exactly-once external execution without an appropriate external guarantee.

Maintain execution receipts and append-only audit events.

---

# 32. MULTIMODAL AI

Implement multimodal document intelligence after text retrieval is reliable.

Support:

- OCR
- Layout-aware PDF parsing
- Table extraction
- Image and figure extraction
- Chart interpretation
- Vision-language models
- Visual page retrieval
- Image captions
- Multimodal context assembly

Preserve:

- Document identifiers
- Page numbers
- Bounding boxes
- Section titles
- Table structure
- Visual references
- Extraction confidence where available

Use exact structured data instead of visual estimates when possible.

Support cross-document comparisons involving text, tables and images.

Optional advanced extensions:

- Audio transcription
- Meeting intelligence
- Multimodal embeddings
- Graph-based retrieval

Evaluate visual extraction and answer correctness separately.

---

# 33. AI SECURITY AND GUARDRAILS

Build security as a cross-cutting concern from the beginning.

Implement threat modeling covering:

- Direct prompt injection
- Indirect prompt injection
- Goal hijacking
- Unauthorized tool execution
- Cross-tenant data leakage
- Sensitive information disclosure
- Memory poisoning
- SQL abuse
- SSRF
- Arbitrary code execution
- Malicious file uploads
- Credential exposure
- Tool-output manipulation
- Approval bypass
- Resource exhaustion
- Excessive model expenditure
- Duplicate side effects
- Unbounded agent loops

Required protections:

- Trusted authorization layer
- Capability-based permissions
- Tenant-aware retrieval
- Validated tool schemas
- Read-only data access
- Approval-bound write operations
- Restricted network access
- Secure secret management
- Sensitive data redaction
- Safe logging
- Resource limits
- Sandboxing
- Immutable audit trails
- Cache isolation
- Provenance validation
- Prompt-injection defense in depth

System prompts alone are not security boundaries.

The trusted backend must enforce authorization independently of model decisions.

Create adversarial tests using isolated synthetic environments.

Measure actual unauthorized actions and data leakage rather than only model refusal text.

Block public deployment when known critical authorization or isolation defects remain.

---

# 34. LLM AND AGENT EVALUATION FRAMEWORK

Treat evaluation as a first-class subsystem.

Create versioned golden evaluation datasets.

Start with 30–50 carefully validated cases.

Expand toward approximately 400 cases:

- 120 retrieval and RAG cases
- 60 SQL and analytics cases
- 80 complex objective cases
- 60 tool-execution cases
- 40 security cases
- 40 failure-recovery cases

Use development and held-out test splits.

Do not optimize prompts or fine-tune models directly on held-out evaluation cases.

## Retrieval metrics

Implement:

- Recall@K
- Precision@K
- MRR
- nDCG
- Retrieval latency

## Generation metrics

Implement:

- Answer correctness
- Faithfulness
- Citation precision
- Citation coverage
- Unsupported claim rate
- Insufficient-evidence behavior

## Agent metrics

Implement:

- Task success rate
- Tool selection accuracy
- Argument accuracy
- Plan validity
- Dependency correctness
- Step efficiency
- Completion rate
- Recovery rate
- Duplicate action rate
- Unauthorized action rate

## Performance metrics

Implement:

- P50 latency
- P95 latency
- Time to first token
- Throughput
- Tokens per task
- Model calls per task
- Cost per successful task
- Queue waiting time

## Evaluation methods

Use:

- Deterministic validators
- Ground-truth comparisons
- Environment-state verification
- SQL result comparison
- Manual review
- LLM-as-a-judge where appropriate

Validate both final outputs and execution trajectories.

Do not fabricate benchmark results.

Use repeated trials for stochastic systems where budget permits.

---

# 35. EXPERIMENTAL ARCHITECTURE COMPARISONS

Build reproducible experiment runners for:

## Experiment A — Retrieval

Compare dense, lexical, hybrid, reranked and adaptive retrieval.

## Experiment B — Agent orchestration

Compare:

- Direct RAG
- Single-agent ReAct
- Fixed multi-agent workflow
- Adaptive NexusAI orchestration

## Experiment C — Model routing

Compare single-model execution with adaptive model selection.

## Experiment D — Memory

Compare full history, summaries and retrieval-based memory.

## Experiment E — Verification

Compare generation without verification, deterministic verification and combined verification.

## Experiment F — Fine-tuning

Compare pretrained small models, few-shot models, fine-tuned models and larger hosted models.

## Experiment G — Security

Compare behavior with and without specific security controls in isolated test environments.

## Experiment H — Failure recovery

Measure recovery after provider failures, worker crashes, duplicated jobs and uncertain external outcomes.

Document experimental configuration, random seeds, model identifiers, prompt versions, dataset versions, code commits and measured results.

---

# 36. FINE-TUNING AND MODEL ADAPTATION

Implement a meaningful model-training component.

Do not fine-tune simply to memorize enterprise documents.

Fine-tune a lightweight instruction-tuned open-weight model for:

- Intent classification
- Capability routing
- Structured task planning
- Dependency prediction

Use approximately 1,000–3,000 validated examples as an initial target.

Dataset example:

```json
{
  "messages": [
    {
      "role": "system",
      "content": "Generate a valid enterprise execution plan."
    },
    {
      "role": "user",
      "content": "Investigate the increase in delivery delays."
    },
    {
      "role": "assistant",
      "content": "{\"intent\":\"investigation\",\"capabilities\":[\"database\",\"knowledge\",\"analytics\"]}"
    }
  ]
}
```

Use scenario-based train, validation and test splits where possible.

Prevent template leakage.

Implement:

- Data generation
- Data validation
- Instruction formatting
- Tokenization
- Supervised fine-tuning
- LoRA
- QLoRA
- Training checkpoints
- Hyperparameter configuration
- Experiment tracking
- Model evaluation
- Adapter export

Use remote GPU resources.

Initial experimental hyperparameters may include:

```yaml
method: qlora
epochs: 2
learning_rate: 0.0001
lora_rank: 16
lora_alpha: 32
lora_dropout: 0.05
max_sequence_length: 2048
seed: 42
```

Treat these as starting points rather than optimal settings.

Compare against appropriate pretrained and few-shot baselines.

All generated plans must pass trusted deterministic validation.

Fine-tuning must demonstrate measurable behavioral improvement or a cost-quality advantage.

---

# 37. ADVANCED LLM INFERENCE ENGINEERING

Implement an optional remote model-serving and inference benchmark module.

Use vLLM or another suitable inference engine.

Study and benchmark:

- Transformer inference
- Prefill
- Autoregressive decoding
- Key-value caching
- Prefix caching
- Continuous batching
- PagedAttention
- Quantization
- Time to first token
- Inter-token latency
- Tokens per second
- GPU memory utilization
- Concurrent throughput

Expose the fine-tuned model through the LLM gateway.

Compare hosted API models and self-hosted models under appropriately documented workloads.

Distinguish theoretical memory calculations from measured GPU usage.

Do not make local GPU inference mandatory for normal development.

---

# 38. CACHING AND COST OPTIMIZATION

Implement:

- Embedding caching
- Exact-response caching
- Permission-aware retrieval caching
- Safe tool-result caching
- Provider prompt or prefix caching
- Carefully scoped semantic caching
- Model routing
- Request batching where supported

Cache keys must account for:

- Workspace
- Permission scope
- Model version
- Prompt version
- Retrieval configuration
- Source document versions
- Relevant user context

Invalidate stale or unauthorized cache entries.

Do not cache sensitive external write operations as ordinary model responses.

Implement per-task, per-user and per-workspace budgets.

Use atomic budget reservations for parallel agent execution.

Reconcile reserved amounts against actual usage.

Make all prices configurable and distinguish model costs from infrastructure expenses.

---

# 39. REAL-TIME EXECUTION AND EVENT STREAMING

Use Server-Sent Events for task progress.

Persist events such as:

```text
task.created
task.queued
task.started
plan.generated
plan.validated
step.started
step.completed
step.failed
tool.started
tool.completed
evidence.collected
verification.started
verification.completed
approval.requested
approval.resolved
task.resumed
task.completed
task.failed
task.cancelled
```

Each event should contain:

- Event identifier
- Task identifier
- Event type
- Timestamp
- Relevant step identifier
- Safe display payload

Support reconnection and replay from persisted event identifiers.

Do not expose credentials, sensitive tool parameters or hidden reasoning through event payloads.

---

# 40. API DESIGN

Implement versioned REST APIs.

Core endpoints:

```text
GET    /health/live
GET    /health/ready

GET    /v1/users/me

POST   /v1/workspaces
GET    /v1/workspaces
GET    /v1/workspaces/{id}
POST   /v1/workspaces/{id}/members

POST   /v1/conversations
GET    /v1/conversations
GET    /v1/conversations/{id}

POST   /v1/tasks
GET    /v1/tasks
GET    /v1/tasks/{id}
GET    /v1/tasks/{id}/events
GET    /v1/tasks/{id}/plan
GET    /v1/tasks/{id}/evidence
GET    /v1/tasks/{id}/actions
POST   /v1/tasks/{id}/cancel
POST   /v1/tasks/{id}/resume

POST   /v1/documents
GET    /v1/documents
GET    /v1/documents/{id}
DELETE /v1/documents/{id}
POST   /v1/documents/{id}/reindex

POST   /v1/knowledge/search

GET    /v1/tools
GET    /v1/agents

GET    /v1/approvals
POST   /v1/approvals/{id}/approve
POST   /v1/approvals/{id}/reject

GET    /v1/reports
GET    /v1/reports/{id}

GET    /v1/traces/{id}
GET    /v1/usage
POST   /v1/feedback

POST   /v1/evaluations
GET    /v1/evaluations/{id}
```

Support pagination, filtering, deterministic sorting, resource-level authorization, rate limits, idempotency keys and structured errors.

Return HTTP 202 for durably accepted asynchronous tasks.

Generate OpenAPI documentation automatically.

---

# 41. FRONTEND PRODUCT DESIGN

Build a professional, polished and minimal enterprise application.

The interface should resemble a serious modern AI workspace rather than a generic college dashboard.

Design direction:

- Minimalist
- Clean typography
- Strong information hierarchy
- Neutral color palette
- Light and dark themes
- Subtle transitions
- Accessible controls
- Responsive layouts
- Consistent spacing
- Professional data visualizations

Avoid excessive gradients, decorative cards, meaningless animations and unnecessary visual clutter.

## Required pages

### Landing page

Communicate the product's purpose, capabilities, architecture and practical use cases.

Include a demonstration entry point.

### Authentication

Login, workspace selection and account access.

### AI workspace

Support conversational questions and complex objectives.

Display:

- User objectives
- Execution-mode selection
- Agent execution progress
- Retrieved evidence
- Tool activity
- Citations
- Generated reports
- Proposed actions
- Approval requests

### Task explorer

Display queued, running, paused, completed and failed tasks.

Allow inspection, cancellation and eligible resumption.

### Knowledge base

Support:

- Document upload
- Source connections
- Document versions
- Ingestion progress
- Search
- Reindexing
- Permission-aware access

### Agent studio

Display agent capabilities, workflow configurations, allowed tools and execution limits.

Do not allow ordinary users to bypass security policy through configuration.

### Tool integrations

Display available MCP servers, tool capabilities, integration status and permissions.

### Approval inbox

Display pending action proposals, supporting evidence, exact action parameters and approval or rejection controls.

### Report center

Display generated research and business reports with export options.

### Evaluation laboratory

Display datasets, evaluation runs, architecture comparisons, retrieval metrics, task success and failure cases.

### Observability dashboard

Display model usage, execution traces, latency, failures, costs, queue depth and task completion.

### Administration

Support users, roles, workspace settings, quotas, tool permissions and usage budgets.

Implement loading, empty, success and error states.

Do not present mock dashboard data as real operational results.

Integrate completed frontend features with functioning backend APIs.

---

# 42. LLMOPS AND OBSERVABILITY

Instrument the application using OpenTelemetry and appropriate LLM observability tooling.

Track:

- Request identifiers
- Task identifiers
- Agent run identifiers
- Model calls
- Prompt versions
- Model versions
- Retrieved source identifiers
- Tool calls
- Token consumption
- Estimated costs
- Latency
- Retries
- Error categories
- Queue waiting time
- Verification results
- Task completion status

Example trace:

```text
task.run
├── router.classify
├── planner.generate
│   └── llm.generate
├── knowledge_agent.run
│   ├── retrieval.dense
│   ├── retrieval.lexical
│   └── retrieval.rerank
├── data_agent.run
│   ├── schema.retrieve
│   ├── sql.generate
│   ├── sql.validate
│   └── sql.execute
├── verification.run
├── approval.request
└── synthesis.generate
```

Redact sensitive information.

Implement prompt and model configuration versioning.

Maintain release metadata linking:

- Code commit
- Model configuration
- Prompt versions
- Embedding version
- Retrieval configuration
- Evaluation results

Implement AI regression monitoring.

Make heavy local monitoring stacks optional.

---

# 43. TESTING STRATEGY

Implement comprehensive automated testing.

## Unit tests

Test pure logic, schemas, planners, validators, policies and calculations.

## Integration tests

Test PostgreSQL, Redis, queues, retrieval, API services and tool adapters.

## Security tests

Test:

- Tenant isolation
- Unauthorized access
- Prompt injection
- Approval bypass
- SQL restrictions
- Cache isolation
- Malicious tool results

## Agent tests

Test:

- Tool selection
- Structured planning
- Dependency validation
- Budget enforcement
- Invalid output recovery
- Termination
- Checkpoint resumption

## End-to-end tests

Test complete user workflows using a controlled environment.

## Failure-injection tests

Simulate:

- LLM timeout
- Provider rate limits
- Invalid structured responses
- Tool failure
- Database interruption
- Worker crash
- Duplicate queue messages
- User cancellation
- Unknown external action outcome

## Performance tests

Test increasing concurrency and queue saturation.

Use deterministic mock providers for high-volume backend performance tests.

Run separate real-provider experiments.

Clearly distinguish mocked and real-model performance.

Do not claim test success unless the relevant command was actually executed.

---

# 44. PERFORMANCE AND SCALABILITY

Design for increasing usage without premature infrastructure complexity.

Implement:

- Asynchronous APIs
- Background workers
- Connection pooling
- Appropriate indexing
- Batch embedding generation
- Retrieval caching
- Worker concurrency limits
- Provider-aware rate limiting
- Backpressure
- Separate queues
- Database query optimization
- Horizontal worker scaling

Benchmark:

- Single-user execution
- 10 concurrent users
- 25 concurrent users
- 50 concurrent users
- Higher concurrency where resources permit

Measure:

- API latency
- Queue delay
- Database utilization
- Worker utilization
- Task completion
- Provider failures
- Cost per task

Avoid making unsupported scalability claims.

---

# 45. CLOUD DEPLOYMENT STRATEGY

Implement two deployment profiles.

## 45.1 Affordable portfolio deployment

Create a low-cost publicly accessible demonstration using:

- Small cloud instance or suitable managed container environment
- HTTPS reverse proxy
- Frontend
- FastAPI
- Limited background workers
- PostgreSQL
- Redis
- Object storage
- Hosted LLM APIs

Use a synthetic demo workspace.

Apply strict task and model budgets.

Restrict or disable dangerous integrations.

Do not expose PostgreSQL or Redis directly to the internet.

## 45.2 Production-oriented AWS reference deployment

Implement infrastructure as code for:

- VPC
- Public and private subnets
- Security groups
- Application Load Balancer
- Amazon ECS Fargate
- Amazon ECR
- Amazon RDS PostgreSQL
- Amazon ElastiCache
- Amazon S3
- IAM
- AWS Secrets Manager
- CloudWatch
- KMS where appropriate
- Route 53
- ACM
- CloudFront where appropriate
- AWS WAF where justified
- Optional Amazon Bedrock

Design private-service connectivity and controlled outbound access.

Implement independent API and worker scaling.

Create Terraform modules for networking, security, database, cache, storage, ECS, load balancing and monitoring.

Maintain separate environment configurations.

Do not provision chargeable cloud resources without explicit authorization.

Estimate infrastructure costs before deployment.

Avoid unnecessarily expensive infrastructure for the public demo.

---

# 46. CI/CD AND RELEASE ENGINEERING

Use GitHub Actions.

Implement pipelines for:

1. Code formatting and linting
2. Static type checking
3. Unit tests
4. Integration tests
5. Security tests
6. Small AI regression benchmark
7. Dependency scanning
8. Container image building
9. Container image scanning
10. Staging deployment
11. Smoke tests
12. Controlled production deployment
13. Rollback

Use short-lived federated cloud credentials where supported.

Do not commit cloud access keys.

Implement safe database migrations, backups, restore testing and deployment rollback procedures.

Maintain a changelog.

---

# 47. RESEARCH OBJECTIVE

The project should support a potential research study titled:

"Adaptive Budget-Aware Multi-Agent Orchestration with Evidence-Grounded Retrieval for Reliable Enterprise Task Execution."

Research hypothesis:

Adaptive execution strategies that select workflow complexity, retrieval methods, model capabilities and resource budgets according to task requirements may achieve a better cost-quality trade-off than fixed multi-agent workflows.

Compare:

- Conventional RAG
- Single-agent execution
- Fixed multi-agent execution
- Adaptive NexusAI execution

Investigate:

- Task complexity classification
- Dynamic agent selection
- Cost-aware model routing
- Evidence sufficiency
- Context allocation
- Verification-driven replanning
- Budget-constrained execution

Potential objective:

```text
J = alpha × task_success
  + beta × evidence_faithfulness
  - lambda × normalized_cost
  - mu × normalized_latency
```

Use experimentally defined weights.

Conduct ablation studies.

Report reproducible results, limitations and failure cases.

Do not claim research novelty without an appropriate literature review.

Do not force a favorable experimental conclusion.

---

# 48. DOCUMENTATION REQUIREMENTS

Maintain the following documentation:

```text
README.md
AGENTS.md

docs/PROJECT_SPEC.md
docs/ROADMAP.md
docs/ARCHITECTURE.md
docs/DATABASE_DESIGN.md
docs/API_REFERENCE.md

docs/LLM_GATEWAY.md
docs/RAG_PIPELINE.md
docs/AGENT_ARCHITECTURE.md
docs/MCP_INTEGRATION.md
docs/MEMORY_SYSTEM.md

docs/SECURITY_MODEL.md
docs/THREAT_MODEL.md
docs/FAILURE_RECOVERY.md

docs/EVALUATION_REPORT.md
docs/BENCHMARK_RESULTS.md
docs/RESEARCH_REPORT.md

docs/DEPLOYMENT_GUIDE.md
docs/COST_ANALYSIS.md
docs/LEARNING_GUIDE.md
```

Maintain architecture decision records.

Each ADR should contain:

- Context
- Requirements
- Considered alternatives
- Selected approach
- Justification
- Trade-offs
- Consequences

Update documentation as implementation changes.

Documentation must reflect the actual repository, not merely the intended architecture.

---

# 49. IMPLEMENTATION PHASES

Implement NexusAI incrementally.

Every phase must leave the repository in a functional and testable state.

## PHASE 0 — Engineering foundation

- Repository initialization
- Project specifications
- AGENTS.md
- FastAPI scaffold
- Next.js scaffold
- Dependency management
- Environment configuration
- Lightweight Docker setup
- Structured logging
- Health endpoints
- Initial CI
- Initial automated tests

## PHASE 1 — Backend and enterprise environment

- PostgreSQL
- Alembic
- Core database models
- Authentication
- Workspace management
- Authorization
- Tenant isolation
- Meridian Commerce data generator
- Synthetic business database
- Ground-truth fixtures

## PHASE 2 — LLM foundations

- Provider-independent gateway
- Mock provider
- Real provider integration
- Structured outputs
- Prompt registry
- Streaming
- Token accounting
- Retry and budget policies

## PHASE 3 — Baseline RAG

- Document upload
- Asynchronous ingestion
- Parsing
- Chunking
- Embeddings
- Vector indexing
- Retrieval
- Cited answers
- Initial knowledge UI
- Retrieval baseline

## PHASE 4 — Advanced retrieval

- Lexical retrieval
- Hybrid retrieval
- Reciprocal Rank Fusion
- Reranking
- Query transformation
- Hierarchical retrieval
- Corrective retrieval
- Retrieval experiments

## PHASE 5 — Custom agents

- Tool contracts
- Tool registry
- Trusted executor
- Custom agent loop
- ReAct-style execution
- Agent termination and budgets
- Baseline agent evaluation

## PHASE 6 — MCP infrastructure

- MCP client
- Database MCP
- Knowledge MCP
- Business MCP
- Tool discovery
- Authorization policies
- Audit records

## PHASE 7 — Stateful orchestration

- LangGraph
- Router
- Planner
- Supervisor
- Specialized workers
- Dependency-aware execution
- Parallel execution
- Checkpointing
- Dynamic replanning

## PHASE 8 — Structured data and analytics

- Schema retrieval
- Text-to-SQL
- AST validation
- Read-only execution
- Numerical analysis
- Chart generation
- Result verification

## PHASE 9 — Research and verification

- Research tools
- Iterative research
- Evidence registry
- Claim-evidence mapping
- Contradiction detection
- Numerical verification
- Report generation

## PHASE 10 — Memory and context

- Conversation memory
- Episodic memory
- Semantic memory
- Procedural memory
- Context budgeting
- Context compression
- Memory security
- Memory evaluation

## PHASE 11 — Controlled execution

- Action proposals
- Approval system
- Interrupt and resume
- External action execution
- Idempotency
- Reconciliation
- Execution receipts
- Live event streaming

## PHASE 12 — Multimodal intelligence

- Advanced document parsing
- OCR
- Tables
- Charts
- Images
- Vision model integration
- Multimodal retrieval
- Multimodal evaluation

## PHASE 13 — Security consolidation

- Threat model
- Prompt-injection testing
- Tenant isolation testing
- Tool authorization
- SQL security
- Memory security
- Cache isolation
- Resource exhaustion controls
- Safe deployment review

## PHASE 14 — Evaluation laboratory

- Golden datasets
- Evaluation runner
- Retrieval metrics
- Generation metrics
- Agent metrics
- Security metrics
- Architecture comparisons
- Evaluation dashboard

## PHASE 15 — Fine-tuning and inference

- Training dataset
- Model selection
- LoRA or QLoRA
- Training experiments
- Held-out evaluation
- Fine-tuned planner integration
- Optional vLLM deployment
- Inference benchmarks

## PHASE 16 — Production engineering

- Durable queue infrastructure
- Transactional outbox
- Failure recovery
- Advanced caching
- Rate limiting
- LLMOps
- Observability
- Load testing
- Cost optimization

## PHASE 17 — Deployment and publication

- Docker production images
- Affordable public demo
- Terraform
- AWS reference deployment
- CI/CD
- Security release gate
- Public documentation
- Demonstration video
- Benchmark report
- Research report

Security, testing and observability should be introduced from early phases rather than deferred entirely to their dedicated phases.

---

# 50. PROJECT MILESTONES

Organize releases as:

```text
v0.1 — Foundation and enterprise simulator

v0.2 — Cited document intelligence

v0.3 — Advanced RAG and structured data tools

v0.4 — Stateful agentic execution

v0.5 — Research, verification and approvals

v0.6 — Memory, security and evaluation

v0.7 — Multimodal intelligence and model adaptation

v0.8 — Production reliability and LLMOps

v1.0 — Publicly deployed and evaluated AI platform

v1.1+ — Advanced research and enterprise integrations
```

Each release must contain working functionality, tests, documentation and known limitations.

---

# 51. ENGINEERING STANDARDS

Follow these principles throughout development:

- Clear architectural boundaries
- Explicit typed contracts
- Dependency injection
- Small focused functions
- Meaningful names
- Consistent configuration
- Database migrations
- Appropriate indexing
- Structured logging
- Explicit error handling
- Secure defaults
- Reproducible tests
- Minimal dependencies
- Idempotent operations
- Bounded execution
- Documentation of trade-offs

Avoid:

- Giant service files
- Unnecessary abstraction layers
- Hardcoded credentials
- Unbounded retries
- Unrestricted tools
- Duplicate implementations
- Fake benchmark results
- Silent exception suppression
- Placeholder implementations presented as complete
- Premature microservices
- Overengineering

Prefer understandable implementations over complicated architecture without measurable benefits.

---

# 52. ACCEPTANCE CRITERIA

Define phase-specific acceptance criteria.

The final platform should demonstrate:

1. Secure workspace authentication and authorization.
2. Correct tenant-aware document ingestion.
3. Measured retrieval quality.
4. Valid source citations.
5. Successful complex task execution.
6. Appropriate adaptive workflow selection.
7. Valid structured planning.
8. Secure tool execution.
9. Human-approved external actions.
10. Durable execution and recovery.
11. Permission-aware memory.
12. Multimodal understanding.
13. Reproducible fine-tuning experiments.
14. Evaluated model and retrieval configurations.
15. Measurable performance.
16. Traceable execution.
17. Public cloud deployment.
18. Complete technical documentation.

Proposed initial evaluation goals:

- Recall@10 of at least 85%.
- Citation precision of at least 90%.
- Structured output validity of at least 98%.
- SQL execution correctness of at least 85%.
- Complex task success of at least 80%.
- Plan validity of at least 95%.
- Zero known cross-tenant leaks in release-gate tests.
- Zero unauthorized writes in release-gate tests.
- Zero duplicate actions in tested recovery scenarios.

These are engineering targets, not existing achievements.

Revise them based on benchmark complexity and documented evidence.

---

# 53. LEARNING AND MENTORSHIP REQUIREMENTS

I am building this project to develop deep technical understanding.

For every major implementation phase, explain:

1. The problem being solved.
2. Relevant theoretical foundations.
3. The actual execution flow.
4. Important algorithms.
5. Relevant data structures.
6. The implementation architecture.
7. Why the chosen approach was selected.
8. Alternative approaches.
9. Performance trade-offs.
10. Security considerations.
11. Failure modes.
12. Testing and evaluation methods.
13. Scaling implications.
14. Important interview questions.

Use actual repository code when explaining concepts.

Create appropriate learning notes under `docs/learning/`.

Do not turn every source file into a tutorial.

Keep production code clean and maintain separate educational documentation.

When appropriate, identify small components that I should implement or modify myself to reinforce understanding.

---

# 54. CODEX WORKING PROTOCOL

Before starting implementation:

1. Inspect the current repository.
2. Read AGENTS.md.
3. Read the project specification.
4. Read the current roadmap.
5. Review relevant existing implementation.
6. Identify the requested phase.
7. Identify dependencies and blockers.
8. Formulate a concrete implementation plan.
9. Define acceptance criteria.
10. Identify security and resource implications.

During implementation:

- Implement only the current requested scope.
- Preserve existing functionality.
- Reuse existing modules.
- Avoid unrelated refactoring.
- Update database migrations when required.
- Write appropriate tests.
- Execute relevant checks.
- Fix implementation-caused failures.
- Update documentation.
- Record architectural decisions.
- Respect hardware limitations.

If requirements conflict, prioritize security, correctness and the explicit project specification.

Make reasonable, reversible implementation decisions independently.

For significant irreversible decisions, paid resource provisioning or sensitive external actions, obtain explicit approval.

Do not repeatedly ask unnecessary clarification questions when a sensible documented default exists.

If credentials are unavailable, implement a clearly identified mock adapter and document how to configure the real integration.

Do not silently pretend that unavailable external integrations work.

---

# 55. REQUIRED COMPLETION REPORT

After every implementation phase, provide:

## Implementation summary

Describe the functionality completed.

## Files changed

List important files created, modified or removed.

## Architectural decisions

Explain major implementation decisions and trade-offs.

## Verification

List the exact commands executed.

Report actual test results.

Clearly identify skipped, failed or unexecuted tests.

## Running instructions

Provide exact commands required to start and use the implemented feature.

Include Windows PowerShell instructions where applicable.

## Manual demonstration

Provide a realistic scenario that allows me to verify the feature.

## Learning summary

Explain relevant engineering concepts and interview topics.

## Limitations

Identify remaining bugs, missing integrations, security limitations and untested assumptions.

## Roadmap update

Update the phase checklist and identify the next appropriate implementation phase.

Do not automatically begin another major phase without instruction.

---

# 56. FIRST EXECUTION INSTRUCTIONS

Begin immediately by inspecting the repository and development environment.

If the repository is empty:

1. Initialize the NexusAI monorepo.
2. Save this complete specification to `docs/PROJECT_SPEC.md`.
3. Generate concise persistent repository instructions in `AGENTS.md`.
4. Generate `docs/ROADMAP.md` containing all implementation phases and acceptance criteria.
5. Generate an initial architecture document.
6. Create the first architecture decision records.
7. Initialize the FastAPI backend.
8. Initialize the Next.js frontend.
9. Configure environment management.
10. Configure PostgreSQL and Redis for lightweight development.
11. Add health and readiness endpoints.
12. Add structured logging and request identifiers.
13. Configure dependency management and lockfiles.
14. Configure linting, formatting and type checking.
15. Add initial automated tests.
16. Add GitHub Actions CI.
17. Create a complete development README.
18. Execute available local checks.
19. Verify the application can start when dependencies are available.
20. Report the actual implementation status.

Implement Phase 0 only during the first execution.

Do not attempt to generate the complete production platform in one operation.

Do not introduce advanced RAG, LangGraph, fine-tuning, GPU serving or full AWS infrastructure before the foundational architecture is established.

The final objective remains the complete NexusAI platform defined in this document.

Every subsequent phase must build toward that objective without compromising architectural consistency.

Start now.