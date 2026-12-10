Follow these principles when asked explicitly to perform a global
refactoring of the codebase. If something feel strange or awkward to apply 
to a specific situation, feel free to raise the issue. Use common sense. Don't 
blindly follow the rules when exceptions clearly make more sense.

If any of the principle described here seem contradictory or (to your knowledge)
against best practices, feel free to raise it in discussion or push back.

If refactoring surfaces a need to make a major change to the technology stack
or anything else major, raise for discussion first.

# Codebase Refactoring and Architectural Principles

Refactor this codebase to maximize comprehensibility, maintainability,
testability, and architectural simplicity. Optimize for a codebase that both
humans and AI agents can reason about locally without needing to understand
the entire system.

## 1. Hierarchical decomposition

- Decompose complex problems into smaller, well-defined problems.
- Organize code into a hierarchy of meaningful abstractions.
- Each level of abstraction should ideally contain no more than 5–10
  significant conceptual components.
- High-level code should describe what is being accomplished rather than how
  it is accomplished.
- A reader should be able to understand the system progressively, descending
  into implementation details only when necessary.

## 2. Functions and interfaces

- Prefer pure functions wherever practical.
- Make function signatures explicit, strongly typed, and meaningful.
- Treat function signatures as contracts between components.
- Avoid hidden inputs, hidden outputs, and implicit dependencies.
- Prefer composition over inheritance.
- Use classes when they provide genuine value, not merely as organizational
  containers.
- Do not introduce abstractions without a concrete reason.

## 3. Dependency management

- Make the dependency graph explicit, simple, and acyclic.
- Don't put imports inside functions unless there is very strong reason for it
- Minimize coupling between components.
- Each component should know only what it needs to perform its responsibility.
- Components should not need to understand the broader problem being solved
  by their callers.
- Avoid shared global schemas and abstractions that unnecessarily couple
  otherwise independent domains.
- Prefer narrow, domain-specific contracts over universal representations.

## 4. State management

- Minimize mutable state.
- Make ownership of state unambiguous.
- Pass information explicitly rather than relying on ambient context.
- Separate computation from state management, persistence, networking, and
  other side effects.
- Push side effects toward the boundaries of the system.
- Avoid maintaining multiple representations of the same state unless
  necessary.
- If state must be managed, try to make it all managed in one place rather 
  than sprinkled throughout the codebase

## 5. Separation of concerns

Clearly distinguish between:

- Domain logic
- Orchestration
- Data transformation
- Persistence
- External integrations
- User interfaces
- Configuration

Domain logic should be independently executable and testable without
infrastructure.

Orchestration should be readable as a description of the problem being solved.

## 6. Simplicity

- Prefer straightforward language features over elaborate frameworks.
- Minimize external dependencies.
- Avoid speculative generalization and premature optimization.
- Eliminate unnecessary wrappers, adapters, factories, and indirection.
- Remove obsolete code and redundant implementations.
- Do not confuse fewer lines of code with lower complexity.
- Do not fragment coherent logic into dozens of trivial functions or files.

Every abstraction should reduce the amount of information a reader must hold
in their head.

## 7. Naming and organization

- Use names that express domain meaning and intent.
- Organize modules around coherent responsibilities rather than arbitrary
  technical categories.
- Make public interfaces easy to identify.
- Keep implementation details private to the component that owns them.
- Prefer self-explanatory code over extensive explanatory comments.
- Document non-obvious architectural decisions, assumptions, and invariants.

## 8. Testing

- Preserve existing externally observable behavior.
- Establish a baseline by running existing tests before refactoring.
- Add characterization tests where important behavior is insufficiently
  covered.
- Prefer testing contracts and behavior over implementation details.
- Make domain logic testable without mocking infrastructure.
- Run relevant tests after each significant change.

## 9. Refactoring process

Before modifying code:

1. Inspect the existing architecture and identify its major responsibilities.
2. Construct a hierarchical representation of the system and its dependencies.
3. Identify unnecessary coupling, hidden state, duplicated logic, circular
   dependencies, and misplaced responsibilities.
4. Propose a target architecture.
5. Explain why the proposed architecture reduces cognitive complexity.
6. Present the refactoring plan for approval.

Once approved, implement the refactoring incrementally, keeping the codebase
functional throughout.

Do not silently change product behavior, public APIs, data models, or
architectural constraints. Identify such changes explicitly and request
approval.

## 10. Definition of success

The refactoring is successful when:

- The system can be understood hierarchically.
- Individual components can be understood in isolation.
- Dependencies and data flows are explicit.
- State and side effects are minimized and localized.
- Changes to one domain rarely require changes to unrelated domains.
- High-level orchestration communicates intent clearly.
- Tests provide confidence in component contracts.
- A human or AI agent can modify a component without loading substantial
  unrelated code into context.

Optimize for cognitive simplicity, not conformity to fashionable software
engineering patterns.

## Other preferences

- I prefer to avoid global variables and environment variables.
  Use config files or settings files instead. Inject settings objects at 
  top level. If env vars or globals need to be ingested do it once up 
  front and pass the settings object in. Don't reach for stateful 
  objects all over the codebase.
- Importing a python module should not run code. Put everything into functions
  or classes.
- I lean against decorator patterns which register things via meta programming
  at import time. There some exceptions which are hard to avoid. Ask if the 
  exception seems warranted. (Examples of such patterns: FastAPI, SQLAlchemy).
- Aim for low cyclomatic complexity. Try to measure it and minimize it.
- Ideally files should not be very long (like > 400 LOC). Try to break them 
  up into smaller pieces.
- Use file system hierarchy (subdirectories) to collect common pieces of 
  functionality.
- Sometimes it might make sense to use __init__.py as the public interface 
  for code inside a branch in the subdirectory hierarchy rather than far away
  files reaching deep into another branch.
- When writing Markdown files or JSON/YAML, try to keep them human-readable.
  For example limit them to 90 characters per line. Try to be succinct and clear.
