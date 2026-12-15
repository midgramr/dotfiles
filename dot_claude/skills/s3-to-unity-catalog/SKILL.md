---
name: s3-to-unity-catalog
description: Migrate a Spark (Scala) job from reading raw S3 parquet/TSV paths (e.g. s3://ttd-datapipe-data/parquet/rtb_*_cleanfile/v=5) to reading Unity Catalog tables via spark.table and TTD's metastore-shared-tables. Use when asked to migrate a read to Unity Catalog / UC, replace an S3 dataset URL with a table, or drop a --*Url option in favour of a catalog table.
---

# Migrate an S3 read to Unity Catalog

The goal is to replace `spark.read.parquet("s3://.../date=yyyyMMdd")` with
`spark.table(<Table>.name)` plus a time filter. The table name should come from the generated
constant in `metastore-shared-tables`, not a hand-typed string.

## 1. Look for prior art in the repo

Before writing anything, check whether the repo has already migrated a read. Copy that
migration's dependency versions, Spark config and shading rules rather than inventing new ones.

```bash
git log --oneline -i --grep="unity\|metastore\|UC" | head
grep -rn "UnityConfig\|metastore.tables\|spark.table(" --include=*.scala --include=*.gradle* . | grep -v /build/
```

If a prior commit exists, `git show <sha> -- '*.gradle' '<module>/**'` is the template. Also look
at later commits touching the same module's build file. Runtime classpath fixes, such as
shading relocations, often land in a follow-up commit.

## 2. Find the right table

Map the S3 path to a table. Raw RTB logs in `s3://ttd-datapipe-data/parquet/rtb_<name>_cleanfile/v=5`
usually map to `prod_rawdata.rtb_cleansed.<name_snake_case>`.

Confirm the table exists with the `databricks-cli` skill:

```bash
databricks tables list prod_rawdata rtb_cleansed | grep -i <keyword>
databricks tables get prod_rawdata.rtb_cleansed.<table> -o json   # columns + types
```

Find the generated Scala object, along with its YAML schema, in the shared-tables jar. This
assumes the jar is already in the Gradle cache. If it isn't, add the dependency and build once
first.

```bash
jar=$(find ~/.gradle -name "metastore-shared-tables_*<version>*.jar" | grep -v sources | head -1)
unzip -l $jar | grep -i <keyword>                       # e.g. .../rtb_cleansed/ConversionTracker.class
unzip -p $jar <path>/<table>.table.yaml | less          # columns, time_query_column, clustering
```

The import is the package path plus the object name, for example
`com.thetradedesk.spark.metastore.tables.rawdata.rtb_cleansed.ConversionTracker`.

## 3. Diff the schema against what the code uses

This is where migrations break. List every column the job reads from the old dataset and check
each one against the table:

- **Renamed columns.** The old parquet often used different names, for example `ConversionId`
  became `ConversionTrackerId`.
- **Case.** UC columns are PascalCase. Spark resolves names case-insensitively by default, but
  `Dataset.as[CaseClass]` and string-literal schemas may not. Alias to the old names where
  downstream code or case classes expect them.
- **Types.** Times are now real `timestamp` columns rather than strings. Calls such as
  `to_date(col, "yyyyMMdd")` must lose the format argument, because a format re-parses the
  timestamp as a string and yields nulls.
- **Gone columns.** If a column is missing entirely, stop and tell the user.

## 4. Replace the date partition with a time-range filter

There are no `date=` partitions any more. Filter on the table's `time_query_column` (from the
YAML, typically `ReportHourUtc`) over a half-open UTC day:

```scala
val startTime = Timestamp.from(date.atStartOfDay().toInstant(ZoneOffset.UTC))
val endTime = Timestamp.from(date.plusDays(1).atStartOfDay().toInstant(ZoneOffset.UTC))
spark.table(ConversionTracker.name)
  .filter(col("ReportHourUtc") >= lit(startTime) && col("ReportHourUtc") < lit(endTime))
```

Keep any existing row filters, such as an advertiser filter, after the time filter.

## 5. Wire up the session and remove the URL plumbing

- On the `SparkSession` builder in the entrypoint or command, add
  `.config(UnityConfig.getUCConfig(List("<catalog>")))`, importing
  `com.thetradedesk.ds.libs.metastore.client.spark.config.UnityConfig`. Use every catalog read,
  e.g. `prod_rawdata`.
- Delete the now-unused CLI option, the constructor parameter, and every place the URL is passed:
  Gradle run tasks, Airflow DAG arguments, and configs. Search for the option name across the
  repo.
- If an Airflow DAG in another repo passes the removed flag, tell the user, because the job will
  fail on an unknown option. Don't edit that repo unasked.

## 6. Dependencies and shading (Gradle)

Add the following to the module, using version properties that the root build defines (add them
at the root if this is the first migration):

```groovy
implementation "com.thetradedesk:metastore-client_${scalaShortVersion}:${metastoreClientVersion}"
implementation "com.thetradedesk.ds.libs:metastore-shared-tables_${scalaShortVersion}:${metastoreSharedTablesVersion}"
implementation "software.amazon.awssdk:secretsmanager:${awsSdkVersion}"
```

Mirror whatever shading the prior migration needed. In seggen, for example, that meant
`commons-pool2` as a dependency plus a `relocate "org.apache.commons.pool2"` in `shadowJar`. The
metastore-shared-tables version must be new enough to contain the table; the jar listing from
step 2 confirms this.

## 7. Verify

- Build the module's compile and fat-jar tasks, e.g. `./gradlew :<module>:shadowJar`, and report
  the result.
- Optionally sanity-check row counts for one day in Databricks SQL against the old S3 path:
  `SELECT count(*) FROM <table> WHERE ReportHourUtc >= '<day>' AND ReportHourUtc < '<day+1>'`.
- In the summary, call out behaviour changes, such as a different day boundary (S3 `date=` vs
  UTC `ReportHourUtc`) or renamed columns, and anything outside the repo that must change.
