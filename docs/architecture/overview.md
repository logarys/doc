# How Logarys processes logs

![Applications send events through the Ingestor and JetStream to Storage Manager. Console Manager queries MongoDB and manages configuration.](assets/architecture.svg)

## Write an event

1. A producer posts to `/ingest/{source}`. The Ingestor selects a pipeline by its **source**, checks the producer credential and normalizes each line.
2. The Ingestor publishes the normalized record to the pipeline's subject. The subject must match the stream configuration, for example `logs.demo-api.normalized` matches `logs.>`.
3. A successful response means JetStream acknowledged the publication. Storage Manager consumes messages in batches and writes them to MongoDB. Allow for this delay when checking [your first log](../install/first-log.md).

## Change a pipeline

An administrator can use the [web console](../pipelines/ui-access.md) or send requests to Console Manager, which writes the pipeline to MongoDB. The [Ingestor management API](../pipelines/overview.md) sends changes to Storage Manager when remote configuration is enabled.

Each Ingestor periodically fetches the pipeline list from Storage Manager. The default interval is 30 seconds. The installation examples set it to five seconds. The Ingestor also maintains local files, so give each replica a writable configuration directory. Read the [synchronization rules](../pipelines/configuration.md#configuration-loading-model) before editing or restoring these files.

## Find a stored record

The browser calls Console Manager at `PUBLIC_CONSOLE_API_URL`. Console Manager authenticates the user, interprets text or [RSQL](../query/rsql.md) filters and reads MongoDB directly. Search and dashboard reports cover different collections. See [Search and reports](../query/console.md) if a record appears in the log table but is missing from a chart.

## Check the system

- [Service configuration](containers.md) lists the settings and credentials each component uses.
- [Storage and monitoring](../maintenance/best-practices.md) explains how to check the consumer, collections and retention.
- [User management](../security/user-management.md) describes the difference between user sessions and service credentials.
