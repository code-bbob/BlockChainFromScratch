# Minimal Blockchain Node (FastAPI)

A minimal but structured blockchain implementation for undergraduate study.

## Features

- Block + Blockchain classes
- SHA-256 hashing over all block fields
- Proof-of-Work with configurable difficulty
- Pending transactions pool
- FastAPI endpoints for node operations
- Peer-node registration + longest-chain consensus
- Automatic mined-block broadcast to registered peers
- Automatic peer bootstrap from environment (`PEER_NODES`)
- Local JSON persistence and startup recovery

## Project Structure

- `block.py` – Block model and hashing
- `blockchain.py` – Core blockchain logic, PoW, validation
- `storage.py` – JSON persistence helper
- `main.py` – FastAPI node API

## Install

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run a Node

Difficulty is configurable using `DIFFICULTY`, storage file using `BLOCKCHAIN_DATA`.
Port is configurable via `uvicorn --port`.

```bash
cd /home/bibhab/finalproject
DIFFICULTY=3 BLOCKCHAIN_DATA=node1.json uvicorn main:app --host 127.0.0.1 --port 8001
```

## Run Multiple Nodes (Example)

Open separate terminals:

```bash
cd /home/bibhab/finalproject
DIFFICULTY=3 BLOCKCHAIN_DATA=node1.json uvicorn main:app --host 127.0.0.1 --port 8001
```

```bash
cd /home/bibhab/finalproject
DIFFICULTY=3 BLOCKCHAIN_DATA=node2.json uvicorn main:app --host 127.0.0.1 --port 8002
```

```bash
cd /home/bibhab/finalproject
DIFFICULTY=3 BLOCKCHAIN_DATA=node3.json uvicorn main:app --host 127.0.0.1 --port 8003
```

## Run Multiple Nodes with Docker (Recommended)

Build and start 3 nodes:

```bash
cd /home/bibhab/finalproject
docker compose up --build -d
```

Docker services are preconfigured with `PEER_NODES`, so each node auto-registers the other two on startup.

Check containers:

```bash
docker compose ps
```

Check node chains:

```bash
curl "http://127.0.0.1:8001/chain"
curl "http://127.0.0.1:8002/chain"
curl "http://127.0.0.1:8003/chain"
```

Stop and remove containers:

```bash
docker compose down
```

Reset chain data volumes:

```bash
docker compose down -v
```

## Add a Transaction

```bash
curl -X POST "http://127.0.0.1:8001/transactions" \
  -H "Content-Type: application/json" \
  -d '{"sender":"Alice","receiver":"Bob","amount":10.5}'
```

Or use the helper script:

```bash
cd /home/bibhab/finalproject
python add_transaction.py Alice Bob 10.5 --node http://127.0.0.1:8001
```

## Mine a Block

```bash
curl "http://127.0.0.1:8001/mine"
```

Or use the helper script (this mines and triggers peer broadcast automatically via `/mine`):

```bash
cd /home/bibhab/finalproject
python mine_and_broadcast.py --node http://127.0.0.1:8001
```

## Register Peers (Optional)

When using the provided Docker Compose file, this step is optional because peers auto-register at startup.

```bash
curl -X POST "http://127.0.0.1:8001/nodes/register" \
  -H "Content-Type: application/json" \
  -d '{"nodes":["http://127.0.0.1:8002","http://127.0.0.1:8003"]}'
```

Register peers on other nodes too (for two-way propagation):

```bash
curl -X POST "http://127.0.0.1:8002/nodes/register" \
  -H "Content-Type: application/json" \
  -d '{"nodes":["http://127.0.0.1:8001","http://127.0.0.1:8003"]}'

curl -X POST "http://127.0.0.1:8003/nodes/register" \
  -H "Content-Type: application/json" \
  -d '{"nodes":["http://127.0.0.1:8001","http://127.0.0.1:8002"]}'
```

When running with Docker Compose, register peers using service DNS names (`http://node1:8001`, `http://node2:8002`, `http://node3:8003`) so containers can reach each other internally.

After peer registration, mining on one node auto-broadcasts updates:
- tries `POST /blocks/receive` (single block push)
- falls back to `POST /chains/sync` (full-chain sync if peer is behind)

## Trigger Consensus

```bash
curl "http://127.0.0.1:8001/nodes/resolve"
```

## View Chain

```bash
curl "http://127.0.0.1:8001/chain"
```

## Notes

- This is an educational simulation, not production-grade cryptoeconomic security.
- Later you can layer a voting transaction schema on top of this core.
