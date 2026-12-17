# Troubleshooting

## Error codes

These show in orange in the Nest widget's top line.

### Error: NEST-1

The thermostat answered, but its reading didn't include a mode (Heat, Cool and so on). This
usually clears up on its own on the next reading, about 30 seconds later. If it stays:

1. On the Pi, run `curl -s http://<pi-ip>:8099/indoor` and look for `mode` or `modeRaw`.
2. If neither is there, the Matter server isn't getting the thermostat's mode. Restart it
   with `sudo systemctl restart matter-server` and check its log with
   `journalctl -u matter-server -n 50`.
3. If you see `modeRaw` instead, the helper is older than the launcher and doesn't know
   about NEST-2 yet. Copy the newer `helper/bespokeui-helper.py` to the Pi
   ([HELPER.md](HELPER.md#install-the-helper)).

### Error: NEST-2

The thermostat reported a mode the helper doesn't have a name for. Run
`curl -s http://<pi-ip>:8099/indoor`; the number after `modeRaw` is that mode. Add it to
`SYSTEM_MODE` near the top of `helper/bespokeui-helper.py`, using one of the names the
launcher knows (`off`, `heat`, `cool`, `heatcool`), copy the file to the Pi and run
`sudo systemctl restart bespokeui-helper`. Please also open an issue with the number and what
the thermostat was doing, so it can be added for everyone.

## The Nest or Pi-hole widget

**"Nest isn't answering" or "Pi-hole isn't answering."** The launcher hasn't had a good
reading in 30 minutes. Check, in order:

1. The helper is running: `systemctl status bespokeui-helper` on the Pi.
2. The TV can reach it. From a computer on the same network, open
   `http://<pi-ip>:8099/pihole`. If that doesn't load, check the firewall rule in
   [HELPER.md](HELPER.md#install-the-helper).
3. What the helper says. An answer of `503` with `Pi-hole not readable` usually means the
   app password is wrong or missing; set it again ([HELPER.md](HELPER.md#pi-hole)).
   `Nest not readable` means the Matter server can't reach the thermostat; see
   [If the Pi can't reach the Nest](HELPER.md#if-the-pi-cant-reach-the-nest).
4. The address in `launcher/config.js` matches the Pi, and you built and uploaded again
   after changing it.

**The top line says "12 min ago" or similar.** The last reading is more than 10 minutes old.
The widget keeps showing it, with its age, until 30 minutes have passed. This is normal
during a short network blip.

**The widget doesn't show at all.** It's off in Settings, or `indoor` / `pihole` is `null`
in `launcher/config.js`.

**Pi-hole shows "Blocking: Off" in orange.** Pi-hole's blocking is switched off. That's
Pi-hole telling you, not a BespokeUI problem; turn blocking back on in Pi-hole.

## Weather

**The weather doesn't match Open-Meteo's, or shows no high and low.** When Open-Meteo can't
be reached, or `place` in `launcher/config.js` has no latitude and longitude, the launcher
shows Glasshouse's own weather instead, which has less detail and no C or F after the
degree sign. Check the coordinates and that the TV can reach the internet. It tries
Open-Meteo again after 10 minutes, and keeps its last reading up for up to 2 hours
meanwhile. On webOS 3 and some 4 TVs, Open-Meteo works only with `plainHttp: true` in
`place` (see [INSTALL.md](INSTALL.md)).

## The launcher

**It doesn't come up when I press Home.** In Glasshouse's dashboard, go to Home, then
Launcher, and make sure the custom launcher is chosen.

**A change I made doesn't show.** Build and upload the zip again. If you edited
`launcher/index.html`, run `py scripts/check-es5.py launcher/index.html` first: the TV's
browser is from 2014, and newer JavaScript can stop the whole page from running.
[DEVELOPING.md](DEVELOPING.md) has more.

**An HDMI tile shows the wrong device.** Set it in Settings, Inputs, or in `start` in
`launcher/config.js`.

## The TV

**SSH stops answering ("connection refused") until the TV restarts.** The Homebrew
Channel starts SSH once at boot and never again. `tv/60-ssh-watch` restarts it when it
stops, and records what the TV looked like at that moment. To install it, copy it to
`/var/lib/webosbrew/init.d/60-ssh-watch` on the TV and make it executable
(`chmod +x`). It writes only `/var/lib/webosbrew/ssh-watch.log` and a lock file in
`/tmp`; read the log to see why SSH stopped. To remove it, delete the file and restart the TV. "Timed out"
instead of "refused" means the TV is asleep, not that SSH stopped.
