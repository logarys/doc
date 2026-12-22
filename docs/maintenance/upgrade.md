# Upgrade an existing installation

Use Storage Manager 0.3.2 with Ingestor 0.4.1, Console Manager 0.5.1 and UI 0.9.6. Build the [matching commits or use the published images](../install/docker-compose.md#which-versions-are-used). Pin all four image digests together. A moving tag can select an incompatible API or UI.

The [Analytics preview](../install/docker-compose.md#try-the-console-preview) pairs newer UI and Console Manager commits. Test both together in an isolated environment. The stable images above support the error reports API but do not include interactive Analytics.

!!! note "Upgrading only Storage Manager from 0.3.1"
    [Storage Manager 0.3.2](https://github.com/logarys/logarys-storage-manager/releases/tag/0.3.2) fixes HTTP 400 errors when updating, disabling or enabling a pipeline created in Console Manager. This patch needs no additional database migration. In a test environment, create a pipeline in the console, update its runtime settings through Storage Manager, then disable and re-enable it. Check that the console still shows its original name and that the original ingestion token still works.

## Prepare a restore point

1. Rehearse on an isolated copy. Record image digests, environment settings, the Storage Manager configuration, stream limits, durable consumer name, acknowledgement position and current backlog.
2. Before cutover, pause producers. Let workers drain outstanding messages and acknowledgements. A missing consumer observation is unknown. Keep producers paused if you cannot account for remaining deliveries.
3. Back up MongoDB, the stream and consumer state, pipeline definitions and required secrets at a consistent point. Test restoration. Include the collection registry and any existing route and rejection records.
4. Review existing pipeline IDs, users and access grants. Audit old records for incorrect pipeline IDs before granting readers access. Check partitions for duplicate `eventId` values or conflicting indexes. Resolve inconsistencies on the restored copy before changing production.
5. Check available disk space for new indexes, the event route table, rejection records and queue growth. Review the [retention preview](best-practices.md#preview-the-next-purge) before enabling the scheduler. Older failed purges can now run again.

## Prepare the configuration

| Area | Required change |
|---|---|
| Accounts | Set the same randomly generated `JWT_SECRET` of at least 32 bytes on every Console Manager replica. Set `JWT_EXPIRES_IN_SECONDS` to 1–86,400, default 3,600. Older tokens lack a session ID. Plan for everyone to sign in again. |
| Administrator | For an existing database set `ADMIN_INIT_ENABLED=false` and remove `ADMIN_EMAIL` and `ADMIN_PASSWORD`. [Initialization](../security/user-management.md#create-the-first-admin) runs once and cannot reset a password. Verify a working administrator before cutover. |
| Readers | Assign `pipelineIds` in [Users](../security/user-management.md#permission-matrix). An empty or missing list grants a regular account no logs or report data. Avoid reusing IDs when replacing a pipeline. |
| Producers | Set an explicit `security.mode` on every pipeline. Prefer `header` with a separate nonblank secret for each source. Update clients to send `x-token` and a stable [idempotency key](../pipelines/configuration.md#event-identity-and-retries). |
| Mirrors | Give each Ingestor replica its own private, writable `/conf` and `/conf/pipelines.d`. The image runs as UID 1000. Check existing volume ownership before rollout. Leave `PIPELINE_IMPORT_LOCAL_ON_EMPTY` disabled. Keep the refresh interval positive and below the cache age limit. |
| Storage | Check `GET /storage/config`. New databases default to majority writes. A previous explicit setting survives. To opt in on an existing installation, send `{"mongodb":{"writeConcern":{"w":"majority"}}}` to `PUT /storage/config` and measure latency. |
| Extensions | Replace runtime adapter installation with reviewed, locked dependencies in the Console Manager build. Remove any automation posting to `/query-adapters/install` or `/query-adapters/load`. |
| Maintenance | Configure both service URLs and tokens on Console Manager for [administrator commands](best-practices.md#administrative-commands). Remove its legacy NATS grants once all old replicas have stopped. |

## Secure the connections

The downloadable installation files are local demos. Replace their development overrides and plain connections before routing real traffic.

- **Browser.** Serve UI and API over HTTPS on the same site. For a single origin, use `PUBLIC_CONSOLE_API_URL=/api` and strip `/api` at the proxy. Otherwise set the browser-visible HTTPS API URL and list exact UI origins in `CONSOLE_UI_ORIGINS`, separated by commas without paths, wildcards or trailing slashes. Set `NODE_ENV=production` and `SESSION_COOKIE_SECURE=true` on Console Manager. Forward cookies, `X-Logarys-UI` and the authentication routes. Do not cache session responses.
- **Internal APIs.** Mount each server's certificate chain and private key read-only. Configure `LOGARYS_TLS_CERT_FILE` and `LOGARYS_TLS_KEY_FILE` together on the three APIs. Use HTTPS service names covered by their certificates in `STORAGE_MANAGER_URL` and `INGESTOR_URL`. For a private CA, set `NODE_EXTRA_CA_CERTS` on clients to the trusted PEM file before startup. Switch application probes to HTTPS and validate certificates from the calling services.
- **Service credentials.** Set `STORAGE_MANAGER_API_TOKEN` in Console Manager and Ingestor to Storage Manager's `API_TOKEN`. Set a distinct `INGESTOR_API_TOKEN` in Console Manager and Ingestor. Keep management, metrics and data services private. Only expose the required `/ingest/` paths to producers. Preserve `x-token` and `Idempotency-Key` at the proxy and redact credential headers from its logs.
- **NATS.** Require TLS and separate authenticated accounts for Ingestor and Storage Manager. Set `NATS_USER` and `NATS_PASSWORD` as a pair on each service and mount a trusted CA via `NATS_TLS_CA_FILE`. Preconfigure the stream, subjects, durable consumer and limits. Restrict publish rights to authorized ingestion services. A direct publisher can bypass pipeline authentication and redaction. Restrict consumer and optional message-read rights to Storage Manager.
- **MongoDB.** Give Console Manager and Storage Manager separate database credentials. Configure TLS in `MONGODB_URI` and set `MONGODB_TLS_CA_FILE` for a private CA on both clients. Verify hostname trust. Use a replica set to tolerate a member failure. A single MongoDB instance remains a single point of failure with majority writes.

## Cut over and verify

1. Keep old and new consumers from running concurrently during the upgrade. Preserve the existing durable consumer. Start Storage Manager first, verify `/readyz` and check the queue. Run [reindexing](best-practices.md#administrative-commands) during a low-traffic window once Console Manager is available. Verify `uniq_eventId` and `idx_normalized_time_received_id` on the expected partitions.
2. Deploy Ingestor, Console Manager and UI as a compatible set. Replace the old UI at the edge and clear stale browser assets. Check [readiness](best-practices.md#inspect-storage-manager) on each replica. Confirm configuration refresh and check sign-in, session revocation and access to assigned and unassigned pipelines with separate accounts.
3. Send a [test event](../install/first-log.md) twice with one key. Confirm a single searchable record and matching report counts. Also check a late event, the previous rotation boundary, queue drain, rejected records and write latency. Resume production in stages and monitor visibility delay under representative load.
4. Review archived records and backups for sensitive fields. [Redaction](../pipelines/configuration.md#protect-sensitive-fields) only affects new events. Rotate any credentials previously logged. Limit access to older data until its retention and remediation plan is complete.

## If verification fails

Pause traffic, preserve the current data and collect queue, rejection and maintenance status. Keep all events received since the restore point for reconciliation. Roll back the four images and configuration together on an isolated restore first. Older versions can omit access controls, ignore new event identities and accept previous tokens. Restrict access, rotate the signing secret and reconcile pending messages before reopening service. Avoid replaying an entire stream into pre-upgrade data without a duplicate check.
