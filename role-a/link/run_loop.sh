#!/bin/sh
# Role A — start the whole Pi side in one command (QNX, run from ~ on the Pi).
#   sh run_loop.sh            real link to the STM32 on /dev/ser1
#   sh run_loop.sh --dry-run  no STM32: decisions shown on screen only
# Any other options are passed to pi_link.py (e.g. --fixed-cycle 30 for the H2 baseline).
# car_counter runs in the background (its output goes to car_counter.log);
# keep the board EMPTY until "Background learned" appears below.
# Stop everything with Ctrl+C.

cd "$(dirname "$0")" || exit 1

./car_counter -z zones.txt -T 20 -C > car_counter.log 2>&1 &
CC_PID=$!
trap 'kill $CC_PID 2>/dev/null; echo; echo "Stopped car_counter and pi_link."; exit 0' INT TERM

echo "car_counter started (pid $CC_PID). Keep the board EMPTY..."
i=0
while ! grep -q "Background learned" car_counter.log 2>/dev/null; do
    sleep 1
    i=$((i + 1))
    if ! kill -0 $CC_PID 2>/dev/null; then
        echo "car_counter stopped. Its output:"; cat car_counter.log; exit 1
    fi
    if [ $i -ge 30 ]; then echo "Still learning after 30 s, check car_counter.log"; fi
done
echo "Background learned. You can place the cars now."

python3 pi_link.py "$@"
kill $CC_PID 2>/dev/null
