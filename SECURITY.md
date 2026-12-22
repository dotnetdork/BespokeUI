# Security

BespokeUI runs on rooted TVs and can talk to devices on your home network, so security and privacy problems matter. Examples: something that sends your location or other data off the TV unencrypted, a way for a web page, a weather reply or a helper reply to run code in the launcher, or a way the Pi helper could be used by someone else on the network.

## What to know about the Pi helper

The Nest and Pi-hole numbers come from the Pi helper over your home network. By default
they travel as plain text, so another device on the network could read them or send the
TV made-up ones. [Sealing the answers](docs/HELPER.md#seal-the-answers) encrypts them with a
key the Pi and the launcher share, and the launcher then refuses anything else. That key
sits in the launcher's `config.js`, so set a Glasshouse token too: without one, Glasshouse
lets any device on the network read the launcher's files.

## Reporting a problem

Please report it privately, not in a public issue:

1. Open the repository's [Security tab](https://github.com/dotnetdork/BespokeUI/security).
2. Choose **Report a vulnerability** and describe the problem and how to reproduce it.

Only the maintainer can see the report. You'll get a reply there, and the fix and a credit (if you'd like one) will go in the release notes.

## Supported versions

Fixes go into the newest release only. Glasshouse's Community catalog is updated to that release.

## Out of scope

Rooting the TV, the Homebrew Channel and Glasshouse are separate projects. Please report problems in them to those projects.
