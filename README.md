# Automatic custom builds for this fork

The default branch, `main`, holds this workflow and the configuration overrides. The `Fork Sync and Custom Build` workflow checks out the current commit of `subframe7536/maple-font:variable` once a day, fast-forwards the fork's `variable` branch to that commit, and builds from the same checkout.

## Set your preferences

Edit [`config.overrides.json`](config.overrides.json), keeping only the settings you want to change. For example:

```json
{
  "formats": ["ttf"],
  "width": "narrow",
  "nerd_font": {
    "enable": true,
    "mono": true
  },
  "feature_freeze": {
    "cv01": "enable"
  }
}
```

The example above demonstrates possible changes.

Objects merge recursively; scalar values and arrays replace the corresponding upstream value. Other upstream settings, including newly added defaults, remain available. Avoid copying the entire upstream configuration or pinning `font_version` unless that is intentional. Removing an override restores the upstream default on the next build. `null` is a literal replacement, not a deletion instruction.

The workflow writes the effective `config.json` into the temporary upstream checkout. It reads CJK base assets through the upstream build's cache logic.

## Activate and download

1. Set `main` as the fork's default branch and initialize the fork's `variable` branch at the upstream commit. Archive the previous fork tip before changing `variable`.
2. Set the repository secret `FORK_SYNC_TOKEN` to a token with write access to this repository's contents and workflow files. Synchronizing `variable` can bring in changes to upstream workflows.
3. Open **Actions → Fork Sync and Custom Build** and run it on `main` for the initial build.
4. Download the font ZIP files from **Releases**, under **Custom fonts**. Custom builds are regular releases marked **Latest**.

The schedule runs once a day at 00:23 UTC (08:23 in China). Changes to `config.overrides.json` on `main` also trigger the workflow. The built-in `GITHUB_TOKEN` authenticates release publication.

## Scoop updates

The [Maple-Mono-NF-CN manifest](https://github.com/Cattle0Horse/apps/blob/main/bucket/Maple-Mono-NF-CN.json) tracks regular published `custom-<40-hex build ID>` releases. Its numeric package version comes from the release publication timestamp; the full Git tag selects the download URL. It reads SHA-256 from the matching GitHub release asset's `digest`, because custom releases do not upload separate `.sha256` files.

When adapting another Scoop manifest, update its version detection, download tag template, and hash source together. The old `v$version` download template does not match the new custom release tags.

## Build records and recovery

- The tag identifies the pair of upstream and fork commit SHAs. A release targets the fork commit and records both SHAs in its notes and in `fork-build.json`. It also includes the effective `config.json` and resolved `build-config.json`.
- A published release marks that pair as successful. Runs skip an already published pair and retry incomplete drafts. Select **force_build** to rebuild a published pair.
- Keep custom commits on `main`. A non-fast-forward update to `variable` stops the workflow before building. Compare the branch tips and resolve the divergence before rerunning.
- Failed builds retain configuration and available feature diagnostics as an Actions artifact for 14 days. Full logs remain in the workflow run.
- The workflow uses the upstream uv lockfile with Python 3.12. FontForge is installed only when the selected Nerd Font configuration requires Font Patcher.

If an upstream configuration change causes validation to fail, update the overrides and rerun the workflow.
