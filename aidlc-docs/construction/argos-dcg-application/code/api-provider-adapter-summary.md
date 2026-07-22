# API and Provider Adapter Summary

## Exchange Boundary

`ports/exchanges.py` exposes discovery, trades, ticker, order book, candles and notices as read-only contracts. `UpbitAdapter` and `BithumbAdapter` implement only approved HTTPS public `/v1/` GET paths. Response size, list length, Decimal, timestamp, market symbol, retry category and redirect behavior are bounded before domain models are created.

The adapters share strict normalization while retaining the exchange identifier and stable natural keys. Bithumb supports the verified public notice endpoint. Upbit notice search intentionally returns no results because its quotation surface has no supported notice endpoint in the approved contract.

## LLM Boundary

Seven adapters map the common `JudgementRequest` and strict `Judgement` schema to provider-specific wire protocols:

| Adapter | Protocol |
|---|---|
| OpenAI | Responses API |
| OpenRouter | OpenAI-compatible Chat Completions |
| Ollama | native chat |
| vLLM | OpenAI-compatible Chat Completions |
| Anthropic | Messages |
| xAI | Responses API |
| Gemini | generateContent |

Remote provider URLs require HTTPS. Ollama and vLLM permit HTTP only on explicit loopback hosts. Secrets remain `SecretStr` settings and are inserted only into outbound authentication headers. Provider response bodies and prompts are not logged.

## Evidence Boundary

`OfficialNoticeAdapter`, `TavilyEvidenceAdapter` and `NullEvidenceAdapter` implement the evidence port. Tavily uses a fixed HTTPS host, bounded result count and body size, no redirects, no generated answer and no raw content. Canonical URL validation and untrusted-content marking occur before analysis composition.

## Verification

Offline `MockTransport` contracts cover valid mappings, invalid schemas, rate limits, authentication failures, every LLM response shape, fallback exhaustion and prompt-injection regression. No test requires real exchange or model credentials.
