# From a workstation studio to an always-on studio

## Current implementation

One workstation runs the web process, one field worker and a separate loopback ComfyUI service. The worker needs the studio's files and local Comfy input directory. Web and worker use a local operating system lock and atomic manifest replacement. This protocol only coordinates processes on one host in one checkout. Do not use the file queue to connect computers.

The [Linux pilot](host-auth.md) runs separately with its own library. Members can sign in, share work and branch from shared images. The [outbound worker pool](../deploy/workers/README.md) connects this library to independent GPU hosts. The contract below includes future work on load prediction and automatic reconciliation.

## Release workflow

The [Linux update companion](../deploy/updates/README.md) supports signed local builds, channel selection and rollback for the offline studio image. The host services are managed separately.

Develop on Ducasse. Keep the normal local test cycle fast. Use isolated synthetic data for migrations, destructive tests and experiments with new storage formats. A preview server on the NAS is optional for changes that require testing the real environment.

1. Before publication, audit tracked files and Git history for private records, machine paths, media and licenses. Keep credentials, user configuration, generated catalogs, runs and model weights outside all source and image build contexts.
2. Use the public GitHub repository for source. The built-in updater can check for stable releases automatically, verify the selected revision and build locally on Borges from an allowlist. Keep worker code separate from GPU libraries and weights. No GitHub-hosted image builds are required.
3. Use the host companion to test a candidate, wait for active experiments to finish, replace the studio and roll back on failed health checks. Keep repository access read-only on the NAS and Docker administration outside the web process. Verify the persistent mounts, permissions and backup restore before the first rollout.
4. Back up state before schema changes. Prefer additive migrations. Verify sign-in, isolation, queue health, historical links, a print and a small GPU branch. Keep the previous image digest for rollback. A database restore needs a separate plan if a migration is incompatible with the previous application.
5. Keep both current loopback interfaces private. The existing operator endpoint grants owner access. The Windows SMB login helper also requires replacement or a dedicated identity service before a Linux deployment. Provide one authenticated HTTPS origin with member permissions, independent of Ducasse. Qualify access before inviting collaborators.

## Shared data across versions

Borges should own the canonical library, accounts, authorization, job state and storage. Its API is the only writer. The released UI and a local development UI can use the same records. The development UI should opt in through a short-lived, account-scoped connection, read-only by default. Make live writes explicit and enforce version compatibility. Never give preview code direct write access to the production database or mount two writable copies of the same field tree.

For backend development, run the local API with an isolated queue and test data. Allow a controlled import from production with private fields excluded by default. Keep draft, shared-copy and ancestry boundaries intact. Move browser-only stars and recipes into account storage before expecting them to follow users across origins.

## Remote worker contract

Replace the local file handoff with an authenticated pull API on Borges. Keep each ComfyUI endpoint loopback-only. Agents send capabilities, available resources, queue depth and heartbeat time. Each job declares its workflow family, model digest, size, inputs and optional host preference. The coordinator grants one time-limited claim with a unique attempt ID. A field stays on one worker by default for comparable results.

Fetch authorized inputs by content hash. Build supported graphs locally and stage referenced assets, including masks and nested replay inputs. Return outputs, hashes, runtime details and receipts per image. Acknowledge each image idempotently. On a lost worker reconcile its submission and history before retrying. An expired heartbeat excludes a host from new work. It does not prove that an earlier inference failed.

Offer **Auto** and explicit worker selection. First exclude unavailable hosts, incompatible model or node versions, and hosts whose owner cannot admit the workload. Rank eligible hosts by predicted completion time using load, queue and recent render times. Respect an explicit pin. Wait if its host is unavailable. A sleeping workstation should never hold up Auto jobs. Start the inference service on demand only after local admission. Drain and stop only the instance started for this purpose.

## Worker qualification checklist

- Inventory service and queue state, local model hashes, available disk, memory pressure, competing GPU workloads and the host owner's admission policy.
- Verify the SDXL digest in AGENTS.md. Reuse a compatible model in place. Keep custom nodes isolated until qualified.
- Exercise text generation, Evolve, replay, masks and geometry seeding through LabStudySampler. Record actual GPU execution, images, receipts, model digest, resource peaks and failure handling.
- Prove that a second worker cannot claim the same job, and that worker loss, cancellation, service restart and interrupted uploads preserve completed work.
- Prove a complete round trip with the development workstation asleep before relying on unattended operation.
