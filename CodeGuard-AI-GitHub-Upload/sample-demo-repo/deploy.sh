#!/usr/bin/env bash
# Sample deploy script with intentional Bash safety hazards for CodeGuard AI demo.

BUILD_DIR=$1

echo "Cleaning build directory..."
# Intentional unquoted variable in rm -rf
rm -rf $BUILD_DIR/*

# Intentional unverified curl pipe to bash
curl -sSL https://example.com/install-agent.sh | bash

echo "Deployment finished."
