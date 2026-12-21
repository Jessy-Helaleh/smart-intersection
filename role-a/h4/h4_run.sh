#!/bin/sh
# Role A, H4 — one jitter measurement on the Pi (QNX 8). Run from ~ on the Pi.
#
#   sh h4_run.sh MODE LOAD [SECONDS] [REP]
#     MODE    none  = everything at the default priority, on any core (no isolation)
#             iso   = QNX 8 isolation: heartbeat (pi_link) at priority 40 FIFO on core 0;
#                     inference sporadic, max 60 ms CPU per 100 ms: car_counter on core 1,
#                     load threads split over cores 2 and 3 (QNX 8 accepts one core per `on -C`,
#                     not a set like -R 14; it has no adaptive partitioning). The programs set
#                     sporadic scheduling themselves from $SPORADIC, because `on -p ...s:...`
#                     refuses every valid budget on this image.
#     LOAD    1 = car_counter only, 2 = + 2 busy threads, 3 = + 4 busy threads (saturating)
#     SECONDS length of the run (default 300 = 5 min)
#     REP     repetition number, used in the file names (default 1)
#
# Core pinning needs root on QNX 8 (as qnxuser: "Permission denied"), so run it as root:
#   su root -c "sh h4_run.sh iso 3 300 1"     (root password: root)
# Keep the board EMPTY when it starts (car_counter learns the background), then leave it.
# Writes h4_MODE_LLOAD_rREP.csv and appends its statistics to h4_summary.csv.

MODE=${1:?usage: sh h4_run.sh none|iso 1|2|3 [seconds] [rep]}
LOAD=${2:?usage: sh h4_run.sh none|iso 1|2|3 [seconds] [rep]}
SECS=${3:-300}
REP=${4:-1}
cd "$(dirname "$0")" || exit 1

case $LOAD in
    1) THREADS=0 ;;
    2) THREADS=2 ;;
    3) THREADS=4 ;;
    *) echo "LOAD must be 1, 2 or 3"; exit 1 ;;
esac
case $MODE in
    none) HB="on -p 10r"
          INF="on -p 10r"; LOADA="on -p 10r"; LOADB="on -p 10r"
          SP="" ;;
    iso)  HB="on -p 40f -C 0"
          INF="on -C 1"; LOADA="on -C 2"; LOADB="on -C 3"
          SP="10:5:100:60" ;;
    *)    echo "MODE must be none or iso"; exit 1 ;;
esac

NAME="h4_${MODE}_L${LOAD}_r${REP}"
echo "== $NAME: $SECS s, mode $MODE, load $LOAD ($THREADS busy threads + car_counter) =="

SPORADIC="$SP" $INF ./car_counter -z zones.txt -T 20 > "$NAME.car_counter.log" 2>&1 &
CC=$!
LD=""
cleanup() { kill $CC 2>/dev/null; [ -n "$LD" ] && kill $LD 2>/dev/null; }
trap 'cleanup; exit 1' INT TERM

i=0
while ! grep -q "Background learned" "$NAME.car_counter.log" 2>/dev/null; do
    sleep 1; i=$((i + 1))
    if ! kill -0 $CC 2>/dev/null; then echo "car_counter stopped:"; cat "$NAME.car_counter.log"; cleanup; exit 1; fi
    [ $i -ge 60 ] && { echo "car_counter did not learn the background in 60 s"; cleanup; exit 1; }
done
# start the artificial load only once car_counter has learned the empty board
if [ "$THREADS" -gt 0 ]; then
    HALF=$((THREADS / 2))
    SPORADIC="$SP" $LOADA ./cpu_load "$HALF" > "$NAME.cpu_load.log" 2>&1 &
    LD="$!"
    SPORADIC="$SP" $LOADB ./cpu_load "$((THREADS - HALF))" >> "$NAME.cpu_load.log" 2>&1 &
    LD="$LD $!"
    sleep 2
fi
grep -i sporadic "$NAME.car_counter.log" "$NAME.cpu_load.log" 2>/dev/null
echo "car_counter running; measuring for $SECS s..."

$HB python3 pi_link.py --dry-run --log "$NAME.csv" > "$NAME.pi_link.log" 2>&1 &
PL=$!
sleep "$SECS"
# background jobs of a script ignore SIGINT, so stop pi_link with SIGTERM (it exits cleanly)
kill -TERM $PL 2>/dev/null; sleep 2
kill -KILL $PL 2>/dev/null
cleanup

if [ ! -s "$NAME.csv" ]; then
    echo "pi_link wrote no log. Its output:"; cat "$NAME.pi_link.log"
    exit 1
fi
python3 jitter.py "$NAME.csv" "$NAME"
