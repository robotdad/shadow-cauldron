# Personal-folder sign-in

Optional Linux pilot for a private LAN. The studio remains offline in Docker. A dedicated nginx process terminates TLS, forwards requests to the studio's Unix socket and serves /login. The username selects a delivery route. Only redemption of a valid code creates a browser session.

1. Open /login and enter your host username.
2. Open **Shadow Cauldron / Sign in.txt** in your personal share. Use the code within two minutes. Never enter a NAS password in the studio.
3. Choose **Sign in**. Open the studio menu to switch between Personal and Shared or sign out. To request a fresh code after signing out, wait 30 seconds from the previous request.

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

Enable shadow-web.service and verify the TLS certificate from a client. Test sign-in, both studios and sign-out from Shared. Do not expose this pilot to the internet. This flow uses an authenticated personal share and the OS account issuer. It does not provide native UGOS desktop single sign-on.
