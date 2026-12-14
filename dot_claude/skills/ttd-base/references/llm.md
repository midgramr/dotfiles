# `llm` — `Llm` / `DatabricksLlm` (chat completion + embeddings)

```gradle
implementation "com.thetradedesk.base.llm:api:${ttdBaseVersion}"
implementation "com.thetradedesk.base.llm.impl:databricks:${ttdBaseVersion}"
```

- `llm:api` → `com.thetradedesk.base.llm.api` → `Llm`, its nested request/reply classes, `LlmException`.
- `llm:impl:databricks` → `com.thetradedesk.base.llm.impl.databricks` → `DatabricksLlm` (the only impl).

Databricks-backed client using **OpenAI-compatible wire shapes** but Databricks transport/auth
(workspace model-serving endpoint + workspace bearer token).

**If you are porting Python/OpenAI-SDK code, read the "Porting from the OpenAI SDK" section below
before writing anything.** This surface is far narrower than the OpenAI SDK, and a line-by-line port
silently drops behavior — system prompts, conversation history, temperature, streaming, and tool
calling have *no equivalent here*, not just a different spelling.

## API (verbatim)

```java
public interface Llm {
    @Builder(toBuilder = true) @Data
    final class ChatRequest {
        private final String message;              // single user-role message; no roles, no history
        private final Integer maxTokens;           // required, must be > 0
        /** JSON string for Databricks/OpenAI-compatible `response_format` (optional). */
        private final String responseFormatJson;
        private final String promptTelemetryLabel; // optional, defaults to "unspecified"
    }

    @Builder(toBuilder = true) @Data
    final class ChatReply {
        private final String content;
    }

    @Builder(toBuilder = true) @Data
    final class EmbedRequest {
        private final List<String> inputs;
        private final String promptTelemetryLabel;
    }

    @Builder(toBuilder = true) @Getter
    final class EmbedReply {
        private final List<float[]> embeddings;
    }

    CompletableFuture<ChatReply> chat(ChatRequest request);
    CompletableFuture<EmbedReply> embed(EmbedRequest request);
}
```

```java
public class LlmException extends RuntimeException {
    public LlmException(String message, boolean retriable, Throwable cause);
    public boolean isRetriable();
}
```

There is no `Message`/`Role` type, no tool-call/function-calling type, and no streaming method
anywhere in this module. `chat` and `embed` are the only two methods.

`ChatReply`/`ChatRequest` are `@Data` (so `getContent()`, `getMessage()`, …); `EmbedReply` is
`@Getter` only — `getEmbeddings()`.

> The `EmbedRequest.inputs` / `EmbedReply.embeddings` names are recent; older code and older published
> versions used `EmbeddingRequest.input` / `EmbeddingReply.embedding`. Check the version you're
> resolving against if a symbol doesn't exist.

## Constructing a client

```java
Llm llm = DatabricksLlm.builder()
    .telemetryService(telemetryService)              // REQUIRED
    .url(URI.create(baseUrl))                        // REQUIRED — workspace model-serving base URL
    .servingEndpointName("my-endpoint")              // REQUIRED, non-blank
    .workspaceAccessTokenSupplier(tokenSupplier)     // REQUIRED — Supplier<String>
    .logService(logService)                          // optional, defaults to NopLogService
    .build();
```

Scala:
```scala
val llm: Llm = DatabricksLlm.builder
  .telemetryService(telemetryService)
  .logService(logService)
  .url(java.net.URI.create(baseUrl))
  .servingEndpointName(endpointName)
  .workspaceAccessTokenSupplier(new java.util.function.Supplier[String] {
    override def get(): String = workspaceTokenSupplier.get()
  })
  .build
```

Any missing required field throws `IllegalArgumentException` at `.build()`. Pass an `AuthTokenSupplier`
directly as the token supplier — it *is* a `Supplier<String>`. In practice that's an
`OidcTokenExchangeAuthTokenSupplier` fed by a SPIFFE supplier; see `references/auth.md`, or just use
`DatabricksLlmMixin` (`references/picocli.md`), which wires all of it from CLI flags.

`DatabricksLlm` is not `Startable` — nothing to start or stop.

## Making a chat call

```java
Llm.ChatRequest request = Llm.ChatRequest.builder()
    .message(prompt)
    .maxTokens(1024)
    .responseFormatJson(responseFormatJson)      // omit/null unless you want structured output
    .promptTelemetryLabel("my-feature-name")
    .build();

String content = llm.chat(request).join().getContent();
```

`.join()` is the normal pattern. Async alternative — stay on the Java `CompletableFuture` API even in
Scala (no `scala.concurrent.Future` conversion is used anywhere in this codebase):

```scala
llm.chat(request).thenApply(_.getContent)
```

**Gotcha:** `.join()` wraps any thrown exception in `java.util.concurrent.CompletionException`, and it
can be nested further by intervening layers (e.g. gRPC). Walk the cause chain:

```scala
def findLlmException(t: Throwable): Option[LlmException] = t match {
  case e: LlmException            => Some(e)
  case e if e.getCause != null    => findLlmException(e.getCause)
  case _                          => None
}
```

## Making an embedding call

```java
List<float[]> vectors = llm.embed(Llm.EmbedRequest.builder()
    .inputs(texts)
    .promptTelemetryLabel("doc-index")
    .build()).join().getEmbeddings();
```

- An empty/null `inputs` returns an empty list without any HTTP request.
- Inputs are **automatically batched at 32 per HTTP request**, sequentially, and concatenated. A
  10,000-item list is 313 sequential requests — batch/parallelize at your own level if that matters.
- Results are ordered to match your input order: the client sorts each response's `data[]` by its
  `index` field, and throws a non-retriable `LlmException` if the returned count doesn't match the
  batch size.
- `null` entries in `inputs` are sent as `""`.

## What `DatabricksLlm` does under the hood

- **Endpoint:** `<url stripped of trailing slashes>/<urlEncoded servingEndpointName>/invocations`
  (`+` re-encoded as `%20`).
- **Auth:** `workspaceAccessTokenSupplier.get()` is called **per request** and sent as
  `Authorization: Bearer`. A blank token throws a non-retriable `LlmException`.
- **Transport:** plain `java.net.HttpURLConnection` (base is Java 8 — no `java.net.http`). Connect
  timeout 15s, read timeout 60s. No OkHttp, no Databricks SDK.
- **Chat wire payload:**
  ```json
  {"max_tokens": <maxTokens>, "temperature": 0,
   "response_format": <parsed responseFormatJson, if set>,
   "messages": [{"role": "user", "content": "<message>"}]}
  ```
  **`temperature` is hardcoded to `0`** — there is no field to change it. Exactly one `user` message
  is ever sent.
- **Embedding wire payload:** `{"input": ["...", "..."]}`; response read from `data[].embedding` with
  `data[].index` used for ordering.
- **Retries:** up to 3 attempts, backoff `min(2^attempt * 250ms, 4000ms)`, only when
  `LlmException.isRetriable()` — i.e. HTTP 429/5xx or a failure opening the connection. HTTP 401/403
  and other non-2xx are non-retriable. Both `chat` and `embed` (per batch) use this.
- **Response bodies are deliberately never included** in log or exception messages.
- Chat responses are read from `choices[0].message.content`; missing/empty throws a non-retriable
  `LlmException`.
- Validation happens before any network call: a null request, or `maxTokens` null/≤0, throws a
  non-retriable `LlmException`.
- Not streaming — every call returns a single already-resolved-or-failed `CompletableFuture`.

## Telemetry

Registered against the `TelemetryService` you pass in, recorded **once per attempt** (retries included):

| Metric | Type | Label |
|---|---|---|
| `model_prompt_duration_seconds` | histogram | `prompt_kind` |
| `model_prompt_failures_total` | counter | `prompt_kind` |
| `model_embedding_duration_seconds` | histogram | `embedding_kind` |
| `model_embedding_failures_total` | counter | `embedding_kind` |

The label value is your `promptTelemetryLabel`, or `"unspecified"` when omitted. **Always pass a
stable label per logical call site** (`"taxonomy-primary-check"`, `"doc-index"`) — omitting it
collapses every call site into one series and destroys per-feature visibility.

## Structured JSON output

```scala
import com.fasterxml.jackson.databind.ObjectMapper
val mapper = new ObjectMapper()

val schemaNode = mapper.createObjectNode()
schemaNode.put("type", "json_schema")
// schemaNode.putObject("json_schema").put("name", "...").put("strict", true).set("schema", yourSchemaNode)

val request = Llm.ChatRequest.builder()
  .message(prompt)
  .maxTokens(maxTokens)
  .responseFormatJson(mapper.writeValueAsString(schemaNode))
  .build()

val parsed = mapper.readTree(llm.chat(request).join().getContent)
```

`responseFormatJson` is forwarded verbatim after a parse check — invalid JSON throws a non-retriable
`LlmException("invalid responseFormatJson ...")` before any request is made. Its *contents* are not
validated against what the endpoint supports.

## Semantic-validation retry pattern

The client's built-in retries only cover **transport** failures. If the model itself returns malformed
or semantically wrong output (bad JSON, missing fields, wrong category), that needs a *separate*
caller-owned loop — don't conflate the two:

1. Build the prompt for attempt `n` (optionally appending "your last answer was invalid because X").
2. Call `llm.chat(request).join().getContent()`.
3. Parse/validate; return on success.
4. If invalid and attempts remain, log a warning and loop; when exhausted, throw a dedicated exception
   carrying the last raw response (for debugging) with the last validation error as cause.
5. If step 2 throws an `LlmException` (as opposed to a validation failure), **rethrow immediately** —
   don't retry transport errors on top of the client's own retries.

## Porting from the OpenAI SDK

Treat every row as a **behavior change to flag**, not a mechanical rename.

| OpenAI SDK | This client | Notes |
|---|---|---|
| `messages=[{"role":"system",...},{"role":"user",...},...]` | single `message: String` | **No system role, no multi-turn history.** Flatten system instructions + user content into one string yourself. If the Python relied on conversation history, you must rebuild it into the prompt text on every call — there is no session state. |
| `temperature=0.7` | always `0` server-side | **Unsupported and silently overridden.** No field exists. If ported behavior depended on non-zero temperature, say so explicitly — that's a real loss, not a forgotten knob. |
| `max_tokens=...` | `.maxTokens(Integer)` | Same meaning, but **required** and must be positive, or the call throws before any HTTP request. |
| `response_format={"type":"json_schema",...}` | `.responseFormatJson(String)` | Raw JSON string, forwarded verbatim; only checked for parseability. |
| `stream=True` | unsupported | No streaming method exists. |
| `tools=[...]` / function calling | unsupported | No tool-call concept anywhere in this module. Redesign as a JSON-schema `response_format` prompt. |
| SDK retry-on-429/5xx | already internal | Don't re-wrap transport retries. Semantic retries are yours (above). |
| `response.choices[0].message.content` | `reply.getContent()` | Same JSON path, pre-unwrapped. |
| `client.embeddings.create(input=[...])` | `.embed(EmbedRequest)` → `List<float[]>` | No `model`/`dimensions`/`encoding_format` params — the endpoint name fixes the model. Batching at 32 is automatic and sequential. |

## Known limitations, recap

- No system prompt, no multi-turn conversation, no session state.
- No temperature control — always `0`.
- No streaming, no tool/function calling.
- `maxTokens` required and positive.
- Error response bodies never surfaced (deliberate — avoids leaking response content).
- Transport retries automatic; semantic-validation retries are yours to write.
- Embedding batches are sequential at 32/request.
