#!/usr/bin/env bash
# The 3-minute cut — same builder, a different manifest.
#
#   aiv-film [en|cn|ko]
#
# There is no second implementation of the join, the mastering or the segmentation: this
# exports the manifest and hands over to film/build.sh, which joins however many movements
# the manifest lists. The 3:05 cut is four of them.
set -euo pipefail
export AIV_FILM_CONF="${AIV_FILM_CONF:-film-180.conf}"
exec "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/build.sh" "$@"
