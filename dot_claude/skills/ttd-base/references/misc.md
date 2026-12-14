# Niche modules: `db:pg:sub`, `infini:buffer`, `buildTool:*`

You probably don't need any of these. They're here so you can recognize them in an existing codebase.

## `db:pg:sub` — real Postgres in Docker, for tests

```gradle
testImplementation "com.thetradedesk.base.db.pg:sub:${ttdBaseVersion}"
```

Package `com.thetradedesk.base.db.pg.sub`. "sub" = *substitute* — a throwaway Postgres so integration
tests run against the real engine instead of an in-memory fake. **Requires a working Docker daemon.**

```java
PostgresDatabaseSub db = PostgresDatabaseSub.builder()
    .logService(logService)              // REQUIRED — dereferenced in the constructor, null throws NPE
    .version("15.2")                      // default "15.2"; becomes the postgres Docker image tag
    .databaseName("mytests")
    .databaseServerPort(15432)            // omit for a random free host port
    .explainSqlStatements(false)          // true → preload auto_explain and log every statement's plan
    .delayAutovacuumAnalyze(false)        // true → effectively disable autovacuum ANALYZE
    .preserveDatabase(false)              // true → keep the database between runs
    .build();

db.start();
try {
    DataSource ds = db.getDataSource();
    // also: getDatabaseUrl(), getDatabasePort(), getDatabaseUser(), getDatabasePass(),
    //       getDatabaseSchema(), getConnectionProperties()
} finally {
    db.stop();   // it's Startable AND AutoCloseable; close() delegates to stop()
}
```

Pulls `docker.pkgs.adsrvr.org/public-repo-proxy-docker-hub/postgres:<version>`, boots it with
`max_connections=400` and an admin `admin/admin/admin` role, then derives a per-run image/container
from a hash of the parameters so repeated runs with identical settings reuse work. Concurrent test JVMs
are serialized through `SystemLock`, a package-private `FileLock` under
`${java.io.tmpdir}/com.thetradedesk.base.db.pg.sub.SystemLock/<name>` — which is also why two builds on
one machine won't race, but a stuck process can block others.

`explainSqlStatements(true)` is the useful debugging knob: every statement's `EXPLAIN ANALYZE` output
lands in the container log.

## `infini:buffer` — specialized shared byte buffer

```gradle
implementation "com.thetradedesk.base.infini:buffer:${ttdBaseVersion}"
```

Package `com.thetradedesk.base.infini.buffer`. A large memory-mapped local buffer (default allocatable
size **256 GiB**) that can also be read from a *remote* peer over a custom async socket protocol
(`RemoteInfiniBufferStub`), with 60s send/receive timeouts. Offsets are `long`, sizes `int`.

Entry points: `InfiniBufferHub.getInstance().setUp(name, size)` / `.tearDown(name)`, or
`SingletonInfiniBufferFactory(name, localSize)` (a `Factory<InfiniBuffer>`, so `Startable` +
`Serializable` for Spark). `InfiniBuffer` itself offers `allocateLocalBuffer`,
`allocateLocalFile`, `attachLocalFile`/`detachLocalFile`, read-only / read-write / private-read-write
buffer views, and `cacheLocalFromRemoteBuffer*` / `copyFromRemoteBufferIntoBuffer` returning
`CompletableFuture`s.

Do not adopt this for ordinary caching or IPC — it's tuned for one specific large-scale data-sharing
pattern, and misuse means direct-memory exhaustion. If you're reading code that uses it, treat the
buffer as an opaque handle and read the source.

## `buildTool:git` / `buildTool:docker` — build-time only

```gradle
implementation "com.thetradedesk.base.buildTool:git:${ttdBaseVersion}"
implementation "com.thetradedesk.base.buildTool:docker:${ttdBaseVersion}"
```

Used from Gradle build logic, not application code.

```java
String v = GitVersionCalculator.builder().projectPath(repoRoot).build().getNextVersion();
```

Reads `MAJOR` / `MINOR` from a `VERSION` properties file at the project root, then derives the patch
number by counting commits between the `MAJOR.MINOR.0` tag and `origin/master` — giving
`MAJOR.MINOR.PATCH`. That's the scheme base itself uses; local builds append `-SNAPSHOT`.

```java
DockerTool.builder()
    .dockerFile(file).parentProjectName(p).projectName(n).projectVersion(v)
    .buildArgs(map)                 // all five are asserted non-null
    .build()
    .buildDockerImage();
```

Wraps docker-java to build an image, with an internal semaphore serializing concurrent builds.

Note `buildSrc/` in the base repo contains near-duplicates (`DockerTool`, `VersionTool`,
`AwsGradleUtils`) used by base's own build. Those are **not published** — don't reference them.
