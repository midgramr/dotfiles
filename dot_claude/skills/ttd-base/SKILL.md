---
name: ttd-base
description: Use when writing Java/Scala that consumes TTD's shared library monorepo `com.thetradedesk.base` ("base") — i.e. whenever you see or need imports under `com.thetradedesk.base.*`, or symbols like TelemetryService, LogService, Log, ObjectStorageClient, Startable, Factory, UrlUtil, AuthTokenSupplier, AuthTokenVerifier, Llm/DatabricksLlm, Slack/WebApiSlack, InfiniBuffer, PostgresDatabaseSub, CheckpointFn, or any picocli mixin (AppMixin, BackstageMixin, DbMixin, SchedulerMixin, OidcClientAuthenticationMixin, SpiffeClientAuthenticationMixin, DatabricksLlmMixin, GrpcServerMixin, Log4j2ServiceMixin, PrometheusPullTelemetryServiceMixin, OtelPushTelemetryServiceMixin, MainUtil). Also use when adding a `com.thetradedesk.base.*` Gradle dependency, when picking an api-vs-impl module, or when porting Python/OpenAI-SDK LLM code to TTD's much narrower `Llm` client.
---

# `com.thetradedesk.base` ("base") — shared library monorepo

Team-owned monorepo of common helpers, consumed by downstream repos as published Maven artifacts.
Java 8 + Scala 2.12. Everything below is verified against the source, not inferred.

**This file is an index. It deliberately does not contain API details — load the reference file for
the area you are working in (see the routing table at the bottom).**

## Module overview (one line each)

| Module | What it gives you |
|---|---|
| `core` | `Startable`/`Factory` lifecycle contracts, memoizers, `UrlUtil`, `HealthChecker`, `TimeoutDetector`, executor/thread/file helpers |
| `telemetry:api` + `impl:{nop,prometheus,otel}` | `TelemetryService` → `Counter`/`Gauge`/`Histogram`/`Summary`/`Timer`; Prometheus pull & push, OTel push, or no-op |
| `logging:api` + `impl:{core,nop,log4j,log4j2}` | `LogService`/`Log` with lazy supplier-based messages, MDC/NDC, per-key throttling, programmatic `Sinks<LogEvent>` |
| `cloud:storage:api` + `impl:{core,awss3,azbs,auto}` | `ObjectStorageClient` — one async get/put/list/delete API over S3 and Azure Blob, with built-in retry; `auto` routes by URL scheme |
| `auth:client:{api,impl:oidc,impl:spiffe}` | `AuthTokenSupplier` — OIDC client-credentials, RFC 8693 token exchange, or SPIFFE JWT-SVID |
| `auth:server:{api,impl:jwt}` | `AuthTokenVerifier` — verify an inbound OIDC JWT and get its claims |
| `llm:api` + `impl:databricks` | `Llm` — chat completion + embeddings against a Databricks model-serving endpoint |
| `slack:api` + `impl:webApiSlack` | `Slack` — post/upload/read-history/lookup-user/delete-bot-messages via the Slack Web API |
| `picocli:{core,main}` + `picocli:mixin:*` (12) | The application framework: `MainUtil` entrypoint plus drop-in mixins that turn CLI flags/env vars into wired-up services |
| `spark:common` | `CheckpointFn`, cluster/node detection, `persist`/`runWithProfiling` helpers for Spark jobs |
| `spark:{tupleSketch,unsampledAvailsFilter}` | Narrow, domain-specific Spark aggregators/filters |
| `db:pg:sub` | `PostgresDatabaseSub` — a real Postgres in Docker for integration tests |
| `infini:buffer` | Specialized large local/remote shared byte-buffer with RDMA-ish semantics |
| `buildTool:{git,docker}` | Build-time helpers: git-derived version numbers, Docker image builds |

**Don't reach for these:** `buildSrc` (this repo's own build logic), `thirdparty:picocli` (a vendored
jar — see `references/picocli.md`), `infini:buffer` (highly specialized), `spark:tupleSketch` /
`spark:unsampledAvailsFilter` (single-purpose).

## Gradle coordinates — get this right first

`maven-publish` on a nested Gradle project produces **groupId = `com.thetradedesk.base` + the dotted
path of the parent projects, artifactId = the leaf project name.** There are no hyphenated artifact
ids. Convert a Gradle path by replacing the last `:` with the group/artifact boundary:

```
core                      →  com.thetradedesk.base:core
telemetry:api             →  com.thetradedesk.base.telemetry:api
telemetry:impl:prometheus →  com.thetradedesk.base.telemetry.impl:prometheus
logging:api               →  com.thetradedesk.base.logging:api
logging:impl:log4j2       →  com.thetradedesk.base.logging.impl:log4j2
cloud:storage:api         →  com.thetradedesk.base.cloud.storage:api
cloud:storage:impl:auto   →  com.thetradedesk.base.cloud.storage.impl:auto
auth:client:api           →  com.thetradedesk.base.auth.client:api
auth:client:impl:oidc     →  com.thetradedesk.base.auth.client.impl:oidc
auth:client:impl:spiffe   →  com.thetradedesk.base.auth.client.impl:spiffe
auth:server:api           →  com.thetradedesk.base.auth.server:api
auth:server:impl:jwt      →  com.thetradedesk.base.auth.server.impl:jwt
llm:api                   →  com.thetradedesk.base.llm:api
llm:impl:databricks       →  com.thetradedesk.base.llm.impl:databricks
slack:api                 →  com.thetradedesk.base.slack:api
slack:impl:webApiSlack    →  com.thetradedesk.base.slack.impl:webApiSlack
picocli:core              →  com.thetradedesk.base.picocli:core
picocli:main              →  com.thetradedesk.base.picocli:main
picocli:mixin:<name>      →  com.thetradedesk.base.picocli.mixin:<name>
spark:common              →  com.thetradedesk.base.spark:common
db:pg:sub                 →  com.thetradedesk.base.db.pg:sub
infini:buffer             →  com.thetradedesk.base.infini:buffer
buildTool:git             →  com.thetradedesk.base.buildTool:git
```

Two traps:

- **Java packages do not always mirror coordinates.** `auth:client:api` publishes as
  `com.thetradedesk.base.auth.client:api` but its package is `com.thetradedesk.base.auth.api`
  (no `.client`). Always confirm the package from an existing import, not from the coordinate.
- **`~/.m2/repository` may hold stale paths** from earlier module layouts (e.g. a leftover
  `auth/impl/oidc`). Trust `settings.gradle` in the base repo over local m2 directories.

### Version

Declare a `ttdBaseVersion` property and reference it. **Do not hardcode a version you saw
somewhere** — find the value the consuming repo already uses (`gradle.properties`, root
`build.gradle`, or an existing `com.thetradedesk.base*` dependency line). Versions look like
`1.4.47` (releases) or `1.4.47-SNAPSHOT` (staging/local builds).

```gradle
implementation "com.thetradedesk.base.logging:api:${ttdBaseVersion}"
implementation "com.thetradedesk.base.logging.impl:log4j2:${ttdBaseVersion}"
```

### Resolution (Cloudsmith)

These artifacts are **not on Maven Central**. The consuming repo needs the TTD Cloudsmith repos and
credentials, or resolution fails in a way that looks like a wrong coordinate:

```gradle
maven { name = "ttd-release"  ; url = uri("https://pkgs.adsrvr.org/basic/libs-prod/maven/") ;    credentials { username = System.getenv().TTD_CLOUDSMITHUSERNAME; password = System.getenv().TTD_CLOUDSMITHAPITOKEN } }
maven { name = "ttd-snapshot" ; url = uri("https://pkgs.adsrvr.org/basic/libs-staging/maven/") ; credentials { username = System.getenv().TTD_CLOUDSMITHUSERNAME; password = System.getenv().TTD_CLOUDSMITHAPITOKEN } }
maven { name = "ttd-proxy"    ; url = uri("https://pkgs.adsrvr.org/basic/public-repo-proxy-maven-org/maven/") ; credentials { username = System.getenv().TTD_CLOUDSMITHUSERNAME; password = System.getenv().TTD_CLOUDSMITHAPITOKEN } }
```

`-SNAPSHOT` versions live in `libs-staging`, releases in `libs-prod`.

## Language level — Java 8, Scala 2.12

The whole repo pins `JavaLanguageVersion.of(8)` (Amazon Corretto) and compiles Scala 2.12.11 with
`-target:jvm-1.8`. So: **no records, no `var`, no `List.of`/`Map.of`, no text blocks, no
`java.net.http.HttpClient`, no `Optional.orElseThrow()` no-arg, no streams-toList.** This is why
`DatabricksLlm` and `WebApiSlack` use `HttpURLConnection` — that's correct here, not legacy debt.
Don't "modernize" a base call site; and if your own module is on a newer JDK, remember base's
published bytecode is 8.

## Cross-cutting conventions

**api / impl split.** Compile against the `api` module's interface and depend on exactly one `impl`
for the concrete class. Downstream code should type variables as the interface (`LogService`,
`TelemetryService`, `Llm`, `ObjectStorageClient`) and only name the impl at construction.

**Lombok builders on private constructors.** Almost nothing is constructed with `new`. The pattern is
`X.builder().field(v)...build()`. Required fields are validated inside the constructor, so a missing
one throws `IllegalArgumentException` (or trips an `assert`) at `.build()` — not later. Request/config
value classes use `@Builder(toBuilder = true)`, so you can copy-and-tweak with `.toBuilder()`.

**`Startable` lifecycle.** `com.thetradedesk.base.core.Startable` is just `start()` / `stop()`. Many
things implement it (every picocli mixin, `AuthTokenSupplier`, `TelemetryService`-ish services,
`PostgresDatabaseSub`). Use `StartableUtil.callWithResources(resources, callable)` to start a list,
run a body, and stop them in reverse order even on failure — or `startResources`/`stopResources` when
you manage the lifetime yourself.

**Request/Reply + `CompletableFuture`.** The I/O-facing interfaces (`Llm`, `Slack`,
`ObjectStorageClient`) expose one method per operation taking a nested `XxxRequest` class and
returning `CompletableFuture<XxxReply>`. Blocking with `.join()` is the normal downstream pattern —
just remember `.join()` wraps the cause in `CompletionException`, so unwrap via `getCause()`.

**`Nop*` impls are the standard stub.** When a builder demands a `TelemetryService` or `LogService`
you don't have (tests, disabled features), pass `NopTelemetryService.builder().build()` /
`NopLogService.builder().build()` rather than `null`. Several builders default to the Nop log service
themselves.

**Errors are thrown.** This codebase throws exceptions — `LlmException`, `SlackException` (both with
`isRetriable()`), `NoSuchKeyException`, or plain `RuntimeException`. There is no `Either`/`Try`
convention; don't introduce one.

**Logging is supplier-based.** `log.info(() -> "msg " + x)` — the lambda keeps formatting off the hot
path when the level is disabled. Never pre-concatenate into an eager `String`.

## Which reference file to read

Load only what you need. These are instructions, not a menu:

- Read `references/core.md` **before** implementing a lifecycle (`Startable`), building URLs for
  cloud paths (`UrlUtil`), adding a readiness/liveness check, or memoizing an expensive singleton.
- Read `references/logging.md` **before** obtaining a `Log`, choosing between the log4j / log4j2 /
  nop backends, adding MDC/NDC context, or throttling a noisy log line.
- Read `references/telemetry.md` **before** adding any metric, or choosing/configuring a
  `TelemetryService` impl (Prometheus pull vs push vs OTel vs nop).
- Read `references/cloud-storage.md` **before** reading or writing any S3 / Azure Blob object, or
  configuring retries and `assumedRoleArn`.
- Read `references/auth.md` **before** obtaining a bearer token for an outbound call (OIDC, token
  exchange, SPIFFE) or verifying an inbound JWT on a server.
- Read `references/picocli.md` **before** creating or editing a `*Command` class, adding a mixin,
  wiring application startup, or adding a `--flag` / `TTD__*` env var. Also read it if a build fails
  with missing picocli classes.
- Read `references/llm.md` **before** calling `Llm.chat`/`Llm.embed`, constructing a `DatabricksLlm`,
  or porting any Python/OpenAI-SDK code to this client (its surface is far narrower — a naive port
  silently drops behavior).
- Read `references/slack.md` **before** posting to Slack, uploading a file, or reading channel /
  thread history.
- Read `references/spark.md` **before** writing a Spark job that uses base's checkpoint, persist, or
  cluster-node-detection helpers — and to understand the shaded/relocated jar.
- Read `references/misc.md` **only if** you specifically need a Dockerized Postgres for tests
  (`db:pg:sub`), `infini:buffer`, or the git/docker build tools.
