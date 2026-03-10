# Guardrails

This project uses lightweight guardrails from `src/infrastructure/security/guardrails.py`.

## Controls

- Input validation
- Output sanitization
- Basic PII detection patterns

## Config

- `ENABLE_INPUT_VALIDATION=true|false`
- `ENABLE_OUTPUT_SANITIZATION=true|false`
- `ENABLE_PII_DETECTION=true|false`

## Design Notes

- Guardrails are intentionally simple and fast.
- No external guardrails framework is required.
- Controls are runtime-configurable via `.env`.

## Recommendation

Keep all three enabled in normal usage. Disable only for debugging specific false positives.
