# Contributing

Bug reports, ideas and pull requests are all welcome.

**Reporting a problem.** Open an issue with your TV's model and webOS version, what you
expected and what happened. If it's the Nest or Pi-hole widget, include any error code and
what `curl http://<pi-ip>:8099/indoor` (or `/pihole`) returns, with personal details removed.

**Sending a change.**

1. Keep it small and about one thing.
2. Stick to ES5 JavaScript and old-browser CSS, and run
   `py scripts/check-es5.py launcher/index.html` ([why](docs/DEVELOPING.md#the-one-rule-it-runs-on-a-2014-browser)).
3. Try it in the preview (`py dev/serve.py`), and on a TV if you have one. Say in the pull
   request which you tested on.
4. Don't commit your own `launcher/config.js`, pictures you don't have the rights to, or
   anything from `dev/snapshot/`.
5. Add yourself to [CONTRIBUTORS.md](CONTRIBUTORS.md).

By sending a contribution, you agree it's licensed under the project's
[Apache 2.0 license](LICENSE).
