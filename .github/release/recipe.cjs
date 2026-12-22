'use strict';

// What is special to this repository. release.cjs does the rest. See docs/releasing.md.
const version = text => JSON.parse(text).version;
const PLUGIN = 'plugins/md-viz';

module.exports = {
  branch: 'main',
  versionFile: `${PLUGIN}/plugin.json`,
  readVersion: version,
  versions: read => ({
    [`${PLUGIN}/.claude-plugin/plugin.json`]: version(read(`${PLUGIN}/.claude-plugin/plugin.json`)),
    [`${PLUGIN}/.codex-plugin/plugin.json`]: version(read(`${PLUGIN}/.codex-plugin/plugin.json`)),
    '.claude-plugin/marketplace.json': version(JSON.stringify(JSON.parse(read('.claude-plugin/marketplace.json')).plugins[0])),
    'README.md install tag': read('README.md').match(/md-viz\/tree\/v([^/]+)\/plugins/)?.[1],
    'README.ko.md install tag': read('README.ko.md').match(/md-viz\/tree\/v([^/]+)\/plugins/)?.[1],
  }),
  checks: [{ workflow: 'ci.yml' }],
  wait: 40,
  titleInBody: false,
  assets: v => [`md-viz-plugin-${v}.zip`, 'SHA256SUMS.txt'],
  build({ out, version: v, run }) {
    run('python3', ['-B', 'tools/build_release_zip.py', '--version', v, '--out', out], { SOURCE_DATE_EPOCH: undefined });
  },
  baseline: { tag: 'v0.5.0' },
};
