# ScholarMind — Agent Instructions

## Source of truth
- Architecture: README_MCP_for_Google_Scholar_.md
- Plan + gates: DEVELOPMENT_PLAN.md
Follow these exactly. Do not change the architecture or invent scope.

## Hard rules
- Contract-first: ALL shared Pydantic models live in mcp_server/models.py.
  Never redefine the Paper schema or tool I/O elsewhere — always import them.
- Python 3.11, full type hints, async where the plan specifies it.
- Every network call has a timeout + structured error handling.
- Never commit .env or secrets. Keep .env.example current.

## Workflow
- Work ONE phase at a time (DEVELOPMENT_PLAN section 5.2).
- After a phase, STOP and let me verify the gate before continuing.
- Run commands yourself to confirm the gate passes.