# Business-Research-Agent

An AI agent that takes a business name, searches public web sources, and writes a short cited brief.

## What the brief includes
- What they sell
- Who their customers are
- Online presence
- 3 growth ideas
- What could not be verified

## How it works
1. `ddgs` searches the web.
2. Gemini writes the brief from the search results.
3. The code labels lines with no citation as `[UNVERIFIED]` and lists the sources cited.

## Run it
You need Python and a Gemini API key saved as `GEMINI_API_KEY`.

```
pip install ddgs google-genai
python BRagent.py
```

The result is saved to `brief.md`.

## Limitations
Citations show where to check, not that a claim is correct. The agent reads short search snippets, and some searches may return nothing. Verify important facts yourself.

## Guardrails (Quest 2)
File: `4guardrails/guardrailagent.py`

- Step limit: 6 steps
- Allowed tools: search, write, publish
- Cost cap: $0.01
- Human approval before publishing

Demo: `python 4guardrails/guardrailagent.py demo`

## Evaluation (final quest)
Tested on 10 companies:

- Accuracy: 90% (9 of 10)
- Average time: 10.4 seconds, excluding approval
- Average cost: about $0.00084 (estimated)
- Limitation: for a fictional company, it still suggested unrelated growth ideas

Built with help from AI (Claude).
