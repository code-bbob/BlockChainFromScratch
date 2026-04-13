from __future__ import annotations

import logging
import os
from typing import Any

import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from block import Block
from blockchain import Blockchain
from storage import JsonStorage

# Demo instructions:
# 1) Run multiple nodes:
#    DIFFICULTY=3 BLOCKCHAIN_DATA=node1.json uvicorn main:app --host 127.0.0.1 --port 8001
#    DIFFICULTY=3 BLOCKCHAIN_DATA=node2.json uvicorn main:app --host 127.0.0.1 --port 8002
# 2) Add transactions:
#    curl -X POST "http://127.0.0.1:8001/transactions" -H "Content-Type: application/json" -d '{"sender":"A","receiver":"B","amount":5}'
# 3) Mine:
#    curl "http://127.0.0.1:8001/mine"
# 4) Register peers:
#    curl -X POST "http://127.0.0.1:8001/nodes/register" -H "Content-Type: application/json" -d '{"nodes":["http://127.0.0.1:8002"]}'
# 5) Resolve consensus:
#    curl "http://127.0.0.1:8001/nodes/resolve"


class TransactionIn(BaseModel):
    sender: str = Field(min_length=1)
    receiver: str = Field(min_length=1)
    amount: float = Field(gt=0)


class NodeRegistrationIn(BaseModel):
    nodes: list[str]


class BlockIn(BaseModel):
    index: int
    timestamp: float
    transactions: list[dict[str, Any]]
    previous_hash: str
    nonce: int
    hash: str


class ChainSyncIn(BaseModel):
    difficulty: int
    chain: list[dict[str, Any]]


DIFFICULTY = int(os.getenv("DIFFICULTY", "3"))
DATA_FILE = os.getenv("BLOCKCHAIN_DATA", "blockchain_data.json")
PEER_NODES_RAW = os.getenv("PEER_NODES", "")
SELF_NODE_URL = os.getenv("SELF_NODE_URL", "").rstrip("/")

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

storage = JsonStorage(DATA_FILE)
persisted = storage.load()

if persisted:
    try:
        blockchain = Blockchain.from_dict(persisted)
        logger.info("Loaded persisted chain from %s", DATA_FILE)
    except Exception:
        logger.warning("Persisted chain in %s is invalid; starting fresh", DATA_FILE)
        blockchain = Blockchain(difficulty=DIFFICULTY)
else:
    logger.info("No persisted chain found at %s; starting fresh", DATA_FILE)
    blockchain = Blockchain(difficulty=DIFFICULTY)

if blockchain.difficulty != DIFFICULTY:
    blockchain.difficulty = DIFFICULTY

app = FastAPI(title="Minimal Blockchain Node", version="1.0.0")


def persist_state() -> None:
    storage.save(blockchain.to_dict())


def bootstrap_nodes_from_env() -> int:
    added = 0
    for peer in [node.strip() for node in PEER_NODES_RAW.split(",") if node.strip()]:
        if SELF_NODE_URL and peer.rstrip("/") == SELF_NODE_URL:
            continue
        if peer.rstrip("/") in blockchain.nodes:
            continue
        try:
            blockchain.register_node(peer)
            added += 1
        except ValueError:
            continue

    if added > 0:
        persist_state()

    return added


@app.on_event("startup")
def auto_register_peers() -> None:
    bootstrap_nodes_from_env()


def broadcast_block_to_peers(mined_block: Block) -> dict[str, int]:
    accepted = 0
    rejected = 0
    unreachable = 0

    for node in blockchain.nodes:
        try:
            response = requests.post(
                f"{node}/blocks/receive",
                json=mined_block.to_dict(),
                timeout=5,
            )
            if response.status_code == 200:
                accepted += 1
            else:
                sync_response = requests.post(
                    f"{node}/chains/sync",
                    json={
                        "difficulty": blockchain.difficulty,
                        "chain": [block.to_dict() for block in blockchain.chain],
                    },
                    timeout=5,
                )
                if sync_response.status_code == 200:
                    accepted += 1
                else:
                    rejected += 1
        except requests.RequestException:
            unreachable += 1

    return {
        "accepted": accepted,
        "rejected": rejected,
        "unreachable": unreachable,
    }


@app.get("/chain")
def get_chain() -> dict[str, Any]:
    return {
        "length": len(blockchain.chain),
        "difficulty": blockchain.difficulty,
        "pending_transactions": len(blockchain.pending_transactions),
        "chain": [block.to_dict() for block in blockchain.chain],
        "nodes": sorted(blockchain.nodes),
    }


@app.post("/transactions")
def create_transaction(tx: TransactionIn) -> dict[str, Any]:
    index = blockchain.add_transaction(tx.sender, tx.receiver, tx.amount)
    persist_state()
    return {
        "message": f"Transaction will be added to block {index}",
        "pending_transactions": len(blockchain.pending_transactions),
    }


@app.get("/mine")
def mine() -> dict[str, Any]:
    mined_block, mining_time = blockchain.mine_pending_transactions()

    if mined_block is None or mining_time is None:
        return {"message": "No pending transactions to mine"}

    broadcast_result = broadcast_block_to_peers(mined_block)
    persist_state()
    return {
        "message": "New block mined",
        "index": mined_block.index,
        "hash": mined_block.hash,
        "nonce": mined_block.nonce,
        "previous_hash": mined_block.previous_hash,
        "transactions": mined_block.transactions,
        "mining_time_seconds": round(mining_time, 6),
        "difficulty": blockchain.difficulty,
        "broadcast": broadcast_result,
    }


@app.post("/blocks/receive")
def receive_block(block_payload: BlockIn) -> dict[str, Any]:
    incoming_block = Block.from_dict(block_payload.model_dump())

    if incoming_block.index <= blockchain.latest_block.index:
        return {
            "message": "Block already known or stale",
            "index": incoming_block.index,
        }

    try:
        blockchain.add_block(incoming_block)
        blockchain.pending_transactions = [
            transaction
            for transaction in blockchain.pending_transactions
            if transaction not in incoming_block.transactions
        ]
        persist_state()
        return {
            "message": "Block accepted",
            "index": incoming_block.index,
            "hash": incoming_block.hash,
        }
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=f"Rejected block: {error}",
        ) from error


@app.post("/chains/sync")
def sync_chain(payload: ChainSyncIn) -> dict[str, Any]:
    remote_chain = [Block.from_dict(item) for item in payload.chain]

    if len(remote_chain) <= len(blockchain.chain):
        raise HTTPException(status_code=400, detail="Received chain is not longer")

    if not blockchain.is_chain_valid(remote_chain):
        raise HTTPException(status_code=400, detail="Received chain is invalid")

    blockchain.chain = remote_chain
    blockchain.difficulty = payload.difficulty
    blockchain.pending_transactions.clear()
    persist_state()

    return {
        "message": "Chain synchronized",
        "length": len(blockchain.chain),
    }


@app.post("/nodes/register")
def register_nodes(payload: NodeRegistrationIn) -> dict[str, Any]:
    if not payload.nodes:
        raise HTTPException(status_code=400, detail="No nodes provided")

    for node in payload.nodes:
        blockchain.register_node(node)

    persist_state()
    return {
        "message": "Nodes registered",
        "total_nodes": sorted(blockchain.nodes),
    }


@app.get("/nodes/resolve")
def resolve_nodes() -> dict[str, Any]:
    longest_chain: list[Block] | None = None
    max_length = len(blockchain.chain)

    for node in blockchain.nodes:
        try:
            response = requests.get(f"{node}/chain", timeout=5)
            response.raise_for_status()
            payload = response.json()
        except requests.RequestException:
            continue

        remote_length = int(payload.get("length", 0))
        remote_chain_raw = payload.get("chain", [])
        remote_chain = [Block.from_dict(item) for item in remote_chain_raw]

        if remote_length > max_length and blockchain.is_chain_valid(remote_chain):
            max_length = remote_length
            longest_chain = remote_chain

    if longest_chain is not None:
        blockchain.chain = longest_chain
        blockchain.pending_transactions.clear()
        persist_state()
        return {
            "message": "Chain was replaced by a longer valid chain",
            "new_length": len(blockchain.chain),
            "chain": [block.to_dict() for block in blockchain.chain],
        }

    return {
        "message": "Current chain is authoritative",
        "length": len(blockchain.chain),
        "chain": [block.to_dict() for block in blockchain.chain],
    }
