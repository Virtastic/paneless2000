#!/bin/bash
# host side: run tools/build-so.sh in a harness (NAME) and copy the prebuilt modules into rootfs/
cd "$(dirname "$0")/.."; T=/tmp/paneless-scratch/la/t-$NAME; rm -f $T/so/*
tools/run.sh cmd 'bash /tmp/fd/tools/build-so.sh > /tmp/t/build.log 2>&1'; sleep ${1:-3}; cat $T/build.log; cp $T/so/*.so rootfs/usr/local/lib/paneless/linuxapps/
