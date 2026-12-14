# `logging` — `LogService` / `Log`

```gradle
implementation "com.thetradedesk.base.logging:api:${ttdBaseVersion}"
implementation "com.thetradedesk.base.logging.impl:log4j2:${ttdBaseVersion}"   // pick ONE impl
```

Packages: `com.thetradedesk.base.logging.api`, `...impl.{core,nop,log4j,log4j2}`.

Base's logging is a thin facade over log4j/log4j2, whose point is (a) **lazy message construction** so
disabled levels cost nothing, (b) **built-in per-key throttling** for noisy lines, (c) **metrics on
log volume**, and (d) a **programmatic tap** (`Sinks`) so code can observe its own log stream.

## Picking an impl

| Module | Use when |
|---|---|
| `logging.impl:log4j2` | Default for new services. Config via a `log4j2.xml` URL. |
| `logging.impl:log4j` | Legacy log4j 1.2, plus optional Sumo Logic appender fields. |
| `logging.impl:nop` | Tests, or a required-but-unwanted `LogService` dependency. |
| `logging.impl:core` | You are writing a *new* backend — provides `AbstractLog`/`AbstractLogService`. Not needed to consume. |

Most downstream code never constructs a `LogService` directly — the picocli `Log4j2ServiceMixin` /
`Log4jServiceMixin` do it from `--logLevel`. See `references/picocli.md`.

## API (verbatim)

```java
public interface LogService {
    void start();
    void stop();
    Log getLog(Class<?> clazz);
    Sinks<LogEvent> getLogEventSinks();
}
```

```java
public interface Log {
    void trace(Supplier<String> supplier);
    void trace(Supplier<String> supplier, Throwable throwable);
    void debug(Supplier<String> supplier);
    void debug(Supplier<String> supplier, Throwable throwable);
    void info(Supplier<String> supplier);
    void info(Supplier<String> supplier, Throwable throwable);
    void warn(Supplier<String> supplier);
    void warn(Supplier<String> supplier, Throwable throwable);
    void error(Supplier<String> supplier);
    void error(Supplier<String> supplier, Throwable throwable);

    void infoMessage(LogMessageSupplier supplier);   // aliases for the LogMessageSupplier overloads
    void debugMessage(LogMessageSupplier supplier);
    void warnMessage(LogMessageSupplier supplier);
    void errorMessage(LogMessageSupplier supplier);

    void trace(LogMessageSupplier supplier);
    void debug(LogMessageSupplier supplier);
    void info(LogMessageSupplier supplier);
    void warn(LogMessageSupplier supplier);
    void error(LogMessageSupplier supplier);

    Mdc getMdc();
    Ndc getNdc();
}
```

`LogService` is not a `Startable` by type, but has the same `start()`/`stop()` shape — start it before
anything logs. `LogLevel` is `TRACE, DEBUG, INFO, WARN, ERROR`.

## Normal usage

```java
private final Log log = logService.getLog(MyClass.class);

log.info(() -> "processed " + count + " rows in " + duration);
log.error(() -> "failed to fetch " + url, throwable);
```

Scala:
```scala
private val log = logService.getLog(classOf[MyClass])
log.info(() => s"processed $count rows")
```

**Always pass a lambda, never a pre-built string.** The supplier is only invoked if the level is
enabled — that's the entire reason the API looks like this.

## Throttling a noisy line

`LogMessage` carries an optional `throttlingKey`; lines sharing a key share a rate cap.

```java
@Value @Builder
public class LogMessage {
    String message;                     // use this OR messageSupplier
    Supplier<String> messageSupplier;
    String throttlingKey;               // null = "no key" bucket; "" is a DISTINCT valid key
    Throwable throwable;
}
```

```java
log.warn(() -> LogMessage.builder()
    .messageSupplier(() -> "retrying " + url)
    .throttlingKey("retry-" + host)
    .build());
```

Note the two different supplier types: `log.warn(Supplier<String>)` vs
`log.warn(LogMessageSupplier)` (a `Supplier<LogMessage>`). The lambda above resolves to the latter
because it returns a `LogMessage`.

Configure the cap on the `LogService` builder with `ThrottlingConfig`:

- `ThrottlingConfig.disabled()` — `maxLogsPerWindow=0, windowMs=0`; no buckets are allocated at all
  (fast path). This is the default when the field is omitted.
- `ThrottlingConfig.defaults()` — 10 logs per key per 60s.
- `ThrottlingConfig.builder().maxLogsPerWindow(n).windowMs(ms).build()` — custom.

Behavior when enabled: within a fixed window slot, the first `maxLogsPerWindow` messages per key are
emitted and the rest dropped. When the window rolls, a single **WARN** line is emitted —
`"Suppressed N logs for '<logName>:<key>' in the last <n>s"` — so keep WARN enabled on loggers that
use throttled methods, or you'll lose the fact that suppression happened.

## MDC / NDC

```java
public interface Mdc { void add(Map<String, String> keysValues); void remove(Collection<String> keys); }
public interface Ndc { void push(String key); void pop(); }
```

Thread-local context maps onto the backend's own MDC/NDC. Always `remove`/`pop` in a `finally` — these
are thread-locals and leak across pooled-thread reuse otherwise.

## Tapping the log stream (`Sinks`)

```java
public interface Sinks<E> { void add(Consumer<E> sink); void remove(Consumer<E> sink); }
```

```java
public final class LogEvent {
    LogEvent(String logName, Instant timestamp, LogLevel logLevel, String ndc,
             Map<String, Object> mdc, String message, Throwable throwable);
}
```

`logService.getLogEventSinks().add(event -> ...)` lets code observe every emitted event — used for
things like surfacing recent errors on a status endpoint or forwarding to another system. The `nop`
impl's sinks are no-ops.

## Constructing an impl directly

```java
LogService logService = Log4j2LogService.builder()
    .telemetryService(telemetryService)          // REQUIRED — asserted non-null
    .configurationUrl(url)                        // URL to log4j2.xml; null = leave log4j2 as configured
    .logLevel(LogLevel.INFO)
    .manageLog4jLifecycle(true)                   // default true: reconfigures log4j2 on start, restores on stop
    .throttlingConfig(ThrottlingConfig.defaults()) // optional, default disabled
    .build();
```

`Log4jLogService.builder()` takes the same fields plus `sumoUrl`, `sumoSourceHost`, `sumoSourceName`,
`sumoSourceCategory` for the Sumo Logic appender.

`NopLogService.builder().build()` takes nothing; throttling is forced off.

Note `configurationUrl` is a `java.net.URL`, not a `URI` — the picocli mixins do
`UrlUtil.validateFileUrl(uri)` then `.toURL()`.

## Metrics emitted

The log4j/log4j2 services register a counter `<prefix>count` ("Number of logs.") labeled by `level`
against the `TelemetryService` you pass in — which is why `telemetryService` is required rather than
optional. Pass `NopTelemetryService.builder().build()` if you don't want it.
