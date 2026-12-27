#!/bin/bash

# === Compress Client ===
# Core zip (SumoGamemode.zip) plus asset packs (SumoAssets_*.zip), see tools/assetPacks.json
echo "🔧 Compressing client..."
python3 tools/build_packs.py --out "/mnt/c/Users/Julian/Desktop/beammp_Server/windows/Resources/Client"
