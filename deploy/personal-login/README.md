# Private LAN sign-in

The Linux pilot serves /login through a dedicated HTTPS proxy. The studio stays offline in Docker. An allowlisted member signs in with their UGOS username and password and goes directly to the studio. On a personal device, select **Remember this device** before signing in to allow returns through / for up to 30 days. Sign out to clear that device.

Open the studio menu and choose **Remembered devices** to forget all devices. Active studio sessions continue until logout, explicit revocation or expiry.

For recovery select **Use a personal-folder code**, enter the host username and choose **Send code**. Open **Shadow Cauldron / Sign in.txt** in your personal share and enter the code within two minutes. Wait 30 seconds before requesting another.

Use this only where the share already authenticates users, isolates their home directories and protects file access in transit. Anyone who can read a live code can redeem it. The delivery service replaces the file on a new request and removes the last file on normal expiry. Backup or sync copies may survive. The server rejects expired and redeemed codes independently.

## Host integration

These templates describe a dedicated systemd deployment. Review numeric IDs, directory ownership, availability of systemd features, nginx paths and the private network on each host. Store rendered files outside the checkout. Never distribute private keys or rendered account mappings in a source archive or Docker build.

- Configure the [hosted studio](../../notes/host-auth.md). Each member gets a dedicated directory named Shadow Cauldron directly inside their Unix home. Use mode 0700, owned by the member. Reserve Sign in.txt for delivery. Verify each member can access only their own directory over the share.
- Install deliver.py, login.html, login.env, nginx.conf and the server certificate and key under /etc/shadow-cauldron. Use root-owned files. Only the proxy needs read access to studio.key. login.env supplies STUDIO_ISSUER (absolute accounts.sock path) and STUDIO_ORIGIN (exact HTTPS origin). Never grant the web process access to Docker or the studio data directory.
- Install the shadow-code@.socket and shadow-code@.service templates. Enable one socket instance per allowlisted OS username. Each service runs as that user. The template assumes /home/USERNAME. The service must be able to traverse the issuer path and connect to accounts.sock. Removing a user also requires removing the hosted mapping, disabling their socket, stopping their delivery service and restarting the studio to invalidate sessions.
- In shadow-web.service replace @SOCKETS@ with the absolute directory containing studio.sock. Grant the reserved proxy UID 20192 traverse access and read/write access to studio.sock, including after socket recreation. Never list the proxy UID in the application accounts. Verify its runtime UID.
- Render nginx.conf.in with the LAN address, port, hostname, allowed subnet and @STUDIO@ set to /run/shadow-web-sockets/studio.sock. Replace @MEMBERS@ with explicit locations like the one below for each member. The route name is lowercase. The socket name matches the host account exactly. Do not interpolate browser input into a socket path.

~~~nginx
location = /access/artist {
    limit_req zone=signin burst=3 nodelay;
    client_max_body_size 128;
    proxy_pass http://unix:/run/shadow-code-artist.sock:/request;
}
~~~

## Sign-in service

- Reserve UID/GID 20193 for the sign-in service. This is a trusted identity broker for all configured users. Give it access to studio.sock and its own private state directory (0700). Keep it separate from the proxy, Docker and member storage. Review socket ownership after every host update.
- Install login.html, auth.py, nas.py, grant.py and field-guide/spaces.js under /etc/shadow-cauldron. The proxy serves login.html directly, separate from the studio release. Install cryptography==51.0.1 with dependencies in libs/ there for the host Python. Run python3 test_auth.py from a staging copy with those libraries. It uses synthetic credentials and an in-memory database.
- Create /etc/shadow-cauldron/auth.json owned by root and group 20193 with mode 0640. For example, use the following structure with the exact studio origin and a lowercase studio ID mapped to its OS account. Replace the fingerprint with the independently verified SHA-256 hex digest of the UGOS leaf certificate on 127.0.0.1 port 9443.

~~~json
{"origin":"https://studio.example.test:8193","accounts":{"artist":"Artist"},"certificate_sha256":"REPLACE_WITH_VERIFIED_HEX"}
~~~

- The broker receives a password over HTTPS and verifies it through UGOS loopback using the pinned certificate. It discards the password and NAS response token. Keep request body logging disabled. A changed certificate requires verification and pin rotation. Use folder recovery meanwhile. Use a stable hostname and browser-trusted HTTPS.
- Replace @STATE@ and @SOCKETS@ in shadow-auth.service with absolute paths for persistent private SQLite state and the studio socket directory. Install shadow-auth and shadow-grant@ socket and service units, reload systemd and enable shadow-auth.socket plus one shadow-grant@USERNAME.socket per mapped account. The grant service runs under that OS identity. Its socket accepts only the broker UID.
- Treat devices.db and backups as sensitive. The database holds hashed device tokens, account names and expiry times. A return rotates the token without extending its original expiry. The studio revoke command clears active studio sessions and pending codes only. To deprovision a member, also remove the broker mapping, stop and disable the member's grant and delivery sockets and services, clear the member's devices rows while the broker is stopped, and restart the broker and studio with updated mappings before reusing any account name.

Enable shadow-web.service and verify the TLS certificate from a client. Test sign-in, both studios and sign-out from Shared. Do not expose this pilot to the internet. This flow uses an authenticated personal share and the OS account issuer. It does not provide native UGOS desktop single sign-on.

If another reverse proxy terminates TLS in front of nginx, bind nginx so clients cannot bypass the front proxy, configure `set_real_ip_from` and `real_ip_header` in nginx for the front proxy's address (with untrusted forwarded headers stripped at the edge) so `limit_req` and `allow` rules apply per client instead of collapsing into one shared bucket, and emit `Strict-Transport-Security` from the TLS edge.

## Browser regression check

Cookies from other applications on the same hostname can reach this proxy, even on a different port. The proxy filters incoming cookies before forwarding them. Keep the exact names and 43-character token format in sync with the issuers.

Test /login with a disposable account. During a delayed response the password should remain masked, the button should show progress and a repeat submit should have no effect. A failed sign-in should clear the password and enable retry. A successful sign-in should go straight to the studio. Verify the same behavior for /login?next=updates with the updates page as the destination.

In a disposable browser profile, open /login?manage=1 and set a synthetic cookie named lang[host] with value example and path / using the browser's storage inspector. Sign in with a test account. Verify /auth/status succeeds and the device controls appear. Open the studio, switch to Shared and sign out. Repeat with Remember this device selected, clear just the __Host-sc session cookie, and open / to verify automatic return. Forget all devices and sign out. Never copy live cookies into a test.

### Direct links

When a signed-out browser opens a studio page, the app checks for the proxy's /login page. Password hosts use the normal sign-in and remembered-device flow. The original studio address stays in the tab for up to ten minutes and is consumed once on return. Only same-origin studio pages are accepted. Code-only hosts keep their pairing form when /login returns 401 or 404. Keep the strict cookie policy in both services.
