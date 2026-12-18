#!/bin/bash

set -euo pipefail

herdr plugin list | grep -q smart-splits-backend-herdr ||
    herdr plugin install adriankarlen/smart-splits-backend-herdr --yes
