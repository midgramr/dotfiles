# `core` — lifecycle, URLs, memoization, health

```gradle
implementation "com.thetradedesk.base:core:${ttdBaseVersion}"
```

Package `com.thetradedesk.base.core`. No transitive deps beyond Lombok (compile-only). Almost every
other base module depends on this one.

## `Startable` — the lifecycle contract

```java
public interface Startable {
  void start();
  void stop();
}
```

That's the whole interface. Implemented by every picocli mixin, `AuthTokenSupplier`,
`PostgresDatabaseSub`, `HealthChecker`, `TimeoutDetector`, and more. Not `AutoCloseable` — do not
expect try-with-resources to work on it.

`Factory<T>` composes it with the JDK functional interfaces — use it when something both produces and
recycles a resource:

```java
public interface Factory<T> extends Startable, Supplier<T>, Consumer<T>, Serializable {}
```

`accept(T)` is the "give it back" / release side; `get()` acquires.

## `StartableUtil` — start/stop a set of resources safely

```java
static <R extends Startable, T> T callWithResources(R[] resources, Callable<T> callable);
static <R extends Startable, T> T callWithResources(Iterable<R> resources, Callable<T> callable);
static <R extends Startable> void startResources(R[] resources);          // also Iterable
static <R extends Startable> void stopResources(R[] resources);           // also Iterable / Iterator
```

`callWithResources` starts each resource in order, runs the callable, then stops them in **reverse**
order in a `finally` — so a failure partway through still unwinds what was already started. This is
the idiomatic way to run an application body:

```java
StartableUtil.callWithResources(
    new Startable[]{ telemetryService, logService, authTokenSupplier },
    () -> { doWork(); return null; }
);
```

`startResources` also unwinds on failure (it stops what it started), but leaves everything running on
success — pair it with `stopResources` yourself.

## `UrlUtil` — dir-vs-file URL discipline

Base treats a URI ending in `/` as a **directory** and one not ending in `/` as a **file**, and
enforces it. Get this wrong and object-storage paths silently come out malformed.

```java
static URI normalizeDirUrl(URI url);                              // strips extra trailing slashes, guarantees exactly one
static URI resolveFileUrl(URI baseDirUrl, String relativeFileUrl);
static URI resolveFileUrl(URI baseDirUrl, String first, String... rest);
static URI resolveDirUrl(URI baseDirUrl, String relativeDirUrl);
static URI resolveDirUrl(URI baseDirUrl, String first, String... rest);
static void validateDirUrl(URI url);    // throws RuntimeException unless it ends with "/"
static void validateFileUrl(URI url);   // throws RuntimeException if it ends with "/"
```

The `resolve*` methods strip leading/trailing slashes off each component and join with `/`, so
components are safe to pass either way (`"a/"`, `"/a"`, `"a"` all behave). Unlike
`java.net.URI.resolve`, these never discard the base path — prefer them.

```java
URI dir  = UrlUtil.resolveDirUrl(base, "2026", "08", "04");   // .../2026/08/04/
URI file = UrlUtil.resolveFileUrl(dir, "part-0000.parquet");  // .../2026/08/04/part-0000.parquet
```

## Memoizers — lazy, thread-safe singletons

All three are `Supplier<T>` + `Serializable` (so they survive Spark closure serialization) and are
built via Lombok builders.

```java
SynchronizedMemoizer.<T>builder().supplier(supplier).build();   // lock-guarded lazy init, per instance
AutoCloseableMemoizer.<T>builder().supplier(supplier).build();  // lazy init + close() delegates if the value is AutoCloseable
SingletonMemoizer.<T>builder().id("some-key").supplier(supplier).build();  // JVM-wide, keyed by id
```

`SingletonMemoizer` is the one to reach for in Spark: instances are serialized to executors, but the
value is created once per JVM per `id` via a static `ConcurrentHashMap`. Two memoizers with the same
`id` share one value — pick ids carefully.

`AutoCloseableMemoizer.close()` is a no-op if the value was never created, and only closes when the
value actually implements `AutoCloseable`.

## `HealthChecker` — readiness/liveness state machine

```java
HealthChecker.builder()
    .readyCheckRn(runnable)             // throw to signal "not ready yet"
    .healthyCheckRn(runnable)           // throw to signal "unhealthy"
    .readyRn(runnable)                  // called once, when readiness is first achieved
    .healthyRn(runnable)                // called on each unhealthy → healthy transition
    .unhealthyRn(runnable)              // called on each healthy → unhealthy transition
    .initialCheckDelay(Duration)        // default 0ms
    .unreadyCheckDelay(Duration)        // default 500ms — retry cadence before ready
    .healthyCheckDelay(Duration)        // default 5s — cadence while healthy
    .unhealthyCheckDelay(Duration)      // default 500ms — cadence while unhealthy
    .maxHealthyCheckDuration(Duration)  // default 10s — a check exceeding this fires unhealthyRn
    .build();
```

Every field is optional; omitted `Runnable`s become no-ops and omitted `Duration`s take the defaults
above. **Checks signal failure by throwing**, not by returning a boolean. `start()` begins polling on
an internal single-thread scheduler; `stop()` shuts it down. There are no `isReady()`/`isHealthy()`
getters — react in the `readyRn`/`healthyRn`/`unhealthyRn` callbacks (e.g. flip a flag your HTTP
health endpoint reads).

The `maxHealthyCheckDuration` guard runs on a second scheduler: if `healthyCheckRn` hangs past the
limit, `unhealthyRn` fires even though the check hasn't returned.

## `TimeoutDetector` — watchdog with reset

```java
TimeoutDetector detector = TimeoutDetector.builder()
    .timeout(Duration.ofMinutes(5))
    .runnable(TerminateProcessRn.builder().build())
    .build();
detector.start();
// ... on each unit of progress:
detector.reset();
detector.stop();
```

`Startable`. Fires `runnable` if `reset()` isn't called within `timeout`. `reset()` cancels and
reschedules.

`TerminateProcessRn` is the standard action: prints a message, spawns a daemon thread calling
`Runtime.exit(1)`, waits 5s, then `Runtime.halt(1)` if the graceful exit hasn't happened.

## Small utilities

- `FutureUtil.waitForFuture(Future<T>)` — polls `isDone()` every 100ms then returns `future.get()`.
  Interrupt-tolerant (swallows `InterruptedException` and keeps waiting).
- `ExecutorServiceUtil.shutdownAndWaitForExecutorService(ExecutorService)` — `shutdown()` then
  block until terminated in 100ms increments.
- `ThreadUtil.waitForInterruptSignal()` — sleep forever until interrupted. Use to park a `main`
  thread after startup.
- `LocalFileSystemUtil.recursiveCreateDir(Path)` — `createDirectories` with lock + retry, tolerating
  the `FileAlreadyExistsException` race on shared/network filesystems; gives up after a bounded number
  of attempts and throws.
- `LocalFileSystemUtil.recursiveDeletePath(Path, boolean ignoreFailures)` — walk-and-delete, with an
  option to swallow per-file failures.
