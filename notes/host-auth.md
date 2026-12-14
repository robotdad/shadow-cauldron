# Machine accounts and the hosted studio pilot

## Choose a process

- The normal workstation launcher keeps the existing library, worker and optional Windows member access. Keep both listeners on loopback.
- Run `python scripts/dev_studio.py` for http://127.0.0.1:8194/ on the development machine. This process uses a fixed dev identity, a temporary field root, six computed starters and the current frontend files. Reload for UI edits. Restart for Python changes. It imports the normal application modules, so workstation settings must parse, but it never loads their catalog or runs. No worker or collector is attached. Exiting discards the fields. Browser preferences can survive.
- The Linux pilot has its own process, library and allowlist. It serves HTTP only through a Unix socket. It cannot start a workstation listener. No worker, Curiosities, NAS homes or imported workstation data are attached. Keep it on an isolated test machine until the proxy, host identity mapping and resource limits are verified.

For an occasional inspection from a development machine, open the hosted URL in a separate browser profile with a preview code. This shows the **hosted build**. Testing local code against live data would require a separate scoped client. Do not mount the hosted library into a development process, reuse a session cookie, impersonate a user or point two writers at the same data.

## Linux test

Run `python scripts/check_hosted.py` as a non-root Linux user with the studio dependencies. This exercises the container source allowlist, real local peer credentials, HTTP over Unix sockets, a CPU print, sharing, read-only access, restart and reassignment rejection. It does not install a proxy or test a container. Run `python scripts/check_dev.py` on the development host. Append the path to a Chromium headless executable to render both studios.

## Compare two regular members

Every account listed in the hosted configuration is a regular member. Host group membership never grants application operator privileges. Use distinct studio IDs even for accounts belonging to the same person. An account absent from the mapping cannot redeem its own host identity. The workstation operator stays local.

After building the Compose image, run `python3 scripts/check_members.py shadow-cauldron-studio` on the Docker host (use the actual image name for a different Compose project). This launches a separate container with two synthetic Unix identities, no network or host mounts and a temporary library. It checks that each member can save privately, that neither can read the other's original, thumbnail or metadata, that each can branch the same shared snapshot and that a third UID is denied. The test stops its own container on exit.

For a manual comparison, use separate browser profiles. Each person can create a private print and share a copy. Open Shared, branch the same copy from each profile and compare the two results. Shared branches stay in Shared. Keep private observations out of the shared prompt.

## Single-host Compose pilot

Use a clean Linux checkout and run `docker compose -f deploy/compose.yaml config -q`. Review the build context in `deploy/Dockerfile.dockerignore` before building. Only the web app and studio dependencies belong in this image. It has a read-only root, no network, no published ports and no GPU access.

Provision these under the ignored `deploy/local/` directory on a private local filesystem with Unix socket support. The example uses service UID and GID 20191. Verify they are free and dedicated before using them.

- `data/` must be empty on first use, owned by the service and mode 0700. Keep the marker, bindings and all field files together when backing up.
- `sockets/` must be owned by the service and mode 0750. Restrict group membership to the trusted local proxy and pilot participants. Both sockets are group-accessible. The HTTP socket still needs authentication. Check UID translation across the container boundary, especially with Docker user namespaces. Verify an unlisted account is denied. Do not forward the account socket through another process.
- `config.json` must be administrator-managed, readable by the service and outside version control. Use the exact canonical HTTPS origin with no trailing slash. Example with two fictitious host UIDs and stable studio IDs

```json
{"origin":"https://studio.example.test","accounts":{"1201":"artist-a","1202":"artist-b"}}
```

Never list the proxy or service account. The kernel supplies the caller's UID through [Linux peer credentials](https://man7.org/linux/man-pages/man7/unix.7.html). A host UID is distinct from a NAS application ID. Verify the account on the host. Remove its mapping and restart **before** deleting an account or reusing a UID. Bindings prevent configuration reassignment but cannot detect another person inheriting the same OS UID. Use one instance. Stop before changing configuration, restoring backups or migrating identities.

On an authorized test host run `docker compose -f deploy/compose.yaml up --build`. A TLS proxy must forward the dedicated HTTPS origin to `sockets/studio.sock`, preserve Host and Origin, reject other hosts, restrict request sizes and rates and avoid logging bodies, cookies and query strings. Keep the proxy private. The app ignores identity headers. SIGTERM clears the sockets. After an abrupt shutdown confirm the old process is gone before clearing stale sockets.

From a signed-in host account run `python3 scripts/studio_access.py studio --socket deploy/local/sockets/accounts.sock`. Use the resulting code once within two minutes. Keep it private. The browser gets an eight-hour session. Substitute `preview` for 15 minutes of read-only access or `revoke` to end all your sessions and codes. Preview includes original downloads, prompts and metadata in both accessible studios. It cannot save a print, share, collect or change the queue. Hosted browser notes and stars are tab/session scoped. Restarting ends every session.

## Browser access through a personal share

The [LAN sign-in pilot](../deploy/personal-login/README.md) adds UGOS password verification, passkeys, remembered devices and personal-folder recovery. It uses the existing account issuer and does not require giving browser users shell access. Verify home-directory isolation and TLS trust before rollout.

## NAS and mobile milestone

UGREEN documents [desktop login](https://developer.ugnas.com/doc/backend/system-capabilities/login-auth.html) for an embedded app and [separate tab behavior](https://developer.ugnas.com/doc/backend/application/open-type.html). Test a disposable [Docker application package](https://developer.ugnas.com/doc/backend/quick-start/develop-docker-app.html) against the installed firmware. Confirm the gateway authenticates the account, strips client identity headers, and exclusively controls the backend route. Verify the [SDK capabilities](https://developer.ugnas.com/en/doc/frontend/capacity/capacity.html) on a phone and iPad. Only then design a gateway-only issuer for a one-use browser grant bound to a mapped NAS application identity. Never grant shell access to make mobile login work.

The current issuer is a Linux test path. macOS needs a verified peer-credential adapter and tests on the target OS. No fallback accepts a typed username. Before connecting generation, implement authenticated job and asset transfer to a worker. Keep the development and release data roots independent.
