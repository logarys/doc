# How Logarys processes logs

![Applications send events through the Ingestor and JetStream to Storage Manager. Console Manager queries MongoDB and manages configuration.](assets/architecture.svg)

## Write an event

1. A producer posts to `/ingest/{source}`. The Ingestor selects a pipeline by its **source**, checks the producer credential and normalizes and redacts each line. Send an [idempotency key](../pipelines/configuration.md#event-identity-and-retries) so a producer can safely retry the same event.
2. The Ingestor publishes the normalized record to the pipeline's subject. The subject must match the stream configuration, for example `logs.demo-api.normalized` matches `logs.>`.
3. A successful response means JetStream acknowledged the publication. Storage Manager consumes messages in batches, checks event identity and writes to MongoDB before acknowledging delivery. Allow for this delay when checking [your first log](../install/first-log.md).

## Change a pipeline

An administrator can use the [web console](../pipelines/ui-access.md) or send requests to Console Manager, which writes the pipeline to MongoDB. The [Ingestor management API](../pipelines/overview.md) sends changes to Storage Manager when remote configuration is enabled.

Each Ingestor periodically fetches the pipeline list from Storage Manager. The default interval is 30 seconds. The installation examples set it to five seconds. The Ingestor also maintains local files, so give each replica a writable configuration directory. Read the [synchronization rules](../pipelines/configuration.md#configuration-loading-model) before editing or restoring these files.

## Find a stored record

The browser calls Console Manager at `PUBLIC_CONSOLE_API_URL`. Console Manager authenticates the user, interprets text or [RSQL](../query/rsql.md) filters and reads MongoDB directly. [Search and reports](../query/console.md) cover the same eligible partitions and apply each user’s pipeline assignments. Check the event time range when searching for a delayed record.

In the [Analytics preview](../query/analytics.md), Console Manager counts all matching events across those partitions. The browser draws both charts from the same response. By contrast, [column filters](../query/console.md#filter-columns-on-the-current-page) run in the browser on one page of search results.

## Check the system

- [Service configuration](containers.md) lists the settings and credentials each component uses.
- [Storage and monitoring](../maintenance/best-practices.md) explains how to check the consumer, collections and retention.
- [User management](../security/user-management.md) describes the difference between user sessions and service credentials.
