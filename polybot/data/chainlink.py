"""Chainlink BTC/USD on-chain aggregator rounds (Ethereum mainnet proxy) via public JSON-RPC.

NOTE: Polymarket Up/Down rules reference Chainlink's BTC/USD *Data Streams*, which update far
more often than the on-chain aggregator (0.5% deviation / 1h heartbeat). On-chain rounds are an
approximation of settlement truth, not identical to it. Treat outcomes derived here as
NOT VERIFIED against actual resolutions; cross-check with Gamma `outcomePrices` on resolved markets.
"""
from __future__ import annotations
import httpx

FEED = "0xF4030086522a5bEEa4988F8cA5B36dbC97BeE88c"  # BTC/USD proxy, Ethereum mainnet
LATEST = "0xfeaf968c"  # latestRoundData()
GET_ROUND = "0x9a6fc8f5"  # getRoundData(uint80)


def _call(rpc: str, data: str) -> str:
    body = {"jsonrpc": "2.0", "id": 1, "method": "eth_call", "params": [{"to": FEED, "data": data}, "latest"]}
    r = httpx.post(rpc, json=body, timeout=15)
    r.raise_for_status()
    return r.json()["result"]


def _decode(h: str) -> dict:
    w = [int(h[2 + i * 64: 2 + (i + 1) * 64], 16) for i in range(5)]
    ans = w[1] - (1 << 256) if w[1] >> 255 else w[1]
    return {"round_id": w[0], "price": ans / 1e8, "updated_at": w[3]}


def latest(rpc: str) -> dict:
    return _decode(_call(rpc, LATEST))


def round_data(rpc: str, round_id: int) -> dict:
    return _decode(_call(rpc, GET_ROUND + f"{round_id:064x}"))
