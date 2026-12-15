#!/bin/bash

COUNT=6
INTERVAL=130

for ((i=1; i<=COUNT; i++)); do
    echo "Run $i of $COUNT"
    python setup_tc.py
    python run_experiment.py -tc -d --duration 120
    sleep $INTERVAL
    echo "Run $i of $COUNT"
    python run_experiment.py -tc -d --duration 120
    sleep $INTERVAL
done

python setup_tc.py --reset