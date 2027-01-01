#!/bin/sh
# Downloads Bloodsaw into this folder, and checks that it arrived whole. It needs no administrator.
#   curl -fsSL https://raw.githubusercontent.com/advany/bloodsaw/main/install.sh | sh
set -eu
repo=advany/bloodsaw
build="You can build it yourself: https://github.com/$repo/blob/main/docs/build.md"
case "$(uname -s) $(uname -m)" in
  "Darwin arm64") name=bloodsaw-macos-arm64 ;;
  "Linux x86_64") name=bloodsaw-linux-x64 ;;
  "Linux aarch64" | "Linux arm64") name=bloodsaw-linux-arm64 ;;
  *) echo "There is no ready-made Bloodsaw for $(uname -s) on $(uname -m). $build" >&2; exit 1 ;;
esac
from="https://github.com/$repo/releases/${BLOODSAW_VERSION:+download/v}${BLOODSAW_VERSION:-latest/download}"
temp=$(mktemp -d); trap 'rm -rf "$temp" ./.bloodsaw-new' EXIT
curl -fsSL "$from/$name.tar.gz" -o "$temp/$name.tar.gz"
curl -fsSL "$from/SHA256SUMS" -o "$temp/SHA256SUMS"
want=$(grep " $name.tar.gz\$" "$temp/SHA256SUMS" | cut -d' ' -f1)
if command -v sha256sum >/dev/null 2>&1; then got=$(sha256sum "$temp/$name.tar.gz"); else got=$(shasum -a 256 "$temp/$name.tar.gz"); fi
[ -n "$want" ] && [ "${got%% *}" = "$want" ] || { echo "The download is damaged. Try again." >&2; exit 1; }
tar xzf "$temp/$name.tar.gz" -C "$temp"
mv "$temp/$name/bloodsaw" ./.bloodsaw-new
# An older one stays in its place if this one can't run here.
version=$(./.bloodsaw-new --version 2>/dev/null) || { echo "Bloodsaw doesn't start on this system. It needs macOS 15, or Linux with glibc 2.34, such as Ubuntu 22.04 or Debian 12, or newer. $build" >&2; exit 1; }
mv ./.bloodsaw-new ./bloodsaw
echo "Here is $version. Look around first:

  ./bloodsaw demo

Or start with your own logs:

  ./bloodsaw"
