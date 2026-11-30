#!/usr/bin/env bash
# Print error IDs taken from the Unix time in seconds.
#
# Usage:
#   error-id.sh        Print one ID. Takes about a second.
#   error-id.sh N      Print N IDs, one per line, in increasing order.
#
# Every ID is a second that the script really watched pass. For a batch, the
# script waits and reads the clock again at chosen seconds inside a window of
# up to 10 seconds. It leaves at least 2 seconds between IDs and scatters the
# slack, so the IDs never sit on neighbouring seconds and their distances stay
# uneven. No reader can tell that they came from one batch.
#
# The wait is the point. The script spends the time, and it does not return
# until the clock passes its last ID. So the next run can only read later
# seconds, and two runs, one after the other, can never pick the same ID.

set -eu

readonly WINDOW=10   # Largest wait for a batch, in seconds.
readonly MIN_GAP=2   # Smallest distance between two IDs, in seconds.
readonly MAX_COUNT=5 # Largest batch. MIN_GAP * (MAX_COUNT - 1) must fit WINDOW.

count="${1:-1}"

case "$count" in
    '' | *[!0-9]*)
        echo "error-id.sh: count must be a positive whole number, got '$count'" >&2
        exit 2
        ;;
esac

if [ "$count" -lt 1 ] || [ "$count" -gt "$MAX_COUNT" ]; then
    echo "error-id.sh: count must be between 1 and $MAX_COUNT, got '$count'" >&2
    exit 2
fi

# Give every gap the minimum, then hand out the leftover seconds one at a time
# to a gap picked at random. The gaps end up uneven but never below MIN_GAP,
# and they always total WINDOW or less.
steps=$((count - 1))
gaps=()
step=0
while [ "$step" -lt "$steps" ]; do
    gaps+=("$MIN_GAP")
    step=$((step + 1))
done

slack=0
if [ "$steps" -gt 0 ]; then
    slack=$((WINDOW - MIN_GAP * steps))
fi
while [ "$slack" -gt 0 ]; do
    pick=$((RANDOM % steps))
    gaps[$pick]=$((${gaps[$pick]} + 1))
    slack=$((slack - 1))
done

# Read the clock now, then once more after each gap, and print what it says.
last=$(date +%s)
echo "$last"
for gap in ${gaps[@]+"${gaps[@]}"}; do
    target=$((last + gap))
    while [ "$(date +%s)" -lt "$target" ]; do
        sleep 0.2
    done
    last=$(date +%s)
    echo "$last"
done

# Hold until the clock leaves the last ID behind. Without this the next run
# could start in the same second and read the same ID.
while [ "$(date +%s)" -le "$last" ]; do
    sleep 0.2
done
