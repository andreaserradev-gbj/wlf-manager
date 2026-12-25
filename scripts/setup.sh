#!/bin/sh
#
# One-time setup for wlf-manager contributors.
# Activates the shared .githooks/ directory.

git config --local core.hooksPath .githooks
echo "Git hooks activated (.githooks/)"
