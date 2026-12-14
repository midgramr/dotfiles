# `telemetry` — `TelemetryService` and metrics

```gradle
implementation "com.thetradedesk.base.telemetry:api:${ttdBaseVersion}"
implementation "com.thetradedesk.base.telemetry.impl:prometheus:${ttdBaseVersion}"   // pick ONE impl
```

Packages: `com.thetradedesk.base.telemetry.api`, `...impl.{nop,prometheus,otel}`.

## API (verbatim)

```java
public interface TelemetryService {
    void start();
    void stop();
    Counter counter(String name, String help, String... labelNames);
    Gauge gauge(String name, String help, String... labelNames);
    Summary summary(String name, String help, String... labelNames);
    SummaryBuilder summaryBuilder(String name, String help, String... labelNames);
    Histogram histogram(String name, String help, String... labelNames);
    HistogramBuilder histogramBuilder(String name, String help, String... labelNames);
}
```

```java
public interface Counter {
    void inc();
    void inc(double amount);
    void inc(String... labelValues);
    void inc(double amount, String... labelValues);
}

public interface Gauge {
    void set(double amount);   void set(double amount, String... labelValues);
    void inc(double amount);   void inc(double amount, String... labelValues);
    void dec(double amount);   void dec(double amount, String... labelValues);
}

public interface Histogram {
    List<Double> DEFAULT_BUCKETS = /* 0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5,
                                      0.75, 1.0, 2.5, 5.0, 7.5, 10.0 */;
    Timer startTimer(String... labelValues);
    void observe(double amount);
    void observe(double amount, String... labelValues);
}

public interface Summary {
    Timer startTimer(String... labelValues);
    void observe(double amt, String... labelValues);
}

public interface Timer extends AutoCloseable {}   // no methods of its own
```

`Timer` is a **marker for try-with-resources** — the observation is recorded in `close()`, in seconds.

```java
try (Timer t = latency.startTimer("myOperation")) {
    doWork();
}
```

Scala has no try-with-resources: call `close()` in a `finally`.

Builders for tuning buckets/quantiles:

```java
public interface HistogramBuilder { HistogramBuilder buckets(double[] buckets); Histogram build(); }
public interface SummaryBuilder {
    SummaryBuilder quantileAndError(double[][] quantileAndError);
    SummaryBuilder maxAge(Duration maxAge);
    SummaryBuilder ageBuckets(Integer ageBuckets);
    Summary build();
}
```

## Usage rules

Register the metric **once** (as a field), then record on it — don't call `counter(...)` per event.
The Prometheus impl caches by name+labels internally, but the OTel impl also caches and repeated
lookups are still wasted work.

```java
private final Counter requestCount = telemetryService.counter(
    "request_count", "Requests handled.", "status");
private final Histogram latency = telemetryService.histogram(
    "request_duration_seconds", "Request wall time.", "operation");

requestCount.inc("Succeeded");
```

`labelNames` are declared at registration; `labelValues` at record time and must be supplied in the
same order and count. Prometheus naming applies: `snake_case`, base-unit suffixes
(`_seconds`, `_bytes`, `_total`).

## Picking an impl

| Module / class | Use when |
|---|---|
| `impl:prometheus` → `PrometheusPullTelemetryService` | Long-running service that Prometheus scrapes. Serves `/metrics` over its own HTTP server. |
| `impl:prometheus` → `PrometheusPushTelemetryService` | Batch job / short-lived process. Pushes to a Pushgateway on a schedule. |
| `impl:otel` → `OtelPushTelemetryService` | You want OTLP export instead of Prometheus. |
| `impl:nop` → `NopTelemetryService` | Tests, or satisfying a required dependency. `NopTelemetryService.builder().build()` — no args. |

Downstream apps normally get these via the picocli mixins (`PrometheusPullTelemetryServiceMixin`,
`PrometheusPushTelemetryServiceMixin`, `OtelPushTelemetryServiceMixin`), which fall back to
`NopTelemetryService` when the relevant flag is absent. See `references/picocli.md`.

## Constructing impls — note the two-builder quirk

Both Prometheus services have **two** Lombok builders. `builder()` has no `baseLabels` field;
`baseLabelBuilder()` does. Reaching for `builder().baseLabels(...)` won't compile.

```java
// pull, no base labels
TelemetryService t = PrometheusPullTelemetryService.builder()
    .metricPrefix("mysystem_myapp_")
    .port(9102)                     // 0 = pick a free port; read it back with getPort()
    .build();

// pull, with base labels applied to every metric
TelemetryService t = PrometheusPullTelemetryService.baseLabelBuilder()
    .metricPrefix("mysystem_myapp_")
    .port(9102)
    .baseLabels(mapOfLabelToValue)
    .build();

// push
TelemetryService t = PrometheusPushTelemetryService.baseLabelBuilder()
    .metricPrefix("mysystem_myapp_")
    .jobId("mysystem.myapp")
    .address(new InetSocketAddress("prom-push-gateway.adsrvr.org", 80))
    .rate(Duration.ofSeconds(30))   // optional, default 30s
    .groupingKey(mapOfKeyToValue)   // optional
    .baseLabels(mapOfLabelToValue)
    .build();
```

`PrometheusPullTelemetryService.getPort()` returns the actual bound port after `start()` (useful when
you passed `0`), or `null` before.

```java
TelemetryService t = OtelPushTelemetryService.builder()
    .jobName("mysystem.myapp")      // becomes OTel resource attribute service.name
    .instanceId(instanceId)         // becomes service.instance.id; defaults to a random UUID
    .metricPrefix("mysystem_myapp_")
    .url(URI.create("http://otel-collector:4318"))
    .rate(Duration.ofSeconds(30))   // optional, default 30s
    .baseLabels(mapOfLabelToValue)
    .build();
```

`OtelPushTelemetryService.builder()` also accepts `address(String)` — **deprecated, superseded by
`url(URI)`**. It is only used when `url` is null. Use `url`.

## `metricPrefix` and `baseLabels`

`metricPrefix` is prepended verbatim to every metric name at registration (`metricPrefix + name`), so
include the trailing underscore. The picocli mixins derive it from your command class's package as
`<secondToLastPackageComponent>_<lastPackageComponent>_` — see
`generatePrometheusMetricPrefix` / `generateOtelMetricPrefix`.

`baseLabels` is a `Map<String,String>` of label name → constant value applied to every metric, on top
of the per-metric `labelNames`. Do not repeat a base label in a metric's own `labelNames`.

## Lifecycle

`start()` binds the HTTP server (pull) or starts the push scheduler; `stop()` tears it down. Register
metrics after `start()` where practical, and always start telemetry before the `LogService` that
counts log lines through it.
