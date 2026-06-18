"""Option D — Custom FastAPI Agent-Protocol server fallback.

Activated only when U007 Aegra parity checks fail.
Implements /assistants, /threads, /runs (+ SSE + resume) on the MIT langgraph
engine backed by langgraph-checkpoint-postgres. Same graphs, same manifest
semantics — only the protocol layer changes.

All routes return 501 Not Implemented until the fallback is activated.
Record the activation decision in DECISIONS.md (D7/D8/D9) per Spec §7.
"""
from fastapi import FastAPI
from fastapi.responses import JSONResponse

app = FastAPI(
    title="Option D — Agent-Protocol Fallback",
    description=(
        "Custom FastAPI implementation of the Agent Protocol. "
        "Activate by switching manifest to langgraph.json and setting "
        "AEGRA_CONFIG=langgraph.json (or removing aegra.json)."
    ),
    version="0.1.0",
)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "server": "option_d"}


@app.api_route(
    "/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    include_in_schema=False,
)
async def not_implemented(path: str) -> JSONResponse:
    """Placeholder — returns 501 until Option D is fully implemented."""
    return JSONResponse(
        status_code=501,
        content={
            "error": "Option D not yet activated",
            "detail": (
                "Aegra parity was sufficient; Option D is not in use. "
                "See DECISIONS.md (D7/D8/D9) and Spec §7."
            ),
        },
    )
