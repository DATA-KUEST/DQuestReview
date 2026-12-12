# Putting DQuestReview online

This guide puts DQuestReview on a small Linux server so your team can use it from anywhere at an address like `https://review.yourdomain.com`.

## What you need

- **A VPS (virtual private server) running Ubuntu 24.04 or 22.04.** For example a Hostinger **KVM 1** or **KVM 2** VPS. Ordinary "web hosting" or "WordPress hosting" plans **cannot** run DQuestReview: it is a Python program that runs all the time and keeps a database and PDFs on disk.
- **A domain or subdomain** (recommended), for example `review.yourdomain.com`. Without one the site works only over plain HTTP, so passwords are not encrypted.
- About 15 minutes.

## Step 1. Create the server

1. Buy the VPS and choose **Ubuntu 24.04** as the operating system.
2. In the hosting panel, set a root password (or add your SSH key) and note the server's **IP address**.

## Step 2. Point your domain at the server

In your domain's DNS settings (for a Hostinger domain: hPanel → Domains → DNS / Nameservers), add:

| Type | Name | Points to | TTL |
|---|---|---|---|
| A | `review` (or `@` for the bare domain) | the server's IP address | default |

DNS changes can take from a few minutes to a few hours.

## Step 3. Connect to the server

On Windows, open **PowerShell**. On Mac or Linux, open **Terminal**. Then type (with your IP address):

```bash
ssh root@YOUR_SERVER_IP
```

Type `yes` the first time, then the root password. Nothing appears while you type a password; that is normal.

## Step 4. Download DQuestReview

```bash
apt-get update && apt-get install -y git
```

```bash
git clone https://github.com/DQUEST-RESEARCH-ANALYTICS/DQuestReview.git /opt/dquest
```

If the repository is private, GitHub asks for your username and a **personal access token** (GitHub → Settings → Developer settings → Personal access tokens) instead of your password.

## Step 5. Run the setup script

```bash
sudo bash /opt/dquest/packaging/server/setup.sh review.yourdomain.com
```

The script:

1. installs Python and the **Caddy** web server, which gets and renews the HTTPS certificate automatically;
2. creates a `dquest` system account that runs the app, and the data folder `/srv/dquest`;
3. installs DQuestReview's Python packages (a few minutes the first time);
4. writes the settings file `/etc/dquest/dquest.env` with **invite-only sign-up**, and a system service that starts DQuestReview automatically, also after a reboot;
5. connects Caddy to the app for your domain and opens ports 80 and 443 if the firewall is on;
6. adds a nightly database backup at 02:17 (the last 14 are kept in `/srv/dquest/backups`);
7. asks you for an **administrator username and password**.

When it finishes, open `https://review.yourdomain.com` and sign in with the administrator account.

## Step 6. Invite your team

Sign-up is invite-only, so strangers who find the address cannot create accounts.

1. Sign in as the administrator. The home page shows an **Invite people** panel.
2. Type who the invite is for (optional), for example "Jane, second reviewer", and click **Create invite**.
3. Click **Copy link** and send the link to that person by email or chat. Each link works **once** and expires after **14 days**. **Revoke** cancels an unused one.
4. The person opens the link. The **Create an account** page opens with the code already filled in. They choose a username and password.
5. Add them to a review: open the review → **Settings** → **Team**, type their username, choose **Reviewer** or **Owner**, click **Add**.

## Moving your desktop reviews to the server (optional)

1. In the desktop app: **Settings → Your account**, set a password for the `owner` account, then click **Quit** in the control window.
2. From PowerShell on your PC:

```bash
scp "$env:APPDATA\DQuestReview\dquest.db" root@YOUR_SERVER_IP:/srv/dquest/
```

```bash
scp -r "$env:APPDATA\DQuestReview\pdfs" root@YOUR_SERVER_IP:/srv/dquest/
```

3. On the server, give the files to the service account and restart:

```bash
chown -R dquest:dquest /srv/dquest && systemctl restart dquest
```

4. Sign in as `owner` with the password from step 1. To make it the administrator: `sudo dquest-admin make-admin owner`.

Do this **before** your team starts working on the server, because it replaces the server's database.

## Everyday administration

| Task | Command (on the server) |
|---|---|
| Update to the latest version (backs up first) | `sudo bash /opt/dquest/packaging/server/update.sh` |
| Create an invite code without the website | `sudo dquest-admin invite Jane` |
| Reset a forgotten password | `sudo dquest-admin set-password USERNAME` |
| List accounts | `sudo dquest-admin users` |
| Give someone admin rights | `sudo dquest-admin make-admin USERNAME` |
| Back up the database now | `sudo dquest-admin backup` |
| See whether the app is running | `systemctl status dquest` |
| See the app's recent log | `journalctl -u dquest -n 50` |

## Settings

Edit `/etc/dquest/dquest.env` (for example `sudo nano /etc/dquest/dquest.env`), then run `sudo systemctl restart dquest`.

| Setting | Meaning |
|---|---|
| `DQUEST_REGISTRATION=invite` | New accounts need an invite code (default on servers). `closed`: no new accounts. `open`: anyone can sign up (not recommended on the internet). |
| `ANTHROPIC_API_KEY=...` | Turns on Claude features for **all** users, billed to this key. Leave it out and people can still use the charting pack with their own Claude subscription. |
| `DQUEST_MODEL=...` | The Claude model to use. |

## Backups

- The nightly job copies the **database** to `/srv/dquest/backups`.
- PDFs are in `/srv/dquest/pdfs`. Turn on your provider's VPS backups or snapshots (Hostinger: hPanel → VPS → Snapshots & Backups) to protect those and the server itself.
- From time to time, copy everything to your own computer:

```bash
scp -r root@YOUR_SERVER_IP:/srv/dquest ./dquest-server-backup
```

## Troubleshooting

- **The site does not open.** Check the DNS record points to the server (`ping review.yourdomain.com` shows the server's IP). Check the services: `systemctl status dquest caddy`.
- **"Your connection is not private".** Caddy could not get a certificate yet, usually because DNS is not pointing at the server. Wait for DNS, then run `systemctl restart caddy`.
- **Something broke after an update.** `journalctl -u dquest -n 50` shows the error. Database backups are in `/srv/dquest/backups`.
- **Privacy.** Your review data now lives on a rented server. Check this is acceptable for your institution if you hold unpublished or sensitive material.
