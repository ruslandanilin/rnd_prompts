# Personal prompt catalog

Record the source scope, exclusions, number of independent episodes and any limits on coverage. Include only supported categories.

- Simplification / Complexity Reduction
- Making Changes in Particular Ways
- Explaining Things in Particular Ways
- Changing Ways of Communicating Things
- Other recurring constraints

## Pattern card

| Field | Record |
|---|---|
| Trigger | What happened immediately before the user intervened? |
| Verbatim wording | Safe exact user excerpts with source and turn identifiers |
| Intended behavior | What the wording asks the agent to do |
| Reusable template | Preserve the user's voice and replace variable parts with `[SCOPE]` and `[CONSTRAINT]` |
| Observed outcome | Subsequent behavior, independent check or user confirmation, with a source |
| Failure cases | Regressions, repeat corrections and counterexamples |
| Frequency and confidence | Occurrences, distinct episodes, successes, failures, unknowns and evidence limits |
| Earlier intervention | A proposed change before the problem recurs, marked untested unless supported |

Count retries on the same issue as one episode. Record mixed or ambiguous outcomes separately from clear successes. Use `unknown` for missing evidence. Do not turn a missing outcome into a success rate.

## Personal terminology glossary

Pair each exact phrase with its meaning in context and source. Distinguish user wording from your interpretation.
