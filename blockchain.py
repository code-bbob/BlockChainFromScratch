from __future__ import annotations

from dataclasses import dataclass, field
from time import perf_counter, time
from typing import Any
from urllib.parse import urlparse

from block import Block


@dataclass
class Blockchain:
    difficulty: int = 3
    chain: list[Block] = field(default_factory=list)
    pending_transactions: list[dict[str, Any]] = field(default_factory=list)
    nodes: set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        if not self.chain:
            genesis = self._create_genesis_block()
            self.chain.append(genesis)

    def _create_genesis_block(self) -> Block:
        genesis = Block(
            index=0,
            timestamp=time(),
            transactions=[],
            previous_hash="0",
        )
        genesis.hash = genesis.calculate_hash()
        return genesis

    @property
    def latest_block(self) -> Block:
        return self.chain[-1]

    def add_transaction(self, sender: str, receiver: str, amount: float) -> int:
        if not sender or not receiver:
            raise ValueError("sender and receiver are required")
        if amount <= 0:
            raise ValueError("amount must be greater than zero")

        self.pending_transactions.append(
            {
                "sender": sender,
                "receiver": receiver,
                "amount": float(amount),
            }
        )
        return self.latest_block.index + 1

    def proof_of_work(self, block: Block, difficulty: int | None = None) -> float:
        applied_difficulty = difficulty if difficulty is not None else self.difficulty
        start_time = perf_counter()
        block.mine_block(applied_difficulty)
        elapsed = perf_counter() - start_time
        return elapsed

    def add_block(self, block: Block) -> None:
        previous_block = self.latest_block

        if block.previous_hash != previous_block.hash:
            raise ValueError("invalid previous hash linkage")

        if block.hash != block.calculate_hash():
            raise ValueError("invalid block hash")

        if not block.hash.startswith("0" * self.difficulty):
            raise ValueError("invalid proof-of-work")

        self.chain.append(block)

    def mine_pending_transactions(self) -> tuple[Block | None, float | None]:
        if not self.pending_transactions:
            return None, None

        block = Block(
            index=len(self.chain),
            timestamp=time(),
            transactions=self.pending_transactions.copy(),
            previous_hash=self.latest_block.hash,
        )
        #naya block create hanxa, ani proof of work apply garda hash calculate garxa, ani block ma hash set garxa, ani block add garxa, ani pending transactions clear garxa

        mining_time = self.proof_of_work(block)
        self.add_block(block)
        self.pending_transactions.clear()
        return block, mining_time

    def register_node(self, node_url: str) -> None:
        parsed = urlparse(node_url)
        if parsed.scheme and parsed.netloc:
            normalized = f"{parsed.scheme}://{parsed.netloc}"
        elif parsed.path:
            normalized = f"http://{parsed.path}"
        else:
            raise ValueError("invalid node URL")

        self.nodes.add(normalized.rstrip("/"))

    def is_chain_valid(self, chain: list[Block] | None = None) -> bool:
        chain_to_check = chain if chain is not None else self.chain

        if not chain_to_check:
            return False

        genesis = chain_to_check[0]
        if genesis.hash != genesis.calculate_hash():
            return False
        if genesis.previous_hash != "0":
            return False

        for index in range(1, len(chain_to_check)):
            current = chain_to_check[index]
            previous = chain_to_check[index - 1]

            if current.previous_hash != previous.hash:
                return False

            if current.hash != current.calculate_hash():
                return False

            if not current.hash.startswith("0" * self.difficulty):
                return False

        return True

    def to_dict(self) -> dict[str, Any]:
        return {
            "difficulty": self.difficulty,
            "chain": [block.to_dict() for block in self.chain],
            "pending_transactions": self.pending_transactions,
            "nodes": sorted(self.nodes),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Blockchain":
        chain_data = data.get("chain", [])
        parsed_chain = [Block.from_dict(item) for item in chain_data]

        instance = cls(
            difficulty=int(data.get("difficulty", 3)),
            chain=parsed_chain,
            pending_transactions=list(data.get("pending_transactions", [])),
            nodes=set(data.get("nodes", [])),
        )

        if not instance.is_chain_valid(instance.chain):
            raise ValueError("persisted chain is invalid")

        return instance
