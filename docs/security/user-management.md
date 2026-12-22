# User management

Console Manager stores local accounts in MongoDB. An enabled account is either a **regular user** or an **administrator**. The account flags are `isEnabled` and `isAdmin`. Console credentials are separate from service API tokens and [pipeline authentication](../pipelines/configuration.md).

<span id="create-the-first-admin"></span>

## Create the first administrator

1. Configure **Console Manager** with the correct `MONGODB_URI` and `MONGODB_DATABASE`. Set a random `JWT_SECRET` shared by all Console Manager replicas. Startup requires at least 32 bytes after trimming. Generate it once with `openssl rand -hex 32` and store it privately. Keep it stable across restarts.
2. Start one replica with the following bootstrap settings. Supply the password through your deployment's secret management system.
3. Sign in at `/login` with that email and password. Check that **Users** opens, then choose **Profile** to replace the bootstrap password.
4. Set `ADMIN_INIT_ENABLED` to `false`, remove the bootstrap credentials from the service environment, and recreate the service before scaling up. With Compose, follow the [account setup steps](../install/docker-compose.md#4-finish-account-setup).

| Console Manager setting | Value |
|---|---|
| `ADMIN_INIT_ENABLED` | Exactly `true` to enable account creation at startup |
| `ADMIN_EMAIL` | Unique login email, e.g. `admin@example.com` |
| `ADMIN_PASSWORD` | Strong, unique password of at least eight characters |
| `ADMIN_NAME` | Optional display name, defaults to `Administrator` |

Bootstrap is a one-time operation. It skips creation if **any** administrator exists, including a disabled one. Console Manager stores the `initial-admin` marker in `logarys_bootstrap` so deleting an account cannot restart a completed bootstrap. Changing `ADMIN_PASSWORD` and restarting leaves existing passwords unchanged. Keep at least one enabled administrator before demoting, disabling, or deleting another.

## Manage accounts in the console

- **Users** (`/admin/users`) lets administrators enter a name, email and password, choose **Admin user** and **Enabled**, then select **Save user**. A new account defaults to an enabled regular user. Enter comma-separated technical IDs under **Allowed pipeline IDs**. An empty list grants no access to logs or reports. Administrator accounts can access every pipeline.
- Choose **Edit** to change an account. Leave the password blank to keep it. **Disable** blocks sign-in and authenticated requests. To restore access, choose **Edit**, check **Enabled**, then **Save user**.
- **Profile** (`/profile`) lets either account type change its own name, email and password. Sign in again after changing a password or role.

<span id="permission-matrix"></span>

## Console Manager permissions

| Action | Regular user | Administrator |
|---|---|---|
| Search logs and read reports | Assigned pipelines only, restricted fields | All pipelines |
| Run [Analytics](../query/analytics.md) in the preview | Assigned pipelines only, restricted fields | All pipelines |
| Manage saved analyses in the preview | Own profiles only | Own profiles only |
| Convert queries | Yes | Yes |
| View or edit own profile | Yes | Yes |
| Read pipelines via the API | Assigned summaries only | Full configuration |
| Create or update pipelines | No | Yes |
| Manage accounts, list adapters or load test data | No | Yes |
| Request reindexing (`POST /maintenance/reindex`) | No | Yes |
| Request a pipeline reload | No | Yes |

The **Pipelines** menu is admin-only. `GET /pipelines` and `GET /pipelines/:id` expose limited summaries for a regular user's assigned pipelines. Regular users cannot grant themselves access through their profile. Use canonical pipeline IDs, even if a log's source looks identical to another pipeline's source. Records without a trusted pipeline ID require administrator review.

## Browser sessions

The web console sends `POST /auth/session` with `X-Logarys-UI: 1` and the user's email and password. The response carries the user and an `HttpOnly`, `SameSite=Strict` cookie named `logarys_session`. Browser requests include credentials and the same header on protected operations. The UI keeps tokens out of browser storage. **Logout** revokes the current session on the server.

Use HTTPS on the same site for both services. Console Manager sets `Secure` by default. Only isolated, local HTTP demos should use `NODE_ENV=development` together with `SESSION_COOKIE_SECURE=false`. For cross-origin requests, list the exact UI origins in `CONSOLE_UI_ORIGINS`. See the [connection settings](../maintenance/upgrade.md#secure-the-connections).

## Sign in from a shell

Use Bash, curl and jq. The URL and email below match the [Compose example](../install/docker-compose.md). Use HTTPS for remote connections. Enter your **current** password at the prompt.

```bash
CONSOLE_URL=http://127.0.0.1:3002
ADMIN_EMAIL=admin@example.com
read -r -s -p 'Console password: ' console_password
printf '\n'
TOKEN=$(
  printf '%s' "$console_password" |
  jq -Rs --arg email "$ADMIN_EMAIL" '{email: $email, password: .}' |
  curl -fsS -H 'Content-Type: application/json' --data-binary @- "$CONSOLE_URL/auth/login" |
  jq -er '.accessToken'
)
unset console_password

printf 'Authorization: Bearer %s\n' "$TOKEN" |
  curl -fsS -H @- "$CONSOLE_URL/users/me" |
  jq '{id, email, isAdmin, isEnabled}'
```

`POST /auth/login` returns `accessToken` and `user`. Send `Authorization: Bearer <accessToken>` on protected requests. Keep `TOKEN` private. When done, call `POST /auth/logout` with the bearer header to revoke that session, then run `unset TOKEN`. A `401` indicates failed authentication or a disabled account. A `403` indicates insufficient permissions.

## Account API

Paths are relative to Console Manager. Use JSON booleans for account flags. User responses omit the password hash.

| Method and path | Access | Purpose |
|---|---|---|
| `GET /users/me`, `PATCH /users/me` | Signed-in user | Read your profile or change `name`, `email` or `password` |
| `GET /users` | Admin | List users and find their `id` |
| `POST /users` | Admin | Send `name`, `email`, `password` and optional `isAdmin`, `isEnabled` and `pipelineIds` |
| `PATCH /users/:id` | Admin | Change selected fields, including `{"isEnabled": true}` to restore access |
| `PATCH /users/:id/disable` | Admin | Disable an account without deleting it |
| `DELETE /users/:id` | Admin | Permanently remove an account |

The API requires a nonblank name, a unique email address and a password of at least eight characters at creation. Email matching is case-insensitive. A duplicate email returns `409`. Omit `password` from a PATCH to keep the current password.

For example, an administrator can send the following body to `PATCH /users/:id` to replace a user's list. Set `pipelineIds` to `[]` to remove all pipeline grants. Use up to 256 IDs of 1–128 characters each. Check the user is a regular account because administrators retain access to all data.

```json
{"pipelineIds": ["orders", "checkout-errors"]}
```

## Session lifetime and recovery

Browser and API sessions expire after `JWT_EXPIRES_IN_SECONDS`, an integer from 1 to 86,400 with a default of 3,600 seconds. Each account keeps at most 64 active session IDs. The API checks the current account and its privileges on each protected request. Password changes, disabling an account and changing its role invalidate all its existing sessions. Re-enabling it requires a new sign-in.

!!! warning "If a token is exposed"
    Disable the account promptly and review access. Replace compromised passwords. If the signing key is exposed, rotate `JWT_SECRET` on every replica and stop all replicas using the previous key. This signs out all console users.

If no administrator can sign in, use a trusted [Console Manager checkout](https://github.com/logarys/logarys-console-manager) with dependencies installed. Export the same `MONGODB_URI` and `MONGODB_DATABASE` as the running service. The scripts connect directly to MongoDB. Use a private shell because the password briefly appears in process arguments.

To create a recovery administrator, use an unused email and include **`--admin`**. Omitting it creates a regular user.

```bash
read -r -s -p 'Recovery password: ' recovery_password
printf '\n'
node scripts/users.mjs create --name "Recovery admin" \
  --email recovery@example.com --password "$recovery_password" --admin
unset recovery_password
```

To reset an existing administrator's password, use the account's email. This leaves the account's enabled state and privileges unchanged.

```bash
read -r -s -p 'New password: ' recovery_password
printf '\n'
node scripts/users.mjs password --email admin@example.com --password "$recovery_password"
unset recovery_password
```

After recovery, verify normal admin access and disable any temporary account.
