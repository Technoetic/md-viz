# webhook ![build status][badge]

<img src="https://github.com/adnanh/webhook/raw/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/logo/logo-128x128.png" alt="" width="72" align="right">

[webhook][w] is a lightweight, configurable tool written in Go that runs commands on your server when an HTTP request arrives. You define HTTP endpoints (hooks), the command behind each one, and the rules a request must satisfy.

For example, redeploy your project on the staging server whenever you push to its master branch on GitHub or Bitbucket, or run a command from Slack or Mattermost and send the result back to the channel.

<!-- md-viz:start:idea -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/request-to-command-dark.svg">
  <img src="images/request-to-command.svg" width="640" alt="How one HTTP request becomes one command. The request /hooks/redeploy-webhook?token=s3cret&amp;branch=master picks the hook redeploy-webhook, passes its rule and runs /var/scripts/redeploy.sh with the argument master. The same request with token=guess runs nothing and is answered with: Hook rules were not satisfied">
</picture>
<!-- md-viz:end:idea -->

[Getting started](#getting-started) · [What else it can do](#what-else-it-can-do) · [Examples](#examples) · [Need help?](#need-help) · [Alternatives](#not-what-youre-looking-for) · [Support the project](#support-active-development)

# Getting started

These steps set up the hook in the picture.

1. **[Install webhook](#installation)**, for example with `sudo apt-get install webhook`.

2. **Describe the hook** in a file named `hooks.json`:

   ```json
   [
     {
       "id": "redeploy-webhook",
       "execute-command": "/var/scripts/redeploy.sh",
       "command-working-directory": "/var/webhook",
       "pass-arguments-to-command": [
         { "source": "url", "name": "branch" }
       ],
       "trigger-rule": {
         "match": {
           "type": "value",
           "value": "s3cret",
           "parameter": { "source": "url", "name": "token" }
         }
       }
     }
   ]
   ```

   The script and the working directory are yours. Make sure that the script is executable and starts with `#!/bin/sh`.

3. **Start webhook.** It listens on port 9000. If you built it or downloaded a binary, write the path to it, such as `./webhook`.

   ```sh
   webhook -hooks hooks.json -verbose
   ```

4. **Send a request** by GET or POST from a second terminal. From another machine, use `http://yourserver:9000/…`. The log of webhook shows the output of your script.

   ```sh
   curl "http://localhost:9000/hooks/redeploy-webhook?token=s3cret&branch=master"
   ```

> [!CAUTION]
> Without a `trigger-rule`, anyone who knows the endpoint can run your command. A token in the URL is enough for a first try, but not recommended in production: check a signature instead, as in the [GitHub example](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Examples.md#incoming-github-webhook).

<details>
<summary>The same hook in YAML (<code>hooks.yaml</code>)</summary>

```yaml
- id: redeploy-webhook
  execute-command: "/var/scripts/redeploy.sh"
  command-working-directory: "/var/webhook"
  pass-arguments-to-command:
    - source: url
      name: branch
  trigger-rule:
    match:
      type: value
      value: s3cret
      parameter:
        source: url
        name: token
```

</details>

## What else it can do

| You want to | You use |
|---|---|
| [Connect GitHub, GitLab, Bitbucket, Gitea or Slack](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Examples.md) | a ready example |
| [Decide which requests may run the command](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Rules.md) | `trigger-rule` |
| [Pass headers, query or payload values on](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Referencing-Request-Values.md) | `pass-arguments-to-command`, `pass-environment-to-command` |
| [Answer with the output of the command](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Definition.md) | `include-command-output-in-response` |
| [Change address or port, reload hooks on change](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Webhook-Parameters.md) | `-ip`, `-port`, `-hotreload` |
| [Accept forms and uploaded JSON files](#multipart-form-data) | `parse-parameters-as-json` |
| [Fill the hooks file from a template](#templates) | `-template` |
| [Serve HTTPS](#using-https) | `-secure`, `-cert`, `-key` |
| [Run behind Apache or Nginx](#running-behind-a-reverse-proxy) | `-socket` or a port |
| [Set CORS headers](#cors-headers) | `-header name=value` |
| [Start through systemd](#running-under-systemd) | socket activation |
| [Run in Docker](#docker) | a community image |

All settings: [hook properties](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Definition.md) and [command line parameters](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Webhook-Parameters.md).

webhook aims to do nothing more than receive the request, parse it, check the rules and pass the arguments to the command, on the command line or in environment variables. Everything else is the responsibility of the command's author.

## Installation

| System | How |
|---|---|
| Ubuntu 17.04 or later | `sudo apt-get install webhook` |
| Debian "stretch" or later | `sudo apt-get install webhook` |
| FreeBSD | `pkg install webhook` |
| Linux with Snap | [Snap Store](https://snapcraft.io/webhook) |
| Other systems | [Prebuilt binaries](https://github.com/adnanh/webhook/releases) |

The Ubuntu and [Debian](https://packages.debian.org/sid/webhook) packages are maintained by the community (thanks [@freeekanayaka](https://github.com/freeekanayaka)).

### Building from source

With [Go](http://golang.org/doc/install) 1.21 or newer, this builds the latest version as `./webhook`:

```sh
git clone https://github.com/adnanh/webhook
cd webhook
go build
```

## Multipart Form Data

Support for multipart form data is limited:

| Part of the form | What happens |
|---|---|
| Value | Added to the `payload` scope. With `parse-parameters-as-json` it is parsed as JSON |
| File with the `Content-Type` `application/json`, or named in `parse-parameters-as-json` | Parsed as JSON and added to `payload` |
| Any other file | Ignored |

## Templates

With `-template`, webhook parses the hooks file as a Go template. See the [Templates page](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Templates.md).

## Using HTTPS

webhook serves plain HTTP by default. For HTTPS, give it a certificate and the matching private key:

```sh
webhook -hooks hooks.json -secure -cert /path/to/cert.pem -key /path/to/key.pem
```

- If a certificate authority signed the certificate, the cert file is the server's certificate followed by the CA's certificate.
- `-tls-min-version` and `-cipher-suites` select the TLS version and the cipher suites.
- `-list-cipher-suites` lists the available suites and can be combined with `-tls-min-version`.

## Running behind a reverse proxy

A web server such as [Apache httpd](https://httpd.apache.org) or [Nginx](https://nginx.org) can accept the requests and forward them to webhook. Let webhook listen on a TCP port or on a Unix domain socket (`-socket`), and let the proxy send a host name or sub-path there.

> [!WARNING]
> Behind a proxy, the [`ip-whitelist`](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Rules.md#match-whitelisted-ip-range) rule does not work as expected: it sees the address of the _proxy_, not of the _client_. Restrict client IPs in the proxy.

## CORS Headers

Start webhook with `-header name=value` to return that header with each response.

## Running under `systemd`

On platforms that use [systemd](https://systemd.io), webhook supports _socket activation_: launched from a systemd-managed socket, it uses that socket instead of opening its own port. See [the systemd page](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Systemd-Activation.md).

## Docker

Use one of these community images, or create your own (please read [this discussion](https://github.com/adnanh/webhook/issues/63) first):

- [almir/webhook](https://github.com/almir/docker-webhook)
- [roxedus/webhook](https://github.com/Roxedus/docker-webhook)
- [thecatlady/webhook](https://github.com/thecatlady/docker-webhook)
- [lwlook/webhook](https://hub.docker.com/r/lwlook/webhook): allows direct access to the Docker host

## Examples

The [Hook examples page](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/docs/Hook-Examples.md) has complete hooks for many services.

### Guides featuring webhook

<details>
<summary>18 guides and videos by users</summary>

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

The [webhook-contrib][wc] repository collects tools and helpers contributed by the webhook community.

## Need help?

Look through the [existing issues](https://github.com/adnanh/webhook/issues) or [open a new one](https://github.com/adnanh/webhook/issues/new).

## Not what you're looking for?

- <a href="https://www.hookdoo.com/?github"><img src="https://hookdoo.com/img/Hookdoo_Logo_1.png" height="36" alt="hookdoo"></a><br>
  Scriptable webhook gateway to safely run your custom builds, deploys, and proxy scripts on your servers.
- <picture><source media="(prefers-color-scheme: dark)" srcset="https://github.com/adnanh/webhook/raw/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/images/hookdeck-white.svg"><img height="28" alt="hookdeck" src="https://github.com/adnanh/webhook/raw/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/images/hookdeck-black.svg"></picture><br>
  An event gateway to reliably ingest, verify, queue, transform, filter, inspect, monitor, and replay webhooks.

# Support active development

## Sponsors

<a href="https://www.digitalocean.com/?ref=webhook"><img src="http://www.hajdarevic.net/DO_Logo_Horizontal_Blue.png" alt="DigitalOcean" width="200"></a>

[DigitalOcean](https://www.digitalocean.com/?ref=webhook) is a simple and robust cloud computing platform, designed for developers.

<a href="https://www.browserstack.com/?ref=webhook"><img src="http://www.hajdarevic.net/browserstack.svg" alt="BrowserStack" width="200"></a>

[BrowserStack](https://www.browserstack.com/?ref=webhook) is a cloud-based cross-browser testing tool that enables developers to test their websites across various browsers on different operating systems and mobile devices, without requiring users to install virtual machines, devices or emulators.

Become a sponsor, and your logo will show up here with a link to your website.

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

<a href="https://github.com/adnanh/webhook/graphs/contributors"><img src="https://opencollective.com/webhook/contributors.svg?width=890" alt="Contributors to webhook"></a>

## By giving money

[OpenCollective Backer](https://opencollective.com/webhook#backer) · [OpenCollective Sponsor](https://opencollective.com/webhook#sponsor) · [PayPal](https://paypal.me/hookdoo) · [Patreon](https://www.patreon.com/webhook)

Thank you to all our backers!

<a href="https://opencollective.com/webhook#backers" target="_blank"><img src="https://opencollective.com/webhook/backers.svg?width=890" alt="Backers of webhook"></a>

# License

[MIT](https://github.com/adnanh/webhook/blob/2bbdeb9f90b5f98c7b7b8976881efd6da9f69571/LICENSE), Copyright (c) 2015 Adnan Hajdarevic <adnanh@gmail.com>

[w]: https://github.com/adnanh/webhook
[wc]: https://github.com/adnanh/webhook-contrib
[badge]: https://github.com/adnanh/webhook/workflows/build/badge.svg
