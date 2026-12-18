#!/bin/bash
# Six MAPPO runs with the routine action + admission control (main and weakedge x seeds 1-3), 2 at a time.
# Resumable: rerun; finished runs are skipped (results/cap_train_one.sh).
# Launch: nohup caffeinate -i bash results/run_cap_train.sh > results/run_cap_train.log 2>&1 &
cd "$(dirname "$0")/.."
echo "[$(date '+%F %T')] start"
printf "main 1\nweakedge 1\nmain 2\nweakedge 2\nmain 3\nweakedge 3\n" | xargs -P 2 -n 2 bash results/cap_train_one.sh
echo "[$(date '+%F %T')] all done"
