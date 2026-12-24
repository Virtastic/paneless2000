#!/bin/bash
# a real CUPS server, the real printer applet, a printer that is out of paper and then fails: t-print.sh SCALE OUTDIR
cd "$(dirname "$0")"; O=$2; ./cycle.sh $1 balloon >/dev/null; q='export CUPS_SERVER=/tmp/cups/cups.sock;'
./run.sh in 'mkdir -p ~/.cups; echo "ServerName /tmp/cups/cups.sock" > ~/.cups/client.conf'
poke() { ./run.sh in 'dbus-send --system --type=signal /com/redhat/PrinterSpooler com.redhat.PrinterSpooler.JobQueuedLocal string:x uint32:2 string:x'; sleep 2.5; }
./run.sh bg 'exec bash /tmp/k/cups.sh start' >/dev/null; sleep 2; ./run.sh in 'bash /tmp/k/cups.sh add' >/dev/null; ./run.sh bg 'exec bash /tmp/k/cups.sh applet' >/dev/null; sleep 3
./run.sh in 'touch /tmp/cups/paper'; ./run.sh in 'bash /tmp/k/cups.sh print' >/dev/null; poke; poke; ./run.sh shot $O/print-paper.png
sleep 4; ./run.sh in 'rm /tmp/cups/paper'; ./run.sh in 'bash /tmp/k/cups.sh print' >/dev/null; sleep 1; poke; poke; ./run.sh shot $O/print-err.png; ./run.sh stop
