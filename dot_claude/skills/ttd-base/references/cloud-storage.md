# `cloud:storage` — `ObjectStorageClient` (S3 + Azure Blob)

```gradle
implementation "com.thetradedesk.base.cloud.storage:api:${ttdBaseVersion}"
implementation "com.thetradedesk.base.cloud.storage.impl:auto:${ttdBaseVersion}"   // or awss3 / azbs
```

Packages: `com.thetradedesk.base.cloud.storage.api`, `...impl.{core,awss3,azbs,auto}`.

One async API over both clouds, with retry, range reads, and four payload shapes (byte array,
`ByteBuffer`, file `Path`, `InputStream`) for each direction.

## Picking an impl

| Class (module) | Use when |
|---|---|
| `AutoObjectStorageClient` (`impl:auto`) | Default. Routes per-call by URL scheme. Depends on both clouds. |
| `AwsS3ObjectStorageClient` (`impl:awss3`) | S3 only, and you want to avoid the Azure SDK. |
| `AzBsObjectStorageClient` (`impl:azbs`) | Azure Blob only. |
| `impl:core` | Only if writing a new backend — provides `AbstractObjectStorageClient` and `NoSuchKeyException`. |

`AutoObjectStorageClient` routing (exact prefix match on the URL string):

- `s3://`, `s3a://` → AWS
- `https://`, `abfs://` → Azure
- anything else → `RuntimeException("Could not determine cloud provider for URI : ...")`

Note `https://` maps to **Azure**, not to a generic HTTP fetch.

```java
ObjectStorageClient storage = AutoObjectStorageClient.builder()
    .assumedRoleArn(roleArn)     // optional; forwarded to the AWS client only
    .build();
```

No `start()`/`stop()` — these are not `Startable`. Underlying SDK clients are created lazily on first
use and cached.

## Method list

Every method takes a nested `XxxRequest` and returns `CompletableFuture<XxxReply>`:

```java
CompletableFuture<CheckObjectReply>              checkObject(CheckObjectRequest);
CompletableFuture<ListObjectAttributesReply>     listObjectAttributes(ListObjectAttributesRequest);
CompletableFuture<ListObjectCommonPrefixesReply> listObjectCommonPrefixes(ListObjectCommonPrefixesRequest);
CompletableFuture<GetObjectIntoArrayReply>       getObjectIntoArray(GetObjectIntoArrayRequest);
CompletableFuture<GetObjectAsArrayReply>         getObjectAsArray(GetObjectAsArrayRequest);
CompletableFuture<GetObjectIntoBufferReply>      getObjectIntoBuffer(GetObjectIntoBufferRequest);
CompletableFuture<GetObjectAsBufferReply>        getObjectAsBuffer(GetObjectAsBufferRequest);
CompletableFuture<GetObjectIntoFileReply>        getObjectIntoFile(GetObjectIntoFileRequest);
CompletableFuture<GetObjectAsStreamReply>        getObjectAsStream(GetObjectAsStreamRequest);
CompletableFuture<PutObjectFromArrayReply>       putObjectFromArray(PutObjectFromArrayRequest);
CompletableFuture<PutObjectFromBufferReply>      putObjectFromBuffer(PutObjectFromBufferRequest);
CompletableFuture<PutObjectFromFileReply>        putObjectFromFile(PutObjectFromFileRequest);
CompletableFuture<PutObjectFromStreamReply>      putObjectFromStream(PutObjectFromStreamRequest);
CompletableFuture<DeleteObjectReply>             deleteObject(DeleteObjectRequest);
```

`...Into...` means *you* supply the destination (array / buffer / path) and the reply carries only
stats. `...As...` means the client allocates and the reply carries the payload.

## Shared request/reply pieces

```java
final class CallArgs {                          // optional on every request
    Duration minDelayBetweenRetries;            // default 100ms
    Duration maxDelayBetweenRetries;            // default 500ms
    Callable<Void> retryAccumulator;            // invoked on each retry — hook for your own counter
    String logInfo;                             // free-form string included in log/error context
}

final class CallStats {                         // on most replies
    Duration successDuration;                   // time of the successful attempt
    Duration duration;                          // total wall time including retries
    Integer tryCount;
}

final class ObjectAttributes {
    URI url; Instant lastModifiedAt; Long length; String entityTag;
}
```

Omitting `callArgs` uses the defaults above. Retries are **built in** to
`AbstractObjectStorageClient` — do not wrap these calls in your own retry loop for transport errors.

## Common requests

```java
// exists + metadata
CheckObjectReply r = storage.checkObject(
    CheckObjectRequest.builder().url(fileUrl).build()).join();
if (r.getExists()) { long len = r.getObjectAttributes().getLength(); }

// read whole object
byte[] bytes = storage.getObjectAsArray(
    GetObjectAsArrayRequest.builder().url(fileUrl).build()).join().getArray();

// ranged read — offset/length are Integer, so single reads are capped at ~2GB
GetObjectAsBufferRequest.builder().url(fileUrl).offset(1024).length(4096).build();

// write
storage.putObjectFromFile(
    PutObjectFromFileRequest.builder().url(fileUrl).path(localPath).build()).join();

// conditional delete
DeleteObjectRequest.builder().url(fileUrl)
    .ifAnyEntityTagMatches(Arrays.asList(etag)).build();
```

Listing:

```java
// objects under a prefix, with optional lexicographic window
ListObjectAttributesRequest.builder()
    .url(dirUrl)              // must be a dir URL (trailing slash) — see UrlUtil in references/core.md
    .beginUrl(u)              // inclusive lower bound   (also: beginAfterUrl = exclusive)
    .endBeforeUrl(u)          // exclusive upper bound   (also: endUrl = inclusive)
    .maxCount(1000)
    .build();

// "subdirectories" — common prefixes
ListObjectCommonPrefixesRequest.builder().url(dirUrl).recursive(false).maxCount(1000).build();
```

URLs are `java.net.URI`. Build them with `UrlUtil.resolveDirUrl` / `resolveFileUrl` — the dir/file
trailing-slash distinction matters here.

## Errors

- `NoSuchKeyException` (`...impl.core`) — the object doesn't exist, thrown from get and delete paths.
  `checkObject` does **not** throw it; it returns `exists=false`.
- Everything else surfaces as the underlying SDK exception. All of it arrives wrapped in
  `CompletionException` if you use `.join()` — unwrap via `getCause()`.

## Credentials

**AWS** (`AwsS3ObjectStorageClient`): with `assumedRoleArn` set, it builds an
`StsAssumeRoleCredentialsProvider` chain (role session name = the client class name) ahead of the
default chain; without it, the plain AWS default provider chain applies. Client is an async
Netty-based `S3AsyncClient`.

**Azure** (`AzBsObjectStorageClient`): per storage account, it first tries to read
`/home/hadoop/.ttd/app/AZURE_CLIENT_ID`, `AZURE_SECRET`, `AZURE_TENANT_ID` and use a
`ClientSecretCredential`; if those files are missing it falls back to `DefaultAzureCredential`. The
account endpoint is derived as `https://<account>.blob.core.windows.net`. That file-based path is an
EMR-cluster convention — locally you'll get the `DefaultAzureCredential` fallback, so make sure your
usual Azure env/CLI login is in place.
