# webhook ![build-status][badge]

<img src="https://github.com/adnanh/webhook/raw/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/logo/logo-128x128.png" alt="" width="80" align="right">

[webhook][w] is a small server, written in Go, that runs a command on your machine when an HTTP request arrives. You choose the URL, the command, the request data it gets and the rules a request must satisfy.

For example, it can redeploy your staging server when you push to the master branch on GitHub or Bitbucket:

<!-- md-viz:start:idea -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/idea-dark.svg">
  <img src="docs/images/idea.svg" width="640" alt="A push to master runs redeploy.sh with the commit id, a push to dev runs nothing. Two pushes are sent to http://yourserver:9000/hooks/redeploy-webhook. The hook has the rule &quot;only master&quot;. Commit a1b2c3d on master passes and webhook runs redeploy.sh a1b2c3d. Commit e4f5a6b on dev is stopped and no command runs">
</picture>
<!-- md-viz:end:idea -->

[Getting started](#getting-started) · [What else it can do](#what-else-it-can-do) · [Installation](#installation) · [Configuration](#configuration) · [Examples](#examples) · [Need help?](#need-help)

## Getting started

1. **Install webhook.** On Debian or Ubuntu as below, or [another way](#installation).

   ```sh
   sudo apt-get install webhook
   ```

2. **Describe the hook** in a file named `hooks.json`. The script must exist, be executable and start with `#!/bin/sh`; the working directory must exist too.

   ```json
   [
     {
       "id": "redeploy-webhook",
       "execute-command": "/var/scripts/redeploy.sh",
       "command-working-directory": "/var/webhook",
       "response-message": "Redeploying.",
       "pass-arguments-to-command": [
         { "source": "payload", "name": "head_commit.id" }
       ],
       "trigger-rule": {
         "match": {
           "type": "value",
           "value": "refs/heads/master",
           "parameter": { "source": "payload", "name": "ref" }
         }
       }
     }
   ]
   ```

3. **Start the server.** It listens on port 9000.

   ```sh
   webhook -hooks hooks.json -verbose
   ```

4. **Send a test push** from a second terminal. The answer is `Redeploying.` With another branch it is `Hook rules were not satisfied.`

   ```sh
   curl -H "Content-Type: application/json" \
     -d '{"ref": "refs/heads/master", "head_commit": {"id": "a1b2c3d"}}' \
     http://localhost:9000/hooks/redeploy-webhook
   ```

> [!WARNING]
> This hook has no secret yet: anyone who knows the URL can send such a request and run your command. Before you open the port, add a rule that checks a secret. The [GitHub example](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Examples.md#incoming-github-webhook) shows it complete.

## What else it can do

| You want to | You use |
|---|---|
| start from a ready hook for GitHub, GitLab, Bitbucket, Gitea, Slack and others | [Hook examples](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Examples.md) |
| accept only signed requests, some IP addresses or some values | `trigger-rule`, [Hook rules](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Rules.md) |
| give request data to the command | [arguments, environment or files](#pass-request-data-to-the-command) |
| send the output of the command back, for example to Slack or Mattermost | `include-command-output-in-response`, [Hook definition](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Definition.md) |
| reload the hooks when the file changes | `-hotreload`, [Parameters](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Webhook-Parameters.md) |
| read secrets from the environment or a file | `-template`, [Templates](#templates) |
| serve HTTPS | `-secure`, [Using HTTPS](#using-https) |
| run behind Apache httpd or Nginx | `-socket` or a port, [Reverse proxy](#running-behind-a-reverse-proxy) |
| set CORS headers | `-header`, [CORS headers](#cors-headers) |
| receive forms with files | [Multipart form data](#multipart-form-data) |
| start it with systemd or Docker | [systemd](#running-under-systemd), [Docker](#docker) |

webhook aims to do nothing more than receive the request, parse it, check the rules and run the command. Everything else is the responsibility of the command's author.

## Installation

| System | How |
|---|---|
| Ubuntu 17.04 or later | `sudo apt-get install webhook` (community package) |
| Debian "stretch" or later | `sudo apt-get install webhook` ([community package](https://packages.debian.org/sid/webhook), thanks [@freeekanayaka](https://github.com/freeekanayaka)) |
| FreeBSD | `pkg install webhook` |
| Linux with Snap | [Snap Store](https://snapcraft.io/webhook) |
| Any other | [Prebuilt binaries](https://github.com/adnanh/webhook/releases) for different architectures |

### Building from source

You need [Go](http://golang.org/doc/install) 1.21 or newer. In a clone of this repository, run:

```sh
go build github.com/adnanh/webhook
```

## Configuration

A configuration file holds a list of hooks, in JSON or YAML. Each hook needs an `id` and an `execute-command`; everything else is optional. The `id` becomes the end of the URL:

```http
http://yourserver:9000/hooks/redeploy-webhook
```

- [Hook definition](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Definition.md): all properties of a hook.
- [Hook rules](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Rules.md): all rules for `trigger-rule`. Without a rule, every GET or POST request to the URL runs the command.
- [Parameters](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Webhook-Parameters.md): IP address, port, logging and all other options of the server.

<details>
<summary>The hook from above in YAML</summary>

```yaml
- id: redeploy-webhook
  execute-command: "/var/scripts/redeploy.sh"
  command-working-directory: "/var/webhook"
  response-message: "Redeploying."
  pass-arguments-to-command:
    - source: payload
      name: head_commit.id
  trigger-rule:
    match:
      type: value
      value: refs/heads/master
      parameter:
        source: payload
        name: ref
```

</details>

### Pass request data to the command

A value can come from a header, the query of the URL, the payload or the request itself ([how to name it](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Referencing-Request-Values.md)). The command can get it in three ways:

| Property of the hook | What the command gets |
|---|---|
| `pass-arguments-to-command` | an argument: `redeploy.sh a1b2c3d` |
| `pass-environment-to-command` | a variable: `COMMIT=a1b2c3d` with `"envname": "COMMIT"` |
| `pass-file-to-command` | a temporary file, with its path in a variable |

### Multipart form data

Support for multipart forms is limited:

| Part of the form | What happens |
|---|---|
| value | added to the `payload`; read as JSON if named in `parse-parameters-as-json` |
| file with `Content-Type: application/json`, or named in `parse-parameters-as-json` | read as JSON and added to the `payload` |
| any other file | ignored |

### Templates

With `-template`, webhook reads the configuration file as a Go template. See [Templates](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Templates.md).

## Running the server

### Using HTTPS

webhook serves HTTP by default. For HTTPS, give it a certificate and the matching private key:

```sh
webhook -hooks hooks.json -secure -cert /path/to/cert.pem -key /path/to/key.pem
```

- If a certificate authority signed the certificate, the cert file is the server's certificate followed by the CA's certificate.
- `-tls-min-version` and `-cipher-suites` select the TLS version and the cipher suites. `-list-cipher-suites` lists the available ones and can be combined with `-tls-min-version`.

### Running behind a reverse proxy

[Apache httpd](https://httpd.apache.org), [Nginx](https://nginx.org) or another web server can forward requests for a host name or sub-path to webhook. Let webhook listen on a TCP port, or on a Unix domain socket with `-socket`.

> [!IMPORTANT]
> Behind a proxy the [`ip-whitelist`](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Rules.md#match-whitelisted-ip-range) rule does not work as expected: it checks the address of the _proxy_, not of the _client_. Restrict client addresses in the proxy.

### CORS headers

`-header name=value` adds a header to each response. Repeat it for more headers.

### Running under `systemd`

webhook supports _socket activation_: launched from a [systemd](https://systemd.io) socket, it uses that socket instead of opening its own port. See [the systemd page](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Systemd-Activation.md).

### Docker

Use one of these images, or create your own (please read [this discussion](https://github.com/adnanh/webhook/issues/63) first):

- [almir/webhook](https://github.com/almir/docker-webhook)
- [roxedus/webhook](https://github.com/Roxedus/docker-webhook)
- [thecatlady/webhook](https://github.com/thecatlady/docker-webhook)
- [lwlook/webhook](https://hub.docker.com/r/lwlook/webhook), which has direct access to the Docker host

## Examples

[Hook examples](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Examples.md) has complete hooks for many services. The [webhook-contrib][wc] repository collects tools and helpers from the community.

### Guides featuring webhook

<details>
<summary>18 guides: deploy from GitHub or GitLab, Ansible AWX, JIRA, Kubernetes, a vacuum cleaner</summary>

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

Want to add your own? Open an issue or create a PR :-)

## Need help?

Check the [existing issues](https://github.com/adnanh/webhook/issues) to see if someone else had the same problem, or [open a new one](https://github.com/adnanh/webhook/issues/new).

## Not what you're looking for?

<a href="https://www.hookdoo.com/?github"><img src="https://hookdoo.com/img/Hookdoo_Logo_1.png" height="48" alt="hookdoo"></a>

Scriptable webhook gateway to safely run your custom builds, deploys, and proxy scripts on your servers.

<picture><source media="(prefers-color-scheme: dark)" srcset="https://github.com/adnanh/webhook/raw/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/images/hookdeck-white.svg"><img height="36" alt="hookdeck" src="https://github.com/adnanh/webhook/raw/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/images/hookdeck-black.svg"></picture>

An event gateway to reliably ingest, verify, queue, transform, filter, inspect, monitor, and replay webhooks.

## Support active development

### Sponsors

<a href="https://www.digitalocean.com/?ref=webhook"><img src="http://www.hajdarevic.net/DO_Logo_Horizontal_Blue.png" alt="DigitalOcean" width="250"></a>

[DigitalOcean](https://www.digitalocean.com/?ref=webhook) is a simple and robust cloud computing platform, designed for developers.

<a href="https://www.browserstack.com/?ref=webhook"><img src="http://www.hajdarevic.net/browserstack.svg" alt="BrowserStack" width="250"></a>

[BrowserStack](https://www.browserstack.com/?ref=webhook) is a cloud-based cross-browser testing tool that enables developers to test their websites across various browsers on different operating systems and mobile devices, without requiring users to install virtual machines, devices or emulators.

Support this project by becoming a sponsor. Your logo will show up here with a link to your website.

<a href="https://opencollective.com/webhook/sponsor/0/website" target="_blank"><img src="https://opencollective.com/webhook/sponsor/0/avatar.svg" alt="Sponsor 0"></a>
<a href="https://opencollective.com/webhook/sponsor/1/website" target="_blank"><img src="https://opencollective.com/webhook/sponsor/1/avatar.svg" alt="Sponsor 1"></a>
<a href="https://opencollective.com/webhook/sponsor/2/website" target="_blank"><img src="https://opencollective.com/webhook/sponsor/2/avatar.svg" alt="Sponsor 2"></a>
<a href="https://opencollective.com/webhook/sponsor/3/website" target="_blank"><img src="https://opencollective.com/webhook/sponsor/3/avatar.svg" alt="Sponsor 3"></a>
<a href="https://opencollective.com/webhook/sponsor/4/website" target="_blank"><img src="https://opencollective.com/webhook/sponsor/4/avatar.svg" alt="Sponsor 4"></a>
<a href="https://opencollective.com/webhook/sponsor/5/website" target="_blank"><img src="https://opencollective.com/webhook/sponsor/5/avatar.svg" alt="Sponsor 5"></a>
<a href="https://opencollective.com/webhook/sponsor/6/website" target="_blank"><img src="https://opencollective.com/webhook/sponsor/6/avatar.svg" alt="Sponsor 6"></a>
<a href="https://opencollective.com/webhook/sponsor/7/website" target="_blank"><img src="https://opencollective.com/webhook/sponsor/7/avatar.svg" alt="Sponsor 7"></a>
<a href="https://opencollective.com/webhook/sponsor/8/website" target="_blank"><img src="https://opencollective.com/webhook/sponsor/8/avatar.svg" alt="Sponsor 8"></a>
<a href="https://opencollective.com/webhook/sponsor/9/website" target="_blank"><img src="https://opencollective.com/webhook/sponsor/9/avatar.svg" alt="Sponsor 9"></a>

### By contributing

This project exists thanks to all the people who [contribute](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/CONTRIBUTING.md).

<a href="https://github.com/adnanh/webhook/graphs/contributors"><img src="https://opencollective.com/webhook/contributors.svg?width=890" alt="Contributors"></a>

### By giving money

[OpenCollective Backer](https://opencollective.com/webhook#backer) · [OpenCollective Sponsor](https://opencollective.com/webhook#sponsor) · [PayPal](https://paypal.me/hookdoo) · [Patreon](https://www.patreon.com/webhook)

Thank you to all our backers!

<a href="https://opencollective.com/webhook#backers" target="_blank"><img src="https://opencollective.com/webhook/backers.svg?width=890" alt="Backers"></a>

## License

[MIT](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/LICENSE), Copyright (c) 2015 Adnan Hajdarevic <adnanh@gmail.com>

[w]: https://github.com/adnanh/webhook
[wc]: https://github.com/adnanh/webhook-contrib
[badge]: https://github.com/adnanh/webhook/workflows/build/badge.svg
