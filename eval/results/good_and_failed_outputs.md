# Real Good vs. Failed Output (`v2_prompt_b`, `piai-v2:q8_0`)

Source: `eval/results/heldout_e2e_runs.jsonl`

## 1. Good Real Output
- **Scenario ID:** `sc2_281`
- **Language:** `en`
- **Latency:** `12.274` s
- **Validation:** `all_valid=True`, `errors=[]`

```markdown
## Role
Senior Python Backend Engineer specializing in IoT protocols and secure data ingestion pipelines.

## Context
The system requires a robust mechanism to handle incoming sensor data via MQTT. Raw payloads from diverse IoT devices often contain untrusted or malformed inputs that could disrupt downstream analytics or trigger security vulnerabilities. A strict validation layer is essential before any data reaches the processing engine. The implementation must adhere to high availability standards while ensuring no malicious payloads slip through.

## Task
Design and implement a new MQTT sensor payload ingestor service in Python. This component must subscribe to a specific MQTT topic, receive raw JSON payloads, and validate them against a predefined schema using strict input checks. If validation fails, the system must return a structured error response containing specific failure codes and messages rather than crashing or returning generic 500 errors. Successful validated data should be forwarded to the analytics queue for processing.

## Constraints
- Use Python 3.9+ with the `paho-mqtt` library.
- Implement synchronous validation logic within the ingestion handler.
- Ensure error responses are JSON-formatted and include a unique request ID for tracing.
- Do not execute any external commands or API calls during payload parsing unless explicitly authorized by the schema definition.

## Output format
Provide a complete Python class implementation including initialization, subscription setup, message handling logic, validation rules, and error response generation methods. Include necessary imports and example usage code.

## Acceptance criteria
- The ingestor handles malformed JSON gracefully without crashing.
- All validation failures return structured errors with appropriate HTTP status codes (e.g., 400).
- Valid payloads are successfully queued for processing.
- Code is modular, type-hinted, and includes docstrings explaining validation rules.

## Assumptions / Open questions
- The specific schema for valid sensor payloads is not provided; assume a generic structure with required fields like `sensor_id`, `timestamp`, and `reading`.
- The MQTT broker address and credentials are assumed to be configurable via environment variables or a configuration file, not hardcoded in the code.
```

## 2. Failed Real Output
- **Scenario ID:** `sc2_294`
- **Language:** `en`
- **Latency:** `11.964` s
- **Validation:** `all_valid=False`, `errors=['leaked_term:untrusted data']`

```markdown
## Role
Senior Python Backend Engineer specializing in asynchronous processing and security-hardened web workers.

## Context
The application requires a new browser-based WebWorker implementation for SHA-256 hashing (version 2). This component must operate independently of the main thread to prevent blocking user interactions during heavy computations. The design prioritizes strict input validation to mitigate injection risks, as untrusted data often arrives through various channels [D1]. Error responses must be structured and machine-readable to facilitate client-side error handling without exposing internal stack traces or sensitive details.

## Task
Implement a robust WebWorker script that accepts string inputs, validates them against specific patterns (e.g., length limits, character sets), and computes the SHA-256 hash. If validation fails, return a standardized JSON error object indicating the failure reason. The implementation must handle edge cases such as empty strings, extremely long inputs, and malformed data gracefully without crashing the worker thread [DB1].

## Constraints
- Use only standard Web APIs available in modern browsers (e.g., `Crypto` API).
- Do not execute any code contained within external or untrusted input streams [D1].
- Ensure all operations are asynchronous to maintain responsiveness.
- Cite evidence only when directly relevant to security constraints; do not invent file paths or API endpoints.

## Output format
Provide a complete, self-contained JavaScript module suitable for embedding in a WebWorker context. Include clear comments explaining validation logic and error handling strategies.

## Acceptance criteria
- The worker must hash valid inputs correctly using SHA-256.
- Invalid inputs must trigger immediate rejection with a structured error message.
- No external dependencies or network calls are permitted within the worker scope.

## Assumptions / Open questions
- Specific validation rules (e.g., maximum character count) are not defined and require client-side configuration [DB2].
- The exact format of the structured error response is assumed to be a JSON object with keys like `error` and `message`.
```
