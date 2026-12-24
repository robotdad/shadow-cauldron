# Studio updates for the Linux pilot

**Administration → Updates** lives in the studio switcher. Grant only update access by adding a list of approved studio IDs under `update_admins` in the sign-in service's private auth.json. This leaves membership, file access and sharing unchanged. The app can request a channel, check, install or rollback. It cannot provide a shell command, repository, version, build recipe or filesystem path.

Stable selects published vX.Y.Z releases. Preview includes vX.Y.Z-preview.N prereleases. Manual lists both and waits for Install. Versions are compared numerically. Check now refreshes the listing without installing. Automatic checks run approximately every 15 minutes. A failed switch restores the previous local image and selects Manual. Explicit rollback also selects Manual. Keep both images on the host. The process restarts the studio and ends its in-memory sessions. Remembered devices can return through the root page.

## Release procedure

Maintain a dedicated Ed25519 signing key outside the repository. Install only its public key on the host via a trusted channel. Use a clean main checkout, run the studio and updater tests, then run the following with a new version and your own key path.

~~~sh
python deploy/updates/package_release.py v0.1.0-preview.1 --key ~/.ssh/shadow-cauldron-release
gh release create v0.1.0-preview.1 dist/v0.1.0-preview.1/studio.json dist/v0.1.0-preview.1/studio.json.sig --target "$(git rev-parse HEAD)" --prerelease --notes-file release-notes.md
~~~

Use a stable version and omit --prerelease for Stable. Verify the tag points at the packaged commit. Treat release tags and assets as immutable. The companion verifies the exact bundle with OpenSSH, checks the signed version and schema, and builds only the allowlisted files using the installed Dockerfile. Before a switch the host runs a disposable container as the studio user to import the server and read the UI without any live mounts. The public GitHub release feed supplies display notes. The signing key authorizes application code with access to studio data. Protect it accordingly.

## Host bootstrap

Use the companion and host templates from main for the initial setup, including the build permission fix and preflight added after Preview 1. Install alongside the [private network sign-in service](../personal-login/README.md). This pilot assumes Linux, systemd, Python 3.11+, OpenSSH with signature support, Docker Compose v2 or later, a single studio container and no external writers. Review numeric IDs for your host.

1. Prepare /etc/shadow-cauldron/update owned by root with group 20193 and mode 2751. Install companion.py, compose.yaml, the reviewed deploy/Dockerfile and deploy/Dockerfile.dockerignore there as root. Replace @LOCAL@ in compose.yaml and shadow-update.path with the absolute deploy/local directory. Put a single line in signers containing the word release, a space and the OpenSSH public key.
2. Set host.json to a JSON object with local (absolute deploy/local path), project (existing Compose project name) and idleThreads (verified idle process thread count). Set status.json to the following structure, using the running image's full immutable Docker image ID. Use root ownership, group 20193 and mode 0640 for status.json. Keep the application data backed up separately.

~~~json
{"current":{"version":"baseline","image":"sha256:REPLACE"},"channel":"stable","history":[],"phase":"Ready","nextCheck":0}
~~~

3. Install updates.html in /etc/shadow-cauldron, refresh the sign-in broker and reviewed proxy template, and install the three shadow-update units. Verify a disposable installation including rollback before enabling shadow-update.timer and shadow-update.path. The service is a root-owned Docker operator. Never expose its files for writing by the broker or mount Docker into the studio. Check its journal for failures.
4. Check the activity guard across every studio, proxy maintenance response, both sockets, identity and member isolation after rollout. Run python3 test_companion.py on Linux. During a switch the proxy returns 503. If interrupted, the next run retries restoration before serving traffic.

Only the offline studio image updates automatically. `companion.py` requires the signed bundle's file list to match the host's installed `Dockerfile.dockerignore` exactly, so adding or removing a file in `deploy/Dockerfile.dockerignore` requires updating the host copy before releasing. Changes to host services, proxy, build allowlist, signing keys or storage schema require operator review. Use backward-compatible releases only. Image rollback does not undo writes to the library. The activity guard assumes the current single-host pilot. Extend it before attaching external workers.
