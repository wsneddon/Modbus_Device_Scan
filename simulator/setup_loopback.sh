#!/bin/bash
# DEPRECATED: Loopback alias is no longer needed.
# Docker now binds to 0.0.0.0, making the simulator accessible on all interfaces.
#
# Access from Mac:       localhost:502
# Access from VM:        10.211.55.2:502
#
# To remove an existing alias:  sudo ifconfig lo0 -alias 192.168.127.201

echo "NOTE: setup_loopback.sh is no longer needed."
echo "Docker binds to 0.0.0.0 — simulator is accessible on all interfaces."
echo "  Mac:  localhost:502"
echo "  VM:   10.211.55.2:502"
