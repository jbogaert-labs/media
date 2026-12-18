# FAQ

**I lost my password or my 2FA phone.**
On the sign-in page click *Forgot password or cannot sign in?*. You get a code; the admin runs
`docker exec -it $(docker ps -qf label=com.docker.compose.service=platform) python -m app.cli reset-account <code>`
and gives you a temporary password.

**Can I use it without a domain?**
Yes. In your own network it works on `http://<ip>`. For access from outside you need a domain
for HTTPS, or a reverse proxy.

**How do I change the language?**
Account menu (top right) → Language. The default for the installation is under
*Admin → Overview → Branding*.

**Does it work on a Raspberry Pi?**
Yes, the image exists for arm64 (a Pi 4/5 with a 64-bit OS and at least 4 GB). Office, faces
and media transcoding do need a stronger machine. *Translate (own engine)* also works on arm64, but
is slower there.

**Why is the update button missing?**
Either the installation is managed by ClusterForge (update there), the quick start is used
(`docker compose pull`), or the install script has not been run since self-update was added
(run it once more).

**Where are the logs?**
`docker compose logs platform` in `/opt/platform/src/infra/single` (with
`--env-file /opt/platform/.env`), and *Admin → Jobs* for background jobs.

**How do I report a bug or a security problem?**
Bugs: a GitHub issue with the template. Security problems: privately, see
[SECURITY.md](https://github.com/jbogaert-labs/media/blob/main/SECURITY.md).

**What is the licence?**
The [GNU Affero General Public License v3.0](https://github.com/jbogaert-labs/media/blob/HEAD/LICENSE).
Use it, change it and share it freely; if you offer a changed version to others over a network,
offer them its source code too.
