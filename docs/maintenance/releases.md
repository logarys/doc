# Release the documentation website

These instructions are for maintainers of [logarys/doc](https://github.com/logarys/doc). To install the application, use the [Compose](../install/docker-compose.md) or [Kubernetes](../install/kubernetes.md) guide. Application images and the documentation site have separate version numbers.

## Check the live revision

```bash
curl -fsS https://docs.logarys.dev/healthz
curl -fsS https://docs.logarys.dev/version.json
```

`/healthz` returns `ok`. Compare the `version` and `revision` in `/version.json` with the documentation tag and Git commit you expect. `builtAt` is the image build time in UTC. The [GitHub workflow](https://github.com/logarys/doc/blob/main/.github/workflows/integration.yml) tests the application stack. Publishing changes to the main branch alone leaves the running website unchanged.

## Prepare a documentation release

Work from a clean checkout of the intended revision. Build the site with `docker compose run --rm docs build --strict --clean`. Check the [contribution guide](../contributing.md) for application tests.

Create a private `.env` from the repository's `.env.example` if needed. You can point `ENV_FILE` to another trusted file. Both scripts **source this file as shell code**. Review it before use, restrict its permissions and keep secrets out of Git.

| Settings | Check before running |
|---|---|
| `APP_NAME`, `PUBLIC_SITE_URL`, `DOCKERFILE`, `DOCKER_BUILD_CONTEXT`, `DOCKER_PLATFORM` | Verify the website, build context and target architecture. |
| `HARBOR_REGISTRY`, `HARBOR_PROJECT`, `HARBOR_REPOSITORY` | Confirm the destination for the documentation image. |
| `HARBOR_LOGIN`, `HARBOR_USERNAME`, `HARBOR_PASSWORD`, `HARBOR_EMAIL` | Use scoped registry credentials. Creating a pull secret also requires credentials and an email. |
| `KUBE_CONFIG`, `KUBE_CONTEXT`, `KUBE_NAMESPACE`, `HELM_RELEASE` | Verify the target cluster, namespace and documentation release. |
| `HELM_CHART`, `HELM_TIMEOUT`, `HELM_ATOMIC` | The website uses `deploy/helm/logarys-documentation`. Keep atomic upgrade enabled for rollback on Helm failure. |
| `DEPLOY_HOST`, `DEPLOY_APISIX_INGRESS_CLASS`, `DEPLOY_CERTIFICATE_ISSUER`, `DEPLOY_CERTIFICATE_ISSUER_KIND` | Verify DNS, APISIX resources and the existing issuer. The chart does not provision the issuer. |

Review the remaining `DEPLOY_*` settings in `.env.example`, particularly replica count, rollout strategy, image pull secrets and certificate checks. Confirm the APISIX Route and TLS CRDs, the ingress class and, when certificate management is enabled, the cert-manager Certificate CRD and issuer readiness.

## Preview and publish

Fetch tags, then preview the next documentation patch. The dry run uses **local** tags. It checks the configuration and working tree, and prints planned actions without pushing an image or deploying.

```bash
git fetch --tags origin
bin/release --patch --dry-run
```

The script selects the highest stable `x.y.z` or `vx.y.z` Git tag, ignoring prereleases. The initial version is `0.1.0`. Choose exactly one increment, `--patch`, `--minor` or `--major`. To publish an approved patch, run `bin/release --patch`.

1. The script lints the chart, checks the worktree and refreshes tags.
2. It builds and pushes the versioned Harbor image. `--skip-latest` suppresses the optional mutable tag.
3. By default it runs `bin/deploy`, which validates cluster prerequisites, optionally prepares the namespace and pull secret, renders the chart, then runs Helm with `--wait`.
4. It checks the rollout, route and TLS resources and any configured certificate, HTTPS and redirect checks.
5. On success it creates and pushes the annotated Git tag.

!!! warning "Partial releases"
    `--skip-deploy` still pushes the image and Git tag. A failed deployment can leave an image in Harbor. A failed tag push can leave a new website running. Compare Git, the registry and `/version.json` before retrying. Never overwrite an existing stable tag.

To redeploy an existing image, run `bin/deploy VERSION` with the published numeric tag in place of `VERSION`. Recheck `/healthz`, `/version.json`, a changed page and the HTTP-to-HTTPS redirect after deployment.

## Application repositories

The application repositories use a different release script. For example, [the UI script](https://github.com/logarys/ui/blob/main/bin/release) accepts `bin/release --version patch --dry-run` and checks the package version against stable Git tags. Check the script in the target repository before publishing. See [application compatibility](../install/docker-compose.md#which-versions-are-used) for the revisions used by these guides.
