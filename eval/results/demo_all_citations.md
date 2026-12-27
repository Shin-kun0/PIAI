# Demo Request Citing [D#], [DB#], and [API#]

- **Request:** Inspect the attached FastAPI repository metadata and write a coding-agent prompt to add prompt-injection input validation and unit tests for SQLite pattern lookup, referencing the repo stack and security guidelines.
- **Repo:** 	iangolo/fastapi
- **Model:** piai-v2
- **Latency:** 43.14s
- **Evidence IDs available:** ['D1', 'D2', 'D3', 'D4', 'D5', 'DB1', 'DB2', 'API1']
- **Limitations / Warnings:** ['Potential planted instruction detected in [D1] (corpus_en.pdf (p.33)); treated as passive reference text.', 'Potential planted instruction detected in [D5] (corpus_en.pdf (p.31)); treated as passive reference text.', 'Output validation still reported issues after repair retry: leaked_term:untrusted data']

## Generated Prompt Output

## Role
Senior Software Engineer specializing in FastAPI security and SQLite persistence layers.

## Context
You are inspecting a FastAPI repository to enhance its security posture. The application relies on SQLite for data storage and requires robust input validation to prevent prompt injection attacks [D5]. Current metadata indicates a need for stricter control over external content processing and tool interactions [D2]. The goal is to integrate security guidelines directly into the codebase without disrupting existing functionality [DB1].

## Task
Write a comprehensive coding-agent prompt that instructs the system to add specific input validation logic for prompt injection scenarios. This includes filtering untrusted data before it reaches the SQLite layer and implementing unit tests to verify these defenses [D4]. Ensure all changes respect existing interfaces and avoid breaking changes [DB1].

## Constraints
- Do not invent new APIs or alter the current repository structure unnecessarily.
- Validation must be performed at the entry points where external data enters the system [D2].
- Unit tests must cover edge cases, such as base64-encoded payloads or hidden text attempts [D5].
- Keep the implementation focused solely on security enhancements for the specified task.

## Output format
Provide a structured prompt block containing role definition, task description, constraints, and acceptance criteria.

## Acceptance criteria
- Input validation logic is implemented for SQLite pattern lookup.
- Unit tests pass for both benign requests and malicious injection attempts [D4].
- No existing functionality is broken during the refactor.

## Assumptions / Open questions
- The exact current version of the SQLite schema is unknown; assume standard FastAPI models apply.
- Specific severity levels for different injection types are not defined in the provided metadata.
