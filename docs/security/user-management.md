# User management

Console Manager stores local accounts in MongoDB. An enabled account is either a **regular user** or an **administrator**. The account flags are `isEnabled` and `isAdmin`. Console credentials are separate from service API tokens and [pipeline authentication](../pipelines/configuration.md).

<span id="create-the-first-admin"></span>

## Create the first administrator

1. Configure **Console Manager** with the correct `MONGODB_URI` and `MONGODB_DATABASE`. Set a strong, random `JWT_SECRET` shared by all Console Manager replicas. Keep it stable across restarts.
2. Start one replica with the following bootstrap settings. Supply the password through your deployment's secret management system.
3. Sign in at `/login` with that email and password. Check that **Users** opens, then choose **Profile** to replace the bootstrap password.
4. Set `ADMIN_INIT_ENABLED` to `false`, remove the bootstrap credentials from the service environment, and recreate the service before scaling up. With Compose, follow the [account setup steps](../install/docker-compose.md#4-finish-account-setup).

| Console Manager setting | Value |
|---|---|
| `ADMIN_INIT_ENABLED` | Exactly `true` to enable account creation at startup |
| `ADMIN_EMAIL` | Unique login email, e.g. `admin@example.com` |
| `ADMIN_PASSWORD` | Strong, unique password of at least eight characters |
| `ADMIN_NAME` | Optional display name, defaults to `Administrator` |

Bootstrap skips creation if **any** administrator exists, including a disabled one. Changing `ADMIN_PASSWORD` and restarting leaves existing passwords unchanged. Keep at least one enabled administrator before demoting, disabling, or deleting another.

## Manage accounts in the console

- **Users** (`/admin/users`) lets administrators enter a name, email and password, choose **Admin user** and **Enabled**, then select **Save user**. A new account defaults to an enabled regular user.
- Choose **Edit** to change an account. Leave the password blank to keep it. **Disable** blocks sign-in and authenticated requests. To restore access, choose **Edit**, check **Enabled**, then **Save user**.
- **Profile** (`/profile`) lets either account type change its own name, email and password. After a role change, sign in again to refresh the sidebar.

<span id="permission-matrix"></span>

## Console Manager permissions

| Action | Regular user | Administrator |
|---|---|---|
| Search logs, read reports and convert queries | Yes | Yes |
| View or edit own profile | Yes | Yes |
| Read pipelines via the API | Summary only on `main` | Full configuration |
| Create or update pipelines | No | Yes |
| Manage accounts or query adapters, load test data | No | Yes |
| Request reindexing (`POST /maintenance/reindex`) | Yes | Yes |
| Request pipeline reload or rotation | No | Yes |

The **Pipelines** menu is admin-only. Console Manager [`5befdfe`](https://github.com/logarys/logarys-console-manager/commit/5befdfe0e5388f7cfafbfe4ca9f740f1e913eb29) allows regular users to request `GET /pipelines` and `GET /pipelines/:id`. Summaries include the ID, name, source, enabled state, input type and parser type. Tags `0.4.2` and `0.5.0` require administrator access for both reads.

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

`POST /auth/login` returns `accessToken` and `user`. Send `Authorization: Bearer <accessToken>` on protected requests. Keep `TOKEN` private and run `unset TOKEN` when done. A `401` indicates failed authentication or a disabled account. A `403` indicates insufficient permissions.

## Account API

Paths are relative to Console Manager. Use JSON booleans for account flags. User responses omit the password hash.

| Method and path | Access | Purpose |
|---|---|---|
| `GET /users/me`, `PATCH /users/me` | Signed-in user | Read your profile or change `name`, `email` or `password` |
| `GET /users` | Admin | List users and find their `id` |
| `POST /users` | Admin | Send `name`, `email`, `password` and optional `isAdmin`, `isEnabled` |
| `PATCH /users/:id` | Admin | Change selected fields, including `{"isEnabled": true}` to restore access |
| `PATCH /users/:id/disable` | Admin | Disable an account without deleting it |
| `DELETE /users/:id` | Admin | Permanently remove an account |

The API requires a nonblank name, a unique email address and a password of at least eight characters at creation. Email matching is case-insensitive. A duplicate email returns `409`. Omit `password` from a PATCH to keep the current password.

## Session lifetime and recovery

Console Manager issues a JWT valid for `JWT_EXPIRES_IN_SECONDS` (default `43200`, or 12 hours). The UI stores it in browser local storage. **Logout** clears the local copy. The API checks the current account and its privileges on each protected request.

!!! warning "If a token is exposed"
    Disable the account promptly. Changing a password does not revoke an existing token. Re-enabling the account can restore access with an unexpired token. Rotating `JWT_SECRET` on all replicas invalidates **all** existing console sessions.

If no administrator can sign in, use a trusted [Console Manager checkout](https://github.com/logarys/logarys-console-manager) with dependencies installed. Export the same `MONGODB_URI` and `MONGODB_DATABASE` as the running service. The scripts connect directly to MongoDB. Use a private shell because the password briefly appears in process arguments.

To create a recovery administrator, use an unused email and include **`--admin`**. Omitting it creates a regular user.

```bash
read -r -s -p 'Recovery password: ' recovery_password
printf '\n'
npm --silent run user:create -- --name "Recovery admin" \
  --email recovery@example.com --password "$recovery_password" --admin
unset recovery_password
```

To reset an existing administrator's password, use the account's email. This leaves the account's enabled state and privileges unchanged.

```bash
read -r -s -p 'New password: ' recovery_password
printf '\n'
npm --silent run user:password -- --email admin@example.com --password "$recovery_password"
unset recovery_password
```

After recovery, verify normal admin access and disable any temporary account.
