#!/bin/sh
# Role A, H4 — full campaign: 2 modes x 3 loads x 3 repetitions, run one after the other.
#   su root -c "sh h4_campaign.sh [SECONDS]"     (default 300 s per run: about 95 min in total)
# Keep the board EMPTY and the lighting steady for the whole campaign.
# The two modes alternate inside each repetition, so slow drifts (light, temperature)
# affect both the same way. Progress goes to the screen and to h4_campaign.log.
# At the end, all files go to h4_results/ and h4_table.py prints the summary table.

SECS=${1:-300}
cd "$(dirname "$0")" || exit 1
LOG=h4_campaign.log
echo "H4 campaign started $(date), $SECS s per run" | tee "$LOG"

n=0
for REP in 1 2 3; do
    for LOAD in 1 2 3; do
        for MODE in none iso; do
            n=$((n + 1))
            # make sure nothing from a previous run is still holding the camera or the port
            slay car_counter cpu_load > /dev/null 2>&1
            pidin ar | grep "pi_link.py" | grep -v grep | while read pid rest; do kill -KILL "$pid" 2>/dev/null; done
            sleep 2
            echo "--- run $n/18: mode $MODE, load $LOAD, rep $REP ($(date +%H:%M:%S))" | tee -a "$LOG"
            sh h4_run.sh "$MODE" "$LOAD" "$SECS" "$REP" 2>&1 | grep -e "^==" -e sd_ms -e max_dev_ms -e within_10ms -e stopped -e "no log" -e Error | tee -a "$LOG"
        done
    done
done

mkdir -p h4_results
mv h4_none_L* h4_iso_L* h4_results/ 2>/dev/null
cp h4_summary.csv "$LOG" h4_results/ 2>/dev/null
echo "Campaign finished $(date). Files in h4_results/" | tee -a h4_results/"$LOG"
python3 h4_table.py h4_results/h4_summary.csv | tee -a h4_results/"$LOG"
