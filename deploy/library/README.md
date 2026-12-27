# Personal Curiosities on a Linux host

Install separately from signed studio updates. The studio can request operations on behalf of each authenticated owner. It has no home mounts. Each library process has its own owner UID, no network and two private mounts. The owner must be a real local account with an available home. Keep the home mounted while the service runs. Back up each library independently of studio data using Curiosities backup practices.

From the repository root, use a clean Curiosities checkout at the revision in package.py, with its locked dependencies available to uv. Build the context on a trusted machine, verify its printed SHA-256 on the host and test with disposable data before installing.

```sh
python -B deploy/library/package.py /path/to/amplifier-smart-tool-curiosities library.tar.gz
docker build -t shadow-library:local - < library.tar.gz
image=$(docker image inspect -f '{{.Id}}' shadow-library:local)
docker run --rm --network none --read-only --cap-drop ALL --tmpfs /tmp:size=64m,mode=1777 --entrypoint python "$image" -B check.py
```

Review install.py and run it as root from the host deployment directory containing local/config.json and local/sockets. This assumes the standard studio UID and GID 20191, POSIX ACL tools and local account mapping. Use one invocation per studio ID.

```sh
python3 -I -B /path/to/deploy/library/install.py artist "$image"
```

The default is the mapped user's home plus `Curiosities` (mode 0700). The installer refuses conflicting permissions or symlinks. Keep the image pinned. A studio restart leaves the bridges running. To replace one, stop and remove only its named container after transfers finish, retain both mounts, then install the reviewed image. To disable it, disconnect in Settings and stop the bridge. Retain the original directory.

Connection initializes or opens the home library and records its ID. Test reads library information. Only explicit saves collect an original. The transfer limit is 12 MiB per original. Import is for stills up to 4096 pixels per side. A different library ID requires reconnection. Never submit a personal collection as a connectivity check.
