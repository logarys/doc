# Contribute to Logarys

Start with [the documentation repository](https://github.com/logarys/doc) for this website or choose a service in [the Logarys repositories](https://github.com/logarys?tab=repositories). Create a branch, make a focused change and open a pull request with reproduction steps and test results.

## Preview a documentation change

Run in the root of `logarys/doc`. The preview listens at [http://localhost:8000](http://localhost:8000) by default.

```bash
docker compose up -d
docker compose run --rm docs build --strict --clean
```

Check navigation, links and code blocks on the affected pages. Stop the preview with `docker compose down`. The [application Compose file](install/compose.yaml) is separate. Its contents are included in the installation guide when MkDocs builds the site.

## Test a change across services

The [integration suite](https://github.com/logarys/doc/tree/main/integration) requires Bash, Git, Docker with Compose, Python 3, Node.js 24 with npm, curl and OpenSSL. Use a disposable Linux environment with permission to install Playwright's browser dependencies. Keep local ports 18300, 18301, 18302, 18322 and 18380 available.

```bash
LOGARYS_RESULTS_DIR="$PWD/../logarys-results" integration/run.sh
```

The runner checks out the four [pinned revisions](install/docker-compose.md#which-versions-are-used) by default. To test a branch that exists in all four, set `LOGARYS_REF`. To test a single revision, set `LOGARYS_OVERRIDE_REPO` to the repository name, such as `ui`, and `LOGARYS_OVERRIDE_SHA` to its commit.

The suite starts isolated MongoDB and JetStream services, tests permissions, pipeline creation, ingestion, search, storage recovery and browser behavior, then removes its temporary Compose volumes. Save the result files outside the checkout. The [installation guide](install/docker-compose.md) pins application revisions separately. Retest its procedure when those revisions change.

## Before opening a pull request

- Document affected settings, permissions, defaults and version differences.
- Use reproducible requests and show the expected response or verification step.
- Run the relevant tests and the strict documentation build. Include any checks you could not run.
- Review the diff for credentials, private URLs and identifying data.

Use a short commit message such as `docs: explain pipeline token scopes`. See the [editorial guide](https://github.com/logarys/doc/blob/main/CONTRIBUTE.md) for more examples.
