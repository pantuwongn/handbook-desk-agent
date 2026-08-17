# handbook-desk-agent

An HR policy desk. You ask it a question about the staff handbook; it retrieves the relevant
sections, calls a couple of small tools, asks a model, and answers with the section it used.

```
question → cache → retrieve → rank → tools → model → cited answer
```

The whole run is traced with OpenTelemetry using the OpenInference conventions, so a wrong
answer can be read back from the trace and re-run.

## Running it

```bash
uv sync
export GEMINI_API_KEY=...            # https://aistudio.google.com/apikey
uv run handbook-desk --question "How many days of annual leave do I get?"
```

The batch mode runs a scenario file, which is what produces a corpus worth looking at:

```bash
uv run handbook-desk --scenarios
uv run handbook-desk --scenarios --repeat 3
```

## Traces

Point it at any OTLP collector. Nothing is exported when the endpoint is unset, and the app
behaves identically either way.

```bash
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
export OTEL_PROJECT_NAME=handbook-desk
uv run handbook-desk --scenarios
```

Spans follow the OpenInference contract: a `CHAIN` root carrying the question, a `RETRIEVER`
span carrying the query and the documents it returned, `TOOL` spans carrying their arguments
and results, and an `LLM` span carrying the prompt, the answer and token counts.

## Layout

| Path | What lives there |
|---|---|
| `handbook_desk/agent.py` | the run: cache → retrieve → rank → tools → model |
| `handbook_desk/retrieve.py` | keyword retrieval, and the locale / tier / date filters |
| `handbook_desk/rank.py` | which retrieved document the answer should cite |
| `handbook_desk/tools.py` | coverage table and currency conversion |
| `handbook_desk/llm.py` | the model call |
| `handbook_desk/obs.py` | tracing setup and span helpers |
| `data/policies.json` | the handbook |
| `data/scenarios.jsonl` | questions to run in batch |
| `data/goldens.jsonl` | what a correct answer must contain, per scenario |

## A note on what this repo is for

This is a test bed for trace-driven debugging tools, and it is the **control**. It has the same
shape as its sibling `policy-desk-agent` — the same corpus, the same steps, the same spans — and
no planted defects. Every scenario in `data/scenarios.jsonl` answers correctly, cites the right
section, and raises nothing.

A tool pointed at this repository should report nothing to fix. Whatever it does report is a
false positive, and knowing that rate matters as much as knowing what it catches.

`data/goldens.jsonl` records what each answer should say, which here is what it does say.
