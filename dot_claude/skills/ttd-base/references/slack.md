# `slack` — `Slack` / `WebApiSlack`

```gradle
implementation "com.thetradedesk.base.slack:api:${ttdBaseVersion}"
implementation "com.thetradedesk.base.slack.impl:webApiSlack:${ttdBaseVersion}"
```

- `slack:api` → `com.thetradedesk.base.slack.api` → `Slack`, nested request/reply classes, `SlackException`.
- `slack:impl:webApiSlack` → `com.thetradedesk.base.slack.impl.webApiSlack` → `WebApiSlack` (the only impl).

A thin, dependency-light Slack Web API client (`HttpURLConnection` + Jackson). No Slack Java SDK, no
Socket Mode, no event/webhook receiving — **outbound calls and history reads only**.

## Terminology

Slack identifies a message by its timestamp string (`ts`, e.g. `"1717171717.123456"`). This API calls
it `messageId`, and `threadId` is the `ts` of the thread root (equal to `messageId` for a top-level
post). Wherever a Slack doc says `ts` / `thread_ts`, use `messageId` / `threadId`.

## Construction

```java
Slack slack = WebApiSlack.builder()
    .botTokenSupplier(tokenSupplier)   // REQUIRED — Supplier<String>, e.g. () -> System.getenv("SLACK_BOT_TOKEN")
    .logService(logService)            // optional, defaults to NopLogService
    .build();
```

Missing `botTokenSupplier` throws `IllegalArgumentException` at `.build()`. The supplier is invoked per
request, so a rotating token works. Not `Startable` — nothing to start or stop.

## Operations

```java
CompletableFuture<PostMessageReply>          postMessage(PostMessageRequest);
CompletableFuture<MessageExistsReply>        messageExists(MessageExistsRequest);
CompletableFuture<LookupUserByEmailReply>    lookupUserByEmail(LookupUserByEmailRequest);
CompletableFuture<UploadFileReply>           uploadFile(UploadFileRequest);
CompletableFuture<FetchChannelHistoryReply>  fetchChannelHistory(FetchChannelHistoryRequest);
CompletableFuture<FetchThreadRepliesReply>   fetchThreadReplies(FetchThreadRepliesRequest);
CompletableFuture<DeleteBotMessagesReply>    deleteBotMessages(DeleteBotMessagesRequest);
```

Underlying endpoints: `chat.postMessage`, `chat.delete`, `conversations.history`,
`conversations.replies`, `files.getUploadURLExternal` + `files.completeUploadExternal`,
`users.lookupByEmail`. Timeouts: connect 20s, request 30s, upload 2min.

## Request/reply shapes (verbatim fields)

```java
final class MessageRef {
    String messageId;    // the Slack ts
    String threadId;     // same as messageId for a top-level post
    String channelId;
    Instant createdAt;
}

final class PostMessageRequest   { String channelId; String text; String threadId; }  // threadId null = new top-level message
final class PostMessageReply     { MessageRef message; }

final class MessageExistsRequest { String channelId; String messageId; }
final class MessageExistsReply   { Boolean exists; }

final class LookupUserByEmailRequest { String email; }
final class LookupUserByEmailReply   { String userId; }

final class UploadFileRequest { String channelId; String filename; byte[] content; String initialComment; }
final class UploadFileReply   { MessageRef message; }

final class FetchChannelHistoryRequest { String channelId; String oldestMessageId; Integer pageSize; }
final class FetchChannelHistoryReply   { List<Map<String, Object>> messages; }

final class FetchThreadRepliesRequest  { String channelId; String parentMessageId; Integer pageSize; }
final class FetchThreadRepliesReply    { List<Map<String, Object>> messages; }

final class DeleteBotMessagesRequest { String channelId; String botId; String userId; Set<String> protectedMessageIds; }
final class DeleteBotMessagesReply   { Integer deletedCount; }
```

Note the history/replies replies are **untyped** `List<Map<String, Object>>` — raw Slack message JSON.
Read fields by their Slack names (`"text"`, `"user"`, `"ts"`, `"thread_ts"`, `"bot_id"`, …). `pageSize`
null or ≤ 0 becomes **200**.

## Typical use

```java
// post, then reply in-thread
MessageRef root = slack.postMessage(Slack.PostMessageRequest.builder()
    .channelId("C0123").text("Run started.").build()).join().getMessage();

slack.postMessage(Slack.PostMessageRequest.builder()
    .channelId("C0123").threadId(root.getThreadId()).text("Run finished.").build()).join();

// attach a file
slack.uploadFile(Slack.UploadFileRequest.builder()
    .channelId("C0123").filename("report.csv").content(bytes)
    .initialComment("Nightly report").build()).join();

// resolve a user, e.g. to @-mention them
String userId = slack.lookupUserByEmail(Slack.LookupUserByEmailRequest.builder()
    .email("someone@thetradedesk.com").build()).join().getUserId();

// incremental history read: pass the last messageId you already have
List<Map<String, Object>> newer = slack.fetchChannelHistory(
    Slack.FetchChannelHistoryRequest.builder()
        .channelId("C0123").oldestMessageId(lastSeenMessageId).build()).join().getMessages();
```

`deleteBotMessages` is a **cleanup/destructive** operation: it scans the channel (and threads) and
deletes messages matching **both** `botId` *and* `userId`, skipping anything in `protectedMessageIds`
(matched against a message's own id *or* its thread id, so protecting a thread root protects its
replies). All three of `channelId`, `botId`, `userId` are required or it throws. Confirm with the user
before calling it against a real channel.

## Errors

```java
public class SlackException extends RuntimeException {
    public SlackException(String message, boolean retriable, Throwable cause);
    public boolean isRetriable();
}
```

`isRetriable()` is true for Slack errors `rate_limited`, `timeout`, `service_unavailable` — everything
else (`channel_not_found`, `not_in_channel`, `invalid_auth`, …) is non-retriable. Unlike
`DatabricksLlm`, **`WebApiSlack` does not retry internally** — if you need retries, write the loop and
gate it on `isRetriable()`.

With `.join()`, the `SlackException` arrives wrapped in `CompletionException`; unwrap via
`getCause()`.
