#!/usr/bin/env python3
"""Start an isolated test Bobine backend, without mDNS publication."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

import app.network.mdns as mdns

mdns.start_mdns_responder = lambda port: None

import uvicorn

uvicorn.run("app.main:app", host="127.0.0.1", port=int(sys.argv[1]) if len(sys.argv) > 1 else 8078, log_level="warning", proxy_headers=False)
