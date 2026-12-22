# webhook

<img src="https://github.com/adnanh/webhook/raw/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/logo/logo-128x128.png" alt="webhook logo" width="80" align="right">

[webhook][w] is a small server, written in Go, that runs a command on your machine when an HTTP request arrives. You decide in one file which address runs which command, who may call it and which values from the request the command gets.

Typical uses: redeploy your staging server after a push to GitHub or Bitbucket, or run commands from Slack or Mattermost and send the result back.

<!-- md-viz:start:how-it-works -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/how-it-works-dark.svg">
  <img src="docs/how-it-works.svg" width="640" alt="webhook runs the script for the request with the right secret and refuses the other one. Two requests reach /hooks/redeploy-webhook with branch=main. The one with the header X-Token: mysecret makes webhook run redeploy.sh main on the server. The one without the header runs nothing and gets the answer &quot;Hook rules were not satisfied.&quot;">
</picture>
<!-- md-viz:end:how-it-works -->

[Getting started](#getting-started) · [Options](#what-else-it-can-do) · [Hook examples](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Examples.md) · [Guides](#guides-featuring-webhook) · [Help](#need-help) · [![build status][badge]](https://github.com/adnanh/webhook/actions)

# Getting started

These four steps build the hook in the picture.

**1. Install webhook.** On Ubuntu or Debian (other systems: [Installation](#installation)):

```sh
sudo apt-get install webhook
```

**2. Save this as `hooks.json`.** Choose your own secret.

```json
[
  {
    "id": "redeploy-webhook",
    "execute-command": "/var/scripts/redeploy.sh",
    "command-working-directory": "/var/webhook",
    "response-message": "Redeploying",
    "pass-arguments-to-command": [
      { "source": "url", "name": "branch" }
    ],
    "trigger-rule": {
      "match": {
        "type": "value",
        "value": "mysecret",
        "parameter": { "source": "header", "name": "X-Token" }
      }
    }
  }
]
```

The script and the working directory must exist. The script must be executable and start with `#!/bin/sh`. It gets the branch as `$1`.

**3. Start the server.** It listens on port 9000. If you built webhook yourself, write `/path/to/webhook`.

```sh
webhook -hooks hooks.json -verbose
```

**4. Call the hook**, with GET or POST:

```console
$ curl -H "X-Token: mysecret" "http://yourserver:9000/hooks/redeploy-webhook?branch=main"
Redeploying
$ curl "http://yourserver:9000/hooks/redeploy-webhook?branch=main"
Hook rules were not satisfied.
```

> [!WARNING]
> Without a `trigger-rule`, anyone who knows the address can run your command. Over plain HTTP the secret travels unencrypted, so use [HTTPS](#using-https) outside your own network.

webhook aims to do nothing more than receive the request, parse its headers, payload and query variables, check the rules, and pass the values to the command as arguments or environment variables. Everything else is the responsibility of the command's author.

## What else it can do

| You want | You use |
|---|---|
| Accept only certain senders, branches or signatures | `trigger-rule`: [Hook rules](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Rules.md) |
| Give the command values from the request | `pass-arguments-to-command`, `pass-environment-to-command`: [Request values](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Referencing-Request-Values.md) |
| Set the response, HTTP methods or status codes | [All hook properties](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Definition.md) |
| Copy a hook for GitHub, GitLab, Slack and others | [Hook examples](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Examples.md) |
| Change the address or port, reload hooks by itself | `-ip`, `-port`, `-hotreload`: [All parameters](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Webhook-Parameters.md) |
| Receive forms and files | [Multipart form data](#multipart-form-data) |
| Fill in `hooks.json` at the start | `-template`: [Templates](#templates) |
| Encrypt the connection | `-secure`: [Using HTTPS](#using-https) |
| Run behind Apache or Nginx | `-socket` or a port: [Reverse proxy](#running-behind-a-reverse-proxy) |
| Send CORS headers | `-header`: [CORS headers](#cors-headers) |
| Start with the system or in a container | [systemd](#running-under-systemd), [Docker](#interested-in-running-webhook-inside-of-a-docker-container) |

## Installation

| System | Install with |
|---|---|
| Ubuntu 17.04 or later | `sudo apt-get install webhook` (community package) |
| Debian "stretch" or later | `sudo apt-get install webhook` ([community package](https://packages.debian.org/sid/webhook), thanks [@freeekanayaka](https://github.com/freeekanayaka)) |
| FreeBSD | `pkg install webhook` |
| Linux with Snap | [Snap Store](https://snapcraft.io/webhook) |
| Any other | [Prebuilt binaries](https://github.com/adnanh/webhook/releases) for different architectures |
| From source | `go build github.com/adnanh/webhook` with [Go](http://golang.org/doc/install) 1.21 or newer |

## Configuration

A configuration file is a list of hooks in JSON or YAML. Only `id` and `execute-command` are required; the [Hook definition page](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Definition.md) describes all properties. The `id` becomes the address: `http://yourserver:9000/hooks/<id>`.

<details>
<summary>The same hook as <code>hooks.yaml</code></summary>

```yaml
- id: redeploy-webhook
  execute-command: "/var/scripts/redeploy.sh"
  command-working-directory: "/var/webhook"
  response-message: "Redeploying"
  pass-arguments-to-command:
    - source: url
      name: branch
  trigger-rule:
    match:
      type: value
      value: mysecret
      parameter:
        source: header
        name: X-Token
```

</details>

## Multipart Form Data

webhook has limited support for multipart form data:

| Part of the form | What webhook does |
|---|---|
| Value | Adds it to the `payload`. Parses it as JSON if `parse-parameters-as-json` names it |
| File with the `Content-Type` `application/json` | Parses it as JSON and adds it to the `payload` |
| File named in `parse-parameters-as-json` | The same |
| Any other file | Ignores it |

## Templates

With `-template`, webhook parses the hooks file as a Go template. See the [Templates page](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Templates.md).

## Using HTTPS

webhook serves HTTP by default. For HTTPS, give it a certificate and the matching private key:

```sh
webhook -hooks hooks.json -secure -cert /path/to/cert.pem -key /path/to/key.pem
```

- If a certificate authority signed the certificate, the cert file is the server's certificate followed by the CA's certificate.
- `-tls-min-version` and `-cipher-suites` select the TLS version and the ciphers. `-list-cipher-suites` lists the available ones and can be used with `-tls-min-version`.

## Running behind a reverse proxy

webhook can run behind another web server such as [Apache httpd](https://httpd.apache.org) or [Nginx](https://nginx.org). Let webhook listen on a TCP port or on a Unix domain socket (`-socket`), and configure the proxy to forward a host name or sub-path to it.

> [!IMPORTANT]
> Behind a proxy, the [`ip-whitelist`](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Rules.md#match-whitelisted-ip-range) rule does not work as expected: it checks the address of the _proxy_, not of the _client_. Restrict client addresses in the proxy.

## CORS Headers

Start webhook with `-header name=value` to add a header to each response. Repeat the flag for more headers.

## Running under `systemd`

webhook supports the _socket activation_ of [systemd](https://systemd.io). When it is started from a systemd-managed socket, it uses that socket and opens no port of its own. See [the systemd page](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Systemd-Activation.md).

## Interested in running webhook inside of a Docker container?

Use one of these images, or create your own ([discussion](https://github.com/adnanh/webhook/issues/63)):

- [almir/webhook](https://github.com/almir/docker-webhook)
- [roxedus/webhook](https://github.com/Roxedus/docker-webhook)
- [thecatlady/webhook](https://github.com/thecatlady/docker-webhook)
- [lwlook/webhook](https://hub.docker.com/r/lwlook/webhook): has direct access to the Docker host

## Not what you're looking for?

| Service | What it is |
|---|---|
| <a href="https://www.hookdoo.com/?github"><img src="https://hookdoo.com/img/Hookdoo_Logo_1.png" height="36" alt="hookdoo"></a> | Scriptable webhook gateway to safely run your custom builds, deploys, and proxy scripts on your servers. |
| <picture><source media="(prefers-color-scheme: dark)" srcset="https://github.com/adnanh/webhook/raw/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/images/hookdeck-white.svg"><img height="28" alt="hookdeck" src="https://github.com/adnanh/webhook/raw/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/images/hookdeck-black.svg"></picture> | An event gateway to reliably ingest, verify, queue, transform, filter, inspect, monitor, and replay webhooks. |

## Examples

The [Hook examples page](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Examples.md) has complete hooks for GitHub, Bitbucket, GitLab, Gitea, Slack, JIRA and others.

### Guides featuring webhook

<details>
<summary>18 guides by users, from Node.js deployment to a vacuum cleaner with a button</summary>

- [Plex 2 Telegram](https://gitlab.com/-/snippets/1972594) by [@psyhomb](https://github.com/psyhomb)
- [Webhook & JIRA](https://sites.google.com/site/mrxpalmeiras/more/jira-webhooks) by [@perfecto25](https://github.com/perfecto25)
- [Trigger Ansible AWX job runs on SCM (e.g. git) commit](http://jpmens.net/2017/10/23/trigger-awx-job-runs-on-scm-commit/) by [@jpmens](http://mens.de/)
- [Deploy using GitHub webhooks](https://davidauthier.wearemd.com/blog/deploy-using-github-webhooks.html) by [@awea](https://davidauthier.wearemd.com)
- [Setting up Automatic Deployment and Builds Using Webhooks](https://willbrowning.me/setting-up-automatic-deployment-and-builds-using-webhooks/) by [Will Browning](https://willbrowning.me/about/)
- [Auto deploy your Node.js app on push to GitHub in 3 simple steps](https://webhookrelay.com/blog/2018/07/17/auto-deploy-on-git-push/) by Karolis Rusenas
- [Automate Static Site Deployments with Salt, Git, and Webhooks](https://www.linode.com/docs/applications/configuration-management/automate-a-static-site-deployment-with-salt/) by [Linode](https://www.linode.com)
- [Using Prometheus to Automatically Scale WebLogic Clusters on Kubernetes](https://blogs.oracle.com/weblogicserver/using-prometheus-to-automatically-scale-weblogic-clusters-on-kubernetes-v5) by [Marina Kogan](https://blogs.oracle.com/author/9a4fe754-1cc2-4c64-95fc-360642b62927)
- [Github Pages and Jekyll - A New Platform for LACNIC Labs](https://labs.lacnic.net/a-new-platform-for-lacniclabs/) by [Carlos Martínez Cagnazzo](https://twitter.com/carlosm3011)
- [How to Deploy React Apps Using Webhooks and Integrating Slack on Ubuntu](https://www.alibabacloud.com/blog/how-to-deploy-react-apps-using-webhooks-and-integrating-slack-on-ubuntu_594116) by Arslan Ud Din Shafiq
- [Private webhooks](https://tmertz.com/2018/01/private-webhooks/) by [Thomas](https://tmertz.com)
- [Adventures in webhooks](https://medium.com/@draketech/adventures-in-webhooks-2d6584501c62) by [Drake](https://medium.com/@draketech)
- [GitHub pro tips](http://notes.spencerlyon.com/2016/01/04/github-pro-tips/) by [Spencer Lyon](http://notes.spencerlyon.com/)
- [XiaoMi Vacuum + Amazon Button = Dash Cleaning](https://www.instructables.com/id/XiaoMi-Vacuum-Amazon-Button-Dash-Cleaning/) by [c0mmensal](https://www.instructables.com/member/c0mmensal/)
- [Set up Automated Deployments From Github With Webhook](https://maximorlov.com/automated-deployments-from-github-with-webhook/) by [Maxim Orlov](https://twitter.com/_maximization)
- [Kick Me Now with Webhooks](https://freebsdfoundation.org/kick-me-now-with-webhooks/) By Dave Cottlehuber
- VIDEO: [Gitlab CI/CD configuration using Docker and adnanh/webhook to deploy on VPS - Tutorial #1](https://www.youtube.com/watch?v=Qhn-lXjyrZA&feature=youtu.be) by [Yes! Let's Learn Software Engineering](https://www.youtube.com/channel/UCH4XJf2BZ_52fbf8fOBMF3w)
- [Automatically Updating My Zola Site Using a Webhook](https://osc.garden/blog/updating-site-with-webhook/) by [Óscar Fernández](https://osc.garden/)

</details>

Want to add your own? Open an issue or create a PR.

## Community Contributions

[webhook-contrib][wc] collects tools and helpers from the webhook community.

## Need help?

Look through the [existing issues](https://github.com/adnanh/webhook/issues) or [open a new one](https://github.com/adnanh/webhook/issues/new).

# Support active development

## Sponsors

<a href="https://www.digitalocean.com/?ref=webhook"><img src="http://www.hajdarevic.net/DO_Logo_Horizontal_Blue.png" alt="DigitalOcean" width="250"/></a>

[DigitalOcean](https://www.digitalocean.com/?ref=webhook) is a simple and robust cloud computing platform, designed for developers.

<a href="https://www.browserstack.com/?ref=webhook"><img src="http://www.hajdarevic.net/browserstack.svg" alt="BrowserStack" width="250"/></a>

[BrowserStack](https://www.browserstack.com/?ref=webhook) is a cloud-based cross-browser testing tool that enables developers to test their websites across various browsers on different operating systems and mobile devices, without requiring users to install virtual machines, devices or emulators.

Support this project by becoming a sponsor. Your logo will show up here with a link to your website.

<a href="https://opencollective.com/webhook/sponsor/0/website" target="_blank"><img src="https://opencollective.com/webhook/sponsor/0/avatar.svg" alt="Sponsor 1"></a>
<a href="https://opencollective.com/webhook/sponsor/1/website" target="_blank"><img src="https://opencollective.com/webhook/sponsor/1/avatar.svg" alt="Sponsor 2"></a>
<a href="https://opencollective.com/webhook/sponsor/2/website" target="_blank"><img src="https://opencollective.com/webhook/sponsor/2/avatar.svg" alt="Sponsor 3"></a>
<a href="https://opencollective.com/webhook/sponsor/3/website" target="_blank"><img src="https://opencollective.com/webhook/sponsor/3/avatar.svg" alt="Sponsor 4"></a>
<a href="https://opencollective.com/webhook/sponsor/4/website" target="_blank"><img src="https://opencollective.com/webhook/sponsor/4/avatar.svg" alt="Sponsor 5"></a>
<a href="https://opencollective.com/webhook/sponsor/5/website" target="_blank"><img src="https://opencollective.com/webhook/sponsor/5/avatar.svg" alt="Sponsor 6"></a>
<a href="https://opencollective.com/webhook/sponsor/6/website" target="_blank"><img src="https://opencollective.com/webhook/sponsor/6/avatar.svg" alt="Sponsor 7"></a>
<a href="https://opencollective.com/webhook/sponsor/7/website" target="_blank"><img src="https://opencollective.com/webhook/sponsor/7/avatar.svg" alt="Sponsor 8"></a>
<a href="https://opencollective.com/webhook/sponsor/8/website" target="_blank"><img src="https://opencollective.com/webhook/sponsor/8/avatar.svg" alt="Sponsor 9"></a>
<a href="https://opencollective.com/webhook/sponsor/9/website" target="_blank"><img src="https://opencollective.com/webhook/sponsor/9/avatar.svg" alt="Sponsor 10"></a>

## By contributing

This project exists thanks to all the people who contribute. [Contribute!](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/CONTRIBUTING.md)

<a href="https://github.com/adnanh/webhook/graphs/contributors"><img src="https://opencollective.com/webhook/contributors.svg?width=890" alt="Contributors"></a>

## By giving money

[OpenCollective Backer](https://opencollective.com/webhook#backer) · [OpenCollective Sponsor](https://opencollective.com/webhook#sponsor) · [PayPal](https://paypal.me/hookdoo) · [Patreon](https://www.patreon.com/webhook)

Thank you to all our backers!

<a href="https://opencollective.com/webhook#backers"><img src="https://opencollective.com/webhook/backers.svg?width=890" alt="Backers"></a>

# License

[MIT](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/LICENSE), copyright (c) 2015 Adnan Hajdarevic.

[w]: https://github.com/adnanh/webhook
[wc]: https://github.com/adnanh/webhook-contrib
[badge]: https://github.com/adnanh/webhook/workflows/build/badge.svg
