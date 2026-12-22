# The Pi helper (Nest and Pi-hole)

The Nest and Pi-hole widgets get their numbers from a small program on a Raspberry Pi on
your home network. I run it on the same Pi as Pi-hole. It answers the TV on port 8099:

- `/pihole`: today's Pi-hole numbers (lookups, blocked, devices and so on). It only reads
  Pi-hole, through Pi-hole's own API with an app password, and never changes a setting.
- `/indoor`: the Nest's temperature, mode and setting, read over Matter on your own
  network, with no cloud. Humidity and whether it's heating or cooling come through only if
  the thermostat shares them over Matter (mine shares neither). If the thermostat reports a
  mode the helper doesn't know, it sends the raw number as `modeRaw`. When it can't be read
  at all, it answers 503.

It uses only Python's standard library (plus PyNaCl, if you seal its answers), runs as a
systemd service under a throwaway user, and the firewall lets only your home network reach
the port. You can set up either half on
its own. The files are in `helper/`; run the commands below on the Pi from a copy of that
folder.

In these examples the Pi is at `192.168.1.10` on a `192.168.1.0/24` network. Use your own.

## Install the helper

```sh
sudo install -d -m 755 /opt/bespokeui-helper
sudo install -m 644 bespokeui-helper.py /opt/bespokeui-helper/
sudo install -m 644 bespokeui-helper.service /etc/systemd/system/
sudo install -d -m 700 /etc/bespokeui-helper
sudo install -m 600 /dev/null /etc/bespokeui-helper/pihole-password   # only if it isn't there
sudo ufw allow from 192.168.1.0/24 to any port 8099 proto tcp comment 'BespokeUI helper - LAN only'
sudo systemctl daemon-reload
sudo systemctl enable --now bespokeui-helper
```

Then point the launcher at it. With Glasshouse 0.180 or later, put these addresses in its
dashboard, under Home, Home customisation, Launcher settings (Nest helper address and
Pi-hole helper address). Or put them in `launcher/config.js` and build again:

```js
indoor: 'http://192.168.1.10:8099/indoor',
pihole: 'http://192.168.1.10:8099/pihole',
```

Use the Pi's address there, as above. The helper refuses a request that names it some other
way, so a web page can't reach it by pointing a name of its own at the Pi. Its answers are
also readable only by the launcher page on the TV, not by other web pages, though `curl` on
your network still works. To stop that too, [seal the answers](#seal-the-answers). To use a name such as `pi.hole` instead of the address, list it in
the service file: in `/etc/systemd/system/bespokeui-helper.service`, take the `#` off this
line and put your name (or several, comma-separated) after the `=`:

```ini
Environment=BESPOKEUI_HOSTNAMES=pi.hole
```

Then reload systemd and restart the helper:

```sh
sudo systemctl daemon-reload
sudo systemctl restart bespokeui-helper
```

If the widgets stay empty, `journalctl -u bespokeui-helper` says when the helper refused a
page, and at which address.

## Pi-hole

In Pi-hole's web page, go to Settings, then Web interface / API, turn on Expert, and use
Configure app password. Copy the password, then save it on the Pi without it showing on
screen:

```sh
read -rs P && printf %s "$P" | sudo tee /etc/bespokeui-helper/pihole-password >/dev/null; unset P
sudo systemctl restart bespokeui-helper
```

## Nest, over Matter

The Nest is read over Matter on your own network. This needs Node.js 24 and matter.js's
server (the npm package `matter-server`) on the Pi, plus IPv6 turned on for the Pi's network
port (local addresses only, so `link-local`).

```sh
# Node.js 24 from nodejs.org; check the download before unpacking it.
V=v24.24.0; F=node-$V-linux-arm64.tar.xz
curl -fsSLO https://nodejs.org/dist/$V/$F && curl -fsSLO https://nodejs.org/dist/$V/SHASUMS256.txt
grep " $F\$" SHASUMS256.txt | sha256sum -c -
sudo mkdir -p /opt/node && sudo tar -xJf $F -C /opt/node
for b in node npm npx; do sudo ln -sfn /opt/node/node-$V-linux-arm64/bin/$b /usr/local/bin/$b; done

# The server, in its own folder and user; no install scripts run (no Bluetooth needed).
sudo useradd --system --home-dir /var/lib/matter-server --shell /usr/sbin/nologin matter-server
sudo install -d -m 755 /opt/matter-server
sudo install -d -m 700 -o matter-server -g matter-server /var/lib/matter-server
cd /opt/matter-server && echo '{"private":true}' | sudo tee package.json >/dev/null
sudo env HOME=/root npm install matter-server@1.6.1 --omit=dev --ignore-scripts --no-audit --no-fund

# IPv6 on eth0. With NetworkManager and netplan: in /etc/netplan/90-NM-*.yaml (the eth0
# one), change ipv6.method "disabled" to "link-local", then:
sudo netplan generate && sudo nmcli connection reload && sudo nmcli device reapply eth0
sudo ufw allow from fe80::/10 to any port 5540 proto udp comment 'Matter - local IPv6 only'
sudo ufw allow from fe80::/10 to any port 5353 proto udp comment 'mDNS - local IPv6 only'

sudo install -m 644 matter-server.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now matter-server
```

The server listens only on the Pi itself (`127.0.0.1:5580`), and the helper is its only user.

To link the Nest: in the Google Home app, open the thermostat's settings, then Linked
Matter apps & services, then Link apps & services. That gives you an 11-digit code. Hand it
to the server's `commission_with_code` command (`{"code": "...", "network_only": true}`)
within a few minutes. The Nest then lists the link as "BespokeUI" (set by
`--default-fabric-label` in `matter-server.service`).

### If the Pi can't reach the Nest

Some routers don't pass IPv6 address lookups between the wired side and Wi-Fi, so a wired
Pi can't find a Wi-Fi Nest. Mine was one of them. `90-nest-neighbor` fixes that by telling
the Pi the Nest's hardware address each time eth0 comes up. Put your Nest's MAC address in
it (`NEST_MAC=`; the Google Home app shows it in the thermostat's technical info), then:

```sh
sudo install -o root -g root -m 755 90-nest-neighbor /etc/NetworkManager/dispatcher.d/
sudo /etc/NetworkManager/dispatcher.d/90-nest-neighbor eth0 up   # now, not only at the next boot
```

It assumes the Nest's local IPv6 address is built from its MAC address, which is the usual
case. If you replace the Nest, update the MAC.

## Seal the answers

Out of the box, the helper's answers cross your network as plain text: any device on it can
read your Pi-hole numbers and the Nest's temperature, and could send the TV made-up ones.
Sealing fixes both. The helper and the launcher share a secret key; the helper encrypts each
answer with it, and the launcher takes only answers that open with that key and match the
question it just asked, so an old answer replayed later is refused too. Once a key is set,
the helper never answers in plain text, and the launcher never accepts plain text.

It's optional, and it takes about ten minutes. You'll need ssh on the Pi, and a way to edit
files on the TV and rebuild the launcher, as in [INSTALL.md](INSTALL.md).

In these steps the TV is at `192.168.1.20`. Give it a fixed address in your router (or
Pi-hole's DHCP) first, so the address doesn't change.

**1. Install PyNaCl on the Pi.** The helper uses it to encrypt (XSalsa20-Poly1305, from
libsodium). It's Debian's own package, about half a megabyte:

```sh
sudo apt install python3-nacl
```

**2. Make the key on the Pi,** without it showing on screen. This writes 32 random bytes,
as 44 characters of base64, to a file only root can read:

```sh
sudo install -m 600 /dev/null /etc/bespokeui-helper/helper-key
head -c 32 /dev/urandom | base64 | sudo tee /etc/bespokeui-helper/helper-key >/dev/null
```

**3. Turn it on in the service file.** In `/etc/systemd/system/bespokeui-helper.service`,
take the `#` off these two lines, and put your TV's address in the second. The second line
makes the helper answer only the TV, and the Pi itself at `127.0.0.1`:

```ini
LoadCredential=helper-key:/etc/bespokeui-helper/helper-key
Environment=BESPOKEUI_ALLOW=192.168.1.20
```

Then restart it, and check the log says so:

```sh
sudo systemctl daemon-reload && sudo systemctl restart bespokeui-helper
journalctl -u bespokeui-helper -n 3    # "answers sealed, for 1 address(es) only"
```

**4. Narrow the firewall to the TV,** in place of the whole network:

```sh
sudo ufw allow from 192.168.1.20 to any port 8099 proto tcp comment 'BespokeUI helper - TV only'
sudo ufw delete allow from 192.168.1.0/24 to any port 8099 proto tcp
```

**5. Give the launcher the same key.** Show it once on the Pi with
`sudo cat /etc/bespokeui-helper/helper-key`, and copy it into `launcher/config.js`:

```js
helperKey: 'the 44 characters from the Pi',
```

Put it in `config.js` only, never in the Glasshouse dashboard, and don't paste it anywhere
else. Then build and install the launcher again ([INSTALL.md](INSTALL.md)).

**6. Set a Glasshouse token.** This one matters. Without a token, Glasshouse lets any
device on your network read the launcher's files, `config.js` and its key included. With
one, only the TV itself and whoever has the token can. On the TV, in
`/var/lib/tvweb/config.json`, set a long random `token` (see Glasshouse's
[security notes](https://github.com/rorygallagher2024/glasshouse/blob/main/docs/SECURITY.md)),
then restart Glasshouse or the TV. Phones and browsers then open the dashboard with
`?k=` and the token once, or by scanning the TV app's pairing code.

**7. Check it.** With the TV-only lock on, ask from the Pi itself, at `127.0.0.1`:

```sh
curl -s http://127.0.0.1:8099/           # "sealed": true
curl -s http://127.0.0.1:8099/pihole     # refused: the answer needs the launcher's key
```

On the TV, the Nest and Pi-hole widgets fill in as before. If they don't, the TV's log says
why ([TROUBLESHOOTING.md](TROUBLESHOOTING.md)): most often the two keys differ.

To change the key, repeat steps 2 and 5. To stop sealing, put the `#` back on both lines in
step 3, restart the helper, and set `helperKey: null` in `config.js`.

## Check it

```sh
curl -s http://192.168.1.10:8099/pihole
curl -s http://192.168.1.10:8099/indoor
journalctl -u bespokeui-helper -n 20
```

If something's off, see [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

## Remove it

```sh
sudo systemctl disable --now bespokeui-helper
sudo rm /etc/systemd/system/bespokeui-helper.service && sudo systemctl daemon-reload
sudo rm -r /opt/bespokeui-helper /etc/bespokeui-helper
sudo ufw delete allow from 192.168.1.0/24 to any port 8099 proto tcp
sudo ufw delete allow from 192.168.1.20 to any port 8099 proto tcp   # if you sealed it
# The Matter part:
sudo systemctl disable --now matter-server && sudo rm /etc/systemd/system/matter-server.service
sudo rm -r /opt/matter-server /var/lib/matter-server && sudo userdel matter-server
sudo rm /etc/NetworkManager/dispatcher.d/90-nest-neighbor
sudo ufw delete allow from fe80::/10 to any port 5540 proto udp
sudo ufw delete allow from fe80::/10 to any port 5353 proto udp
```
