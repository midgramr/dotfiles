# `auth` — outbound tokens (`AuthTokenSupplier`) and inbound verification (`AuthTokenVerifier`)

Two independent halves. **Client** = "get me a bearer token to call something".
**Server** = "verify the bearer token someone sent me".

```gradle
// client
implementation "com.thetradedesk.base.auth.client:api:${ttdBaseVersion}"
implementation "com.thetradedesk.base.auth.client.impl:oidc:${ttdBaseVersion}"     // and/or spiffe
// server
implementation "com.thetradedesk.base.auth.server:api:${ttdBaseVersion}"
implementation "com.thetradedesk.base.auth.server.impl:jwt:${ttdBaseVersion}"
```

**Package names don't mirror the coordinates.** The client api lives in
`com.thetradedesk.base.auth.api` (no `.client`) and its impls in
`com.thetradedesk.base.auth.impl.{oidc,spiffe}`. Server side does match:
`com.thetradedesk.base.auth.server.api` / `...server.impl.jwt`.

Most apps get these via picocli mixins rather than constructing them — see `references/picocli.md`.

## Client: `AuthTokenSupplier`

```java
public interface AuthTokenSupplier extends Startable, Supplier<String> {}
```

That's it — `start()`, `stop()`, `get()`. `get()` returns a currently-valid access token, refreshing
transparently. It is safe to call per request; don't cache the string yourself, and don't hold it
across a refresh boundary.

It is a `Supplier<String>`, which is exactly what `DatabricksLlm.workspaceAccessTokenSupplier` and
`WebApiSlack.botTokenSupplier` want — pass the supplier itself, not `supplier.get()`.

### `OidcAuthTokenSupplier` — resource-owner password grant

```java
AuthTokenSupplier s = OidcAuthTokenSupplier.builder()
    .logService(logService)      // optional, defaults to NopLogService
    .serviceUrl(URI.create("https://oidc.example/realms/ttd"))
    .clientId(clientId)
    .clientSecret(clientSecret)
    .user(user)
    .pass(pass)
    .build();
```

Token endpoint is derived as `<serviceUrl>/protocol/openid-connect/token` (Keycloak layout). Uses a
`ResourceOwnerPasswordGrant` with scope `roles`. Refreshes when within a hard-coded **5-minute** grace
window of expiry; also schedules background refresh from `start()`. Expiry is read from the JWT's own
`iat`/`exp`. Failures throw `RuntimeException("Failed to get access token.")`.

### `OidcTokenExchangeAuthTokenSupplier` — RFC 8693 token exchange

Trades a token you already have (typically a SPIFFE JWT-SVID) for a token in another trust domain.
This is how base authenticates to Databricks.

```java
AuthTokenSupplier s = OidcTokenExchangeAuthTokenSupplier.builder()
    .logService(logService)                     // optional
    .tokenEndpoint(uri)                         // REQUIRED
    .subjectTokenSupplier(spiffeSupplier)       // REQUIRED — a Supplier<String>, e.g. another AuthTokenSupplier
    .clientId(clientId)
    .scope(scope)
    .grantType(...)                             // default "urn:ietf:params:oauth:grant-type:token-exchange"
    .subjectTokenType(...)                      // default "urn:ietf:params:oauth:token-type:jwt"
    .requestedTokenType(...)                    // optional
    .additionalFormParams(map)                  // optional extra POST form fields
    .refreshSkew(Duration)                      // default 60s before expiry
    .connectTimeout(Duration)                   // default 15s
    .requestTimeout(Duration)                   // default 30s
    .warmupOnStart(true)                        // default false — true fetches a token during start()
    .debugLogAuthTokens(false)                  // default false; true logs token lifetime info
    .build();
```

Missing `tokenEndpoint` or `subjectTokenSupplier` throws `IllegalArgumentException` at `.build()`.
Blank strings are normalized to null. Caching is lazy and synchronized; `stop()` just clears the
cached token.

### `SpiffeJwtAuthTokenSupplier` — SPIFFE JWT-SVID

```java
AuthTokenSupplier s = SpiffeJwtAuthTokenSupplier.builder()
    .logService(logService)                                    // optional
    .audience("spiffe://ttd/some-service")                     // REQUIRED, non-blank
    .spiffeSocketPath("unix:/run/spire/spire-agent.sock")       // default used by the picocli mixin
    .initTimeout(Duration.ofSeconds(10))                       // default 10s
    .build();
```

Fetches a JWT-SVID for `audience` from the local SPIRE agent's Workload API over the unix socket —
so identity comes from the workload's placement, with no secrets in config. `start()` initializes the
JWT source (lazily re-initialized on demand if not started). Blank `audience` throws
`IllegalArgumentException`.

## Server: `AuthTokenVerifier`

```java
public interface AuthTokenVerifier {
    /** Verifies the provided token and returns decoded claims. */
    Map<String, Object> verifyAndDecode(String token);
}
```

Returns the claim map on success; **throws** on failure. There is no boolean-returning variant.

Two impls in `impl:jwt`, both Nimbus/Spring-Security-JWT based:

```java
// try each configured issuer in order; rethrows the last failure if none accept
AuthTokenVerifier v = OidcJwtAuthTokenVerifier.builder()
    .oidcIssuerUrls(listOfIssuerUris)
    .verifyOidcToken(true)
    .build();

// route by the token's own "iss" claim — faster and gives clearer errors with many issuers
AuthTokenVerifier v = OidcJwtAuthTokenRoutingVerifier.builder()
    .verifiersByIssuer(mapOfIssuerStringToVerifier)
    .build();
```

`OidcJwtAuthTokenVerifier` builds one internal verifier per issuer URL (silently skipping issuers it
can't initialize) and tries them in insertion order; with no issuers configured `verifyAndDecode`
throws `IllegalStateException("No JWT verifiers configured.")`.

`OidcJwtAuthTokenRoutingVerifier` extracts `iss` from the token and looks it up; an unknown issuer
throws `IllegalArgumentException` naming the configured issuers.

The remaining classes in `impl:jwt` — `CustomJwkSet`, `CustomJwtDecoders`, `CustomJwtProcessor`,
`NimbusJwtDecoderBuilder` — are internal plumbing for JWKS fetching and decoder construction. Don't
call them directly.

Wire the issuer list and the verify/enforce flags from `OidcServerVerificationMixin` — see
`references/picocli.md`.
