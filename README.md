# Logarys documentation

This repository builds [docs.logarys.dev](https://docs.logarys.dev/) with MkDocs Material. The root Compose file starts the documentation preview.

To **run Logarys itself**, follow the [installation guide](docs/install/docker-compose.md) with the dedicated [application Compose file](docs/install/compose.yaml). Then [send and find a log](docs/install/first-log.md). For Kubernetes, use the [application guide](docs/install/kubernetes.md) and its [manifest](docs/install/applications.yaml).

To try the new [result columns](docs/query/console.md#filter-columns-on-the-current-page) and [Analytics](docs/query/analytics.md), follow the [console preview instructions](docs/install/docker-compose.md#try-the-console-preview). The [legal notice](docs/legal-notice.md) applies to the documentation website.

## Preview the website

Run from the root of this repository.

```bash
docker compose up -d
```

Open [http://localhost:8000](http://localhost:8000). MkDocs reloads edited pages automatically. Stop the preview with `docker compose down`.

## Verify documentation changes

```bash
docker compose run --rm docs build --strict --clean
```

The static site is written to `site/`. Update `mkdocs.yml` when adding a page. Keep the application Compose example in `docs/install/compose.yaml`. The guide embeds that file at build time.

For an isolated Python build, use a virtual environment and run the following from the repository root.

```bash
python3 -m pip install mkdocs==1.6.1 mkdocs-material==9.7.6
python3 -m mkdocs build --strict --clean
```

The [integration workflow](.github/workflows/integration.yml) runs `integration/run.sh` to exercise the four applications against MongoDB and JetStream. Its separate stack uses the stable installation guide's pinned revisions by default. See [Contributing](docs/contributing.md) for prerequisites and [CONTRIBUTE.md](CONTRIBUTE.md) for editorial conventions.

## Publish the website

The root `Dockerfile` builds the static site and serves it with unprivileged Nginx on port 8080. The documentation Helm chart is in `deploy/helm/logarys-documentation`. Consult the [release procedure](docs/maintenance/releases.md) before running `bin/release` or `bin/deploy`. A Git push alone does not deploy this website.

## License

Documentation is licensed under [CC BY 4.0](LICENSE). Code samples and configuration files use the [MIT license](LICENSE-CODE).
