# `spark` — helpers for Spark jobs

```gradle
implementation "com.thetradedesk.base.spark:common:${ttdBaseVersion}"
```

Scala 2.12 / Spark 3.5.0. Packages: `com.thetradedesk.base.spark.common`,
`com.thetradedesk.base.tupleSketch`, `com.thetradedesk.base.unsampledAvailsFilter`.

## `spark:common` publishes a shaded jar

`spark:common` applies the shadow plugin and **relocates** these packages under
`com.thetradedesk.base.common.shaded.*`:

`com.google.common`, `com.google.protobuf`, `io.grpc`, `io.netty`, `org.apache.commons.io`,
`org.apache.commons.cli`, `software.amazon`

Native netty libs under `META-INF/native/` are renamed to match. Consequences:

- Don't expect to reach guava/protobuf/grpc/netty/AWS-SDK classes *through* this dependency — pull
  them in yourself under their real names.
- If something reflectively looks up one of those class names, the relocation will break it.
- The relocation exists so the jar can be dropped onto an EMR/Spark classpath without colliding with
  the cluster's own copies of those libraries. Keep it in mind when shading again downstream.

## Serialization discipline

The helpers below take `TelemetryService`, `LogService`, and `SparkSession` as `@transient`
constructor params, and build their `Log` lazily/transiently — so instances can be captured in
closures and shipped to executors. Follow the same pattern in your own functions, and use
`SingletonMemoizer` (see `references/core.md`) for anything per-executor that must be created once
per JVM.

## Package-object helpers (`com.thetradedesk.base.spark.common`)

```scala
def getAlias[T](ds: Dataset[T]): String
def runWithProfiling[T](action: () => T): (T, Duration)
def persist[T](logService: LogService, dataset: Dataset[T]): Dataset[T]
```

- `getAlias` reads the dataset's `SubqueryAlias` from its analyzed plan and **throws
  `RuntimeException("No alias.")` if there isn't one**. So any dataset passed to these helpers must
  have been named with `.as("someAlias")`. This is the single most common failure here.
- `runWithProfiling` returns `(result, duration)`.
- `persist` calls `.persist()`, forces materialization with `.count()`, and logs
  `"End: Persist data set <alias>, recordCount=N, duration=D"`. Use it instead of a bare `.persist()`
  when you want the row count and timing in the log.

## `CheckpointFn` — round-trip a dataset through storage

```scala
val checkpoint = new CheckpointFn(telemetryService, logService, spark, baseUrl)
val fresh: Dataset[Row] = checkpoint(myDataSet.as("myAlias"))
```

A `Dataset[Row] => Dataset[Row]`. Writes the dataset as snappy Parquet to
`<url>/<yyyyMMdd'T'HHmmss.SSSSSS>-<alias>` (mode `overwrite`), then reads it back and re-applies the
alias. This truncates the logical plan — the point is to stop plan growth / recomputation on long
iterative jobs, at the cost of a full write+read. Records the write time on a gauge named
`checkpoint` labeled `dataSet`, and logs start/end with the destination URL.

Requires an alias on the input (see `getAlias` above). Each call writes to a fresh timestamped path,
so nothing is reused between calls — clean up the base URL yourself.

## Node detection

```scala
final case class DetectClusterNodesResult(coreNodes: List[String])

final case class DetectClusterNodesFn(
  @transient telemetryService: TelemetryService,
  @transient logService: LogService,
  @transient spark: SparkSession,
  expectedCoreNodeCount: Int
) extends (() => DetectClusterNodesResult)
```

Polls the **YARN** ResourceManager for `RUNNING` node reports until it sees
`expectedCoreNodeCount` nodes, or until 120s pass with no change in the node set. Returns the distinct
sorted hostnames. YARN-specific — it won't work on a non-YARN Spark deployment.

```scala
final case class DetectSparkNodesResult(driverNode: String, executorNodes: List[String])

final case class DetectSparkNodesFn(
  @transient telemetryService: TelemetryService,
  @transient logService: LogService,
  @transient spark: SparkSession,
  expectedNodes: List[String],
  minExecutorNodeCount: Int,
  skipMissingExecutorCheck: Boolean = false
) extends (() => DetectSparkNodesResult)
```

Finds which hosts actually have live executors by running a wide `parallelize(0 until p, p)` job (`p`
picked from a set of large primes) and collecting the distinct hostnames each partition reports.
Retries up to 256 times until `minExecutorNodeCount` is reached. Use this before work that needs to
know the real executor set — e.g. pinning a distributed resource per host. Driver node comes from
`InetAddress.getLocalHost.getCanonicalHostName`.

## Narrow modules — probably not what you want

**`spark:tupleSketch`** (`com.thetradedesk.base.tupleSketch`) — two Spark `Aggregator`s over Apache
DataSketches tuple sketches, both defaulting to `lgK = 14` and both serializing to `Array[Byte]`
(`Encoders.BINARY` output, kryo buffer):

- `IntegerSketchBuildAggregator(lgK)` — aggregates `SketchInput(key: String, value: Int)` into a sketch.
- `IntegerSketchUnionAggregator(lgK)` — unions already-serialized sketch `Array[Byte]` values.

**`spark:unsampledAvailsFilter`** (`com.thetradedesk.base.unsampledAvailsFilter`) —
`UnsampledAvailsFilter(spark, filterByAllowInternalDataUsage = true, filterYahooSsp = true, filterRokuSsp = true)`,
a `Dataset[Row] => Dataset[Row]` that drops restricted-publisher avails. It **hardcodes production S3
paths** (a Roku CSV and the provisioning `supplyvendor` table) and reads them through
`AutoObjectStorageClient`. Only usable in an environment with access to those buckets.
