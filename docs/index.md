---
title: Home
hide:
  - toc
  - navigation
---

<div class="logarys-hero">
  <div class="logarys-hero__content">
    <span class="logarys-kicker">Logarys</span>
    <h1><span>Collect and search logs.</span></h1>
    <p>Send logs over HTTP, normalize them with a pipeline and search the results in MongoDB using the web console or API.</p>
    <div class="logarys-actions">
      <a class="logarys-button primary" href="install/docker-compose/">Start with Docker Compose</a>
      <a class="logarys-button" href="install/first-log/">Send your first log</a>
    </div>
  </div>
  <div class="logarys-hero__visual" aria-hidden="true">
    <div class="logarys-hero__orbit"></div>
    <img class="logarys-hero__logo" src="assets/logo.svg" alt="" />
  </div>
</div>

<div class="logarys-section-intro">
  <div>
    <span class="logarys-pill">How it works</span>
    <h2>From a log line to a search result</h2>
  </div>
  <p>The Ingestor accepts events while Storage Manager writes them in batches. The console lets you search stored events and manage the pipelines that process new ones.</p>
</div>

<div class="logarys-grid">
  <div class="logarys-card">
    <span class="logarys-card__index">01</span>
    <h3>Send events</h3>
    <p>Use raw text, a regular expression, JSON or a Loki push payload.</p>
  </div>
  <div class="logarys-card">
    <span class="logarys-card__index">02</span>
    <h3>Define a pipeline</h3>
    <p>Choose a source, parser, authentication method and JetStream subject.</p>
  </div>
  <div class="logarys-card">
    <span class="logarys-card__index">03</span>
    <h3>Investigate errors</h3>
    <p>Search by message, pipeline or time range. Combine conditions with RSQL.</p>
  </div>
  <div class="logarys-card">
    <span class="logarys-card__index">04</span>
    <h3>Manage access</h3>
    <p>Create users, assign administrator privileges and disable accounts.</p>
  </div>
</div>

## From event to searchable record

<div class="logarys-flow" aria-label="Log processing flow">
  <div class="logarys-flow__item"><strong>Applications</strong><span>Emit events</span></div>
  <div class="logarys-flow__item"><strong>Ingestor</strong><span>Parse and normalize</span></div>
  <div class="logarys-flow__item"><strong>JetStream</strong><span>Buffer events</span></div>
  <div class="logarys-flow__item"><strong>Storage Manager</strong><span>Write to MongoDB</span></div>
  <div class="logarys-flow__item"><strong>Console</strong><span>Search logs</span></div>
</div>

## Choose your path

<div class="logarys-paths">
  <a class="logarys-path" href="install/docker-compose/">
    <small>Deploy</small>
    <strong>Install on one server</strong>
    <span>Launch a complete stack with Docker Compose for evaluation or smaller installations.</span>
  </a>
  <a class="logarys-path" href="install/kubernetes/">
    <small>Scale</small>
    <strong>Deploy on Kubernetes</strong>
    <span>Connect four application services to MongoDB and NATS JetStream.</span>
  </a>
  <a class="logarys-path" href="pipelines/configuration/">
    <small>Configure</small>
    <strong>Define a pipeline</strong>
    <span>See parser settings, authentication options and example payloads.</span>
  </a>
</div>

## Working with an existing installation

- [Upgrade an existing installation](maintenance/upgrade.md)
- [Set up user accounts and check permissions](security/user-management.md)
- [Search logs and read reports](query/console.md) or [look up RSQL operators](query/rsql.md)
- Try the [column and context filters](query/console.md#filter-columns-on-the-current-page) and [Analytics with saved profiles](query/analytics.md) in the preview builds
- [Check ingestion, indexes and retention](maintenance/best-practices.md)
- [Compare the application versions used in this guide](install/docker-compose.md#which-versions-are-used)

<div class="logarys-link-panel">
  <p><strong>How do the services communicate?</strong> Trace a log from its HTTP request to MongoDB and see how pipeline changes reach each Ingestor.</p>
  <a class="logarys-button" href="architecture/overview/">Explore the architecture</a>
</div>
