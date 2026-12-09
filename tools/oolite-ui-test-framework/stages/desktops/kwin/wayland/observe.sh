#!/bin/bash
# observe.sh [--wait SECONDS] [--settle SECONDS] [--screenshot PNG] [--window-shot PNG]: the game window on KWin (Wayland), as one JSON line
# (stages/README.md, "observe.sh output"), measured by the probes the tests use here (probes_observe in common/lib.sh).
. "${UITEST_STAGES:?UITEST_STAGES is not set: run stages through \`stage.sh NAME\` inside a test or stages container}/common/lib.sh"
probes_observe "kwin" "kwin:framed,focused x11" "$@"
