# `picocli` — the application framework (entrypoint + mixins)

This is the part of base that most downstream services actually build on. A "mixin" is a small Scala
class that (a) declares some `@CommandLine.Option` CLI flags, (b) implements `Startable`, and (c)
exposes a fully-constructed service built from those flags. You attach the mixins you need to your
`*Command` class and read `mixin.logService` / `mixin.telemetryService` / `mixin.llm` / etc. — no
manual builder wiring.

```gradle
implementation "com.thetradedesk.base.picocli:main:${ttdBaseVersion}"
implementation "com.thetradedesk.base.picocli:core:${ttdBaseVersion}"
implementation "com.thetradedesk.base.picocli.mixin:app:${ttdBaseVersion}"
implementation "com.thetradedesk.base.picocli.mixin:log4j2:${ttdBaseVersion}"
// ... one line per mixin you use
implementation "com.thetradedesk.base.thirdparty:picocli:${ttdBaseVersion}"   // see "vendored picocli" below
```

## Vendored picocli — read this before debugging a build failure

Base does **not** depend on `info.picocli:picocli` from Maven. `thirdparty:picocli` wraps a vendored
`picocli.jar` (a `4.7.7-SNAPSHOT` build) as a resource, unpacks it into its own class output, and
re-exposes it via `api files(...)`. Every mixin module compiles against that.

So in a consuming repo, depend on **`com.thetradedesk.base.thirdparty:picocli`**, not
`info.picocli:picocli`. Mixing both puts two copies of the `picocli.*` classes on the classpath.
Modules inside base additionally add
`compileOnly files(project(":thirdparty:picocli").file("src/main/resources/.../picocli.jar"))` — that
form is a same-repo project-path trick and is not what downstream should copy; the published
`thirdparty:picocli` artifact already carries the classes.

If you see "cannot find symbol `picocli.CommandLine`" or duplicate-class errors, this is why.

## Entrypoint: `MainUtil`

```scala
// com.thetradedesk.base.picocli.main.MainUtil
def main(mainCommandClass: Class[_], args: Array[String]): Unit
def main(mainCommandClasses: Array[Class[_]], args: Array[String]): Unit   // registers each as a subcommand
```

```scala
object MyApp {
  def main(args: Array[String]): Unit = MainUtil.main(classOf[MyAppCommand], args)
}
```

What it does for you:

- Sets the **JVM default timezone to UTC** before anything else. Base code assumes UTC everywhere.
- Installs `ExecutionExceptionHandler`: on an uncaught exception it prints the stack trace, the
  message, and the usage help to stderr, and returns the command's `exitCodeOnExecutionException`.
- `setInterpolateVariables(true)` — this is what makes `defaultValue = "${env:TTD__...}"` resolve.
- `setUsageHelpAutoWidth(true)`, `setAtFileCommentChar(null)`.
- Calls `System.exit(exitCode)` on non-zero exit; also `System.exit(0)` on success **if the AWS CLI is
  detected** (it shells out `aws --version`) — a workaround for non-daemon threads hanging EMR steps.

Your command class is a normal picocli `@Command` implementing `Callable[Integer]`/`Callable[Void]`.

## Wiring mixins into a command

Mixins are attached the standard picocli way — a field annotated `@CommandLine.Mixin`, holding an
instance you construct. Constructor arguments are **lazy factory functions** (`() => T`), so a mixin
can depend on a service another mixin builds without ordering problems at construction time:

```scala
@Command(name = "myapp")
class MyAppCommand extends Callable[Integer] {

  @CommandLine.Mixin
  val appMixin = new AppMixin(() => this)

  @CommandLine.Mixin
  val telemetryMixin = new PrometheusPullTelemetryServiceMixin[MyAppCommand]()

  @CommandLine.Mixin
  val logMixin = new Log4j2ServiceMixin(() => telemetryMixin.telemetryService)

  @CommandLine.Mixin
  val spiffeMixin = new SpiffeClientAuthenticationMixin(() => logMixin.logService)

  override def call(): Integer = {
    StartableUtil.callWithResources(
      Array[Startable](telemetryMixin, logMixin, spiffeMixin, appMixin),
      () => { /* work */ ; 0 }
    )
  }
}
```

Every mixin is a `Startable`; start them via `StartableUtil.callWithResources` (see
`references/core.md`) so they stop in reverse order even on failure. Order matters: telemetry before
logging (the log service counts log lines into it), and anything a later mixin's factory function
reads must be started first.

Mixin classes are declared `sealed`, so you instantiate them — you cannot subclass them.

**Confirm the exact shape against an existing `*Command` class in the repo you're working in** before
writing a new one; there is no example command inside base itself.

## Mixin reference

Every mixin exposes a `params` value (a `case class` snapshot of its parsed flags), plus whatever
service it builds. Flags that show `${env:TTD__X}` as their default read that environment variable
when the flag is absent.

### `mixin:app` — `AppMixin`

`new AppMixin(commandFn: () => Object)`

| Flag | Required | Default |
|---|---|---|
| `--env` | yes | — |
| `--globalEnv` | no | `dev` |
| `--initDateTime` (`yyyy-MM-dd'T'HH:mm:ss`) | no | now (UTC) |

Derives identity from the command class's name (with `com.thetradedesk.` stripped): `applicationId`,
`packageId`, `systemId`, and an `instanceId` of `yyyyMMdd'T'HHmmss.SSS-<4 hex>`. `params: AppParams`
carries all seven values. `start()` asserts `env != null`.

### `mixin:app` — `BackstageMixin`

`new BackstageMixin(appMixin: AppMixin)`

| Flag | Required |
|---|---|
| `--backstageUrl` | yes (must be a **dir** URL, trailing slash) |

"Backstage" is the convention for scratch/intermediate output. Gives you four
`Int => URI` functions taking a retention-days value:

- `systemBackstageUrlFn(d)` → `<backstageUrl>/<d>d/<env>/<systemId>/`
- `packageBackstageUrlFn(d)` → `… /<packageId>/`
- `applicationBackstageUrlFn(d)` → `… /<applicationId>/`
- `instanceBackstageUrlFn(d)` → `… /<instanceId>/`

They're `Serializable` (usable inside Spark closures). `start()` validates the URL is a dir URL.

### `mixin:log4j2` — `Log4j2ServiceMixin` / `mixin:log4j` — `Log4jServiceMixin`

`new Log4j2ServiceMixin(telemetryServiceFn: () => TelemetryService = Nop, configUrlFn: () => URI = <bundled log4j2.xml>)`

| Flag | Default |
|---|---|
| `--logLevel` (`TRACE\|DEBUG\|INFO\|WARN\|ERROR`) | none (log4j2 config decides) / `TRACE` for the log4j variant |

Exposes `logService: LogService`; `start()`/`stop()` start and stop it. Pass `configUrlFn` to point at
your own `log4j2.xml` (validated as a file URL).

### `mixin:prometheus` — `PrometheusPullTelemetryServiceMixin[T]`

`new PrometheusPullTelemetryServiceMixin[MyCommand](removeMetricPrefixFn = () => false, baseLabelsFn = () => List())`

| Flag | Default |
|---|---|
| `--prometheusPort` | `0` (bind any free port) |

`baseLabelsFn` returns `List("name=value", ...)`. Exposes `telemetryService`; falls back to
`NopTelemetryService` when the port is null.

### `mixin:prometheus` — `PrometheusPushTelemetryServiceMixin[T]`

Same constructor shape. Flag `--prometheusPushGatewayAddress <host>:<port>` (parsed by
`InetSocketAddressConverter`). Absent → `NopTelemetryService`. TTD's gateway is
`prom-push-gateway.adsrvr.org:80`.

### `mixin:otel` — `OtelPushTelemetryServiceMixin[T]`

`new OtelPushTelemetryServiceMixin[MyCommand](removeMetricPrefixFn, baseLabelsFn, instanceIdFn)`.
Flag `--otelMetricsExporterUrl`. Absent → `NopTelemetryService`.

**All three telemetry mixins take the command class as a type parameter** and derive names from it:
metric prefix `<secondToLastPackageComponent>_<lastPackageComponent>_`, and job name/id = the FQCN with
`com.thetradedesk.` stripped and the `Command` suffix removed. **The class must be named `*Command`
and live under `com.thetradedesk.*`**, or `generatePrometheusJobId` / `generateOtelJobName` throw at
construction. (The pull mixin only needs the prefix, so it's laxer.) Set
`removeMetricPrefixFn = () => true` to emit unprefixed metric names.

### `mixin:oidc` — four mixins

- `OidcMixin` — just `--oidcServiceUrl` (required) → `params: OidcParams`. No client built.
- `OidcClientAuthenticationMixin` — exposes `authTokenSupplier: AuthTokenSupplier`
  (`OidcAuthTokenSupplier`).

  | Flag | Env default |
  |---|---|
  | `--oidcClientAuthenticationServiceUrl` | — (required) |
  | `--oidcClientAuthenticationClientId` | `TTD__OIDC_CLIENT_AUTHENTICATION_CLIENT_ID` |
  | `--oidcClientAuthenticationClientSecret` | `TTD__OIDC_CLIENT_AUTHENTICATION_CLIENT_SECRET` |
  | `--oidcClientAuthenticationUser` | `TTD__OIDC_CLIENT_AUTHENTICATION_USER` |
  | `--oidcClientAuthenticationPass` | `TTD__OIDC_CLIENT_AUTHENTICATION_PASS` |

- `OidcServerVerificationMixin` — inbound-token config only (build the verifier yourself from
  `params`; see `references/auth.md`).

  | Flag | Default |
  |---|---|
  | `--oidcServerVerificationIssuerUrl` / `--oidcServerVerificationIssuerUrls` (repeatable, comma-split) | none |
  | `--oidcServerVerificationVerifyToken` | `true` |
  | `--oidcServerVerificationEnforceToken` | `true` |

  `OidcServerVerificationParams` has a companion `apply` overload taking a single `URI` for
  backward compatibility.

### `mixin:spiffe` — `SpiffeClientAuthenticationMixin`

`new SpiffeClientAuthenticationMixin(logServiceFactory: () => LogService)` → `authTokenSupplier`.

| Flag | Required | Default |
|---|---|---|
| `--spiffeClientAuthenticationAudience` | yes | — |
| `--spiffeClientAuthenticationUrl` | no | `unix:/run/spire/spire-agent.sock` |

### `mixin:dbxtkxchg` — `DatabricksTokenExchangeClientAuthenticationMixin`

`new DatabricksTokenExchangeClientAuthenticationMixin(logServiceFactory, subjectAuthTokenSupplierFactory)`
→ `authTokenSupplier` (an `OidcTokenExchangeAuthTokenSupplier` with `debugLogAuthTokens = true`).
Feed it the SPIFFE mixin's supplier as the subject.

| Flag | Required |
|---|---|
| `--databricksTokenExchangeClientAuthenticationUrl` | yes |
| `--databricksTokenExchangeClientAuthenticationClientId` | yes |
| `--databricksTokenExchangeClientAuthenticationScope` | no |

### `mixin:dbxllm` — `DatabricksLlmMixin`

`new DatabricksLlmMixin(telemetryServiceFactory, logServiceFactory, workspaceAccessTokenSupplierFactory)`
→ `llm: Llm`. Feed it the dbxtkxchg mixin's `authTokenSupplier`.

| Flag | Required |
|---|---|
| `--databricksLlmUrl` | yes |
| `--databricksLlmServingEndpointName` | yes |

The full chain is: `SpiffeClientAuthenticationMixin` → `DatabricksTokenExchangeClientAuthenticationMixin`
→ `DatabricksLlmMixin`. See `references/llm.md` for the resulting API.

### `mixin:db` — `DbMixin` / `mixin:provdb` — `ProvDbMixin`

`new DbMixin(maxPoolSize: Int = 50)` / `new ProvDbMixin(maxPoolSizeFn: () => Int = () => 50)`.
Both expose `dataSource: DataSource` (HikariCP, `initializationFailTimeout = -1` so startup doesn't
block on an unreachable DB) and `params`.

| `DbMixin` flag | Env default | | `ProvDbMixin` flag | Env default |
|---|---|---|---|---|
| `--dbUrl` | `TTD__DB_URL` | | `--provDbUrl` | `TTD__PROV_DB_URL` |
| `--dbUser` | `TTD__DB_USER` | | `--provDbUser` | `TTD__PROV_DB_USER` |
| `--dbPass` | `TTD__DB_PASS` | | `--provDbPass` | `TTD__PROV_DB_PASS` |

Note `ProvDbMixin` currently `println`s the url/user/pass when building the data source.

### `mixin:grpc` — `GrpcServerMixin`

`--grpcServerPort`, default `0`. Config only (`params.grpcServerPort`) — it does not start a server.

### `mixin:scheduler` — `SchedulerMixin`

`new SchedulerMixin(telemetryServiceFn = Nop, logServiceFn = Nop)` → `scheduler: ScheduledExecutorService`.

A single-threaded scheduler wrapped so every task is instrumented: counter `scheduled_task_count`
labeled `status` = `Succeeded`/`Failed`, and failures are logged at ERROR. **A thrown task is not
rescheduled** (standard `ScheduledExecutorService` semantics) — catch inside your task if it must keep
running. `stop()` shuts down and waits for termination. Declares one hidden dummy option because
picocli requires a mixin to contribute at least one.

## `picocli:core`

- `InetSocketAddressConverter` — an `ITypeConverter[InetSocketAddress]` parsing `host:port` (returns
  `null` for blank). Use it for your own address options.
- `MixinReuseModelTransformer` — lets you attach the **same mixin twice** without option-name
  collisions. Registered as `@Command(name = "<prefix>", modelTransformer = classOf[MixinReuseModelTransformer])`
  on a nested command spec; every option inside is then rewritten:
  - `--dbUrl` → `--<prefix>DbUrl` (prefix prepended, first letter of the original name upper-cased)
  - `${env:TTD__DB_URL}` → `${env:TTD__<PREFIX>_DB_URL}` (the `TTD__`/`TTD_` prefix is preserved and
    the new segment inserted after it; `<PREFIX>` is the prefix camel-case-split and upper-cased)

  So two `DbMixin`s under prefixes `source` and `target` give `--sourceDbUrl` /
  `TTD__SOURCE_DB_URL` and `--targetDbUrl` / `TTD__TARGET_DB_URL`. This rewriting is invisible from
  the mixin source — if a flag or env var you expected isn't recognized, check whether the mixin is
  being reused under a prefix.
