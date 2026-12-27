# sim.sh STATUS CHARGE RUNTIME: what the simulated UPS says from now on
cat > /var/lib/upssim/new <<E
ups.status: $1
battery.charge: $2
battery.runtime: $3
ups.mfr: American Power Conversion
ups.model: Smart-UPS 700
ups.serial: SIM0001
ups.firmware: 50.14.D
TIMER 2
E
mv /var/lib/upssim/new /var/lib/upssim/ups.dev
