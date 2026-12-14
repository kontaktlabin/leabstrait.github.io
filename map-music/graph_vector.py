#!/usr/bin/env python3
"""
graph_vector.py

Graph and Vector
"""
import json
import gzip
import os
import uuid
import math
import heapq
from collections import defaultdict
from typing import List, Dict, Any, Optional, Tuple


# ---------- Vector store ----------
class VectorStore:
    def __init__(self, dim: int):
        self.dim = dim
        self.vectors: Dict[str, List[float]] = {}  # id -> vector
        self.meta: Dict[str, Dict[str, Any]] = {}  # id -> metadata
        self.norms: Dict[str, float] = {}

    def _compute_norm(self, v: List[float]) -> float:
        s = 0.0
        for x in v:
            s += x * x
        return math.sqrt(s)

    def add(
        self,
        vec: List[float],
        id: Optional[str] = None,
        meta: Optional[Dict[str, Any]] = None,
    ) -> str:
        if len(vec) != self.dim:
            raise ValueError(f"vector length {len(vec)} != store dim {self.dim}")
        if id is None:
            id = str(uuid.uuid4())
        self.vectors[id] = list(float(x) for x in vec)
        self.meta[id] = dict(meta or {})
        self.norms[id] = self._compute_norm(self.vectors[id])
        return id

    def remove(self, id: str):
        self.vectors.pop(id, None)
        self.meta.pop(id, None)
        self.norms.pop(id, None)

    def _cosine(self, v1: List[float], v2: List[float], n1: float, n2: float) -> float:
        if n1 == 0 or n2 == 0:
            return 0.0
        dot = 0.0
        for a, b in zip(v1, v2):
            dot += a * b
        return dot / (n1 * n2)

    def search(
        self, query_vec: List[float], top_k: int = 10
    ) -> List[Tuple[str, float, Dict[str, Any]]]:
        if len(query_vec) != self.dim:
            raise ValueError("query vector dimension mismatch")
        qnorm = self._compute_norm(query_vec)
        heap: List[Tuple[float, str]] = []  # min-heap of (score, id)
        for id, vec in self.vectors.items():
            score = self._cosine(query_vec, vec, qnorm, self.norms.get(id, 0.0))
            if len(heap) < top_k:
                heapq.heappush(heap, (score, id))
            else:
                if score > heap[0][0]:
                    heapq.heapreplace(heap, (score, id))
        # return sorted best-first
        results = sorted(heap, key=lambda x: -x[0])
        return [(id, score, self.meta.get(id, {})) for (score, id) in results]

    def save(self, path: str):
        data = {"dim": self.dim, "vectors": self.vectors, "meta": self.meta}
        if path.endswith(".gz"):
            with gzip.open(path, "wt", encoding="utf-8") as f:
                json.dump(data, f)
        else:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f)

    @classmethod
    def load(cls, path: str) -> "VectorStore":
        if path.endswith(".gz"):
            with gzip.open(path, "rt", encoding="utf-8") as f:
                data = json.load(f)
        else:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        vs = cls(int(data["dim"]))
        vs.vectors = {k: list(map(float, v)) for k, v in data["vectors"].items()}
        vs.meta = {k: dict(v) for k, v in data["meta"].items()}
        vs.norms = {k: vs._compute_norm(v) for k, v in vs.vectors.items()}
        return vs


# ---------- Graph store ----------
class GraphStore:
    def __init__(self):
        self.nodes: Dict[str, Dict[str, Any]] = {}  # id -> {label, type, metadata}
        self.edges: Dict[str, Dict[str, Any]] = (
            {}
        )  # edge_id -> {source, target, relation, metadata}
        self.out_index: Dict[str, List[str]] = defaultdict(
            list
        )  # source -> [edge_id,...]
        self.in_index: Dict[str, List[str]] = defaultdict(
            list
        )  # target -> [edge_id,...]

    def add_node(
        self,
        label: str,
        type_: str = "node",
        metadata: Optional[Dict[str, Any]] = None,
        id: Optional[str] = None,
    ) -> str:
        if id is None:
            id = str(uuid.uuid4())
        self.nodes[id] = {
            "id": id,
            "label": label,
            "type": type_,
            "metadata": dict(metadata or {}),
        }
        return id

    def add_edge(
        self,
        source: str,
        target: str,
        relation: str = "related_to",
        metadata: Optional[Dict[str, Any]] = None,
        id: Optional[str] = None,
    ) -> str:
        if source not in self.nodes or target not in self.nodes:
            raise KeyError("source or target node id not present")
        if id is None:
            id = str(uuid.uuid4())
        self.edges[id] = {
            "id": id,
            "source": source,
            "target": target,
            "relation": relation,
            "metadata": dict(metadata or {}),
        }
        self.out_index[source].append(id)
        self.in_index[target].append(id)
        return id

    def get_node(self, id: str) -> Optional[Dict[str, Any]]:
        return self.nodes.get(id)

    def neighbors(
        self, id: str, relation: Optional[str] = None, direction: str = "out"
    ) -> List[Dict[str, Any]]:
        result = []
        edge_ids = []
        if direction in ("out", "both"):
            edge_ids.extend(self.out_index.get(id, []))
        if direction in ("in", "both"):
            edge_ids.extend(self.in_index.get(id, []))
        for eid in edge_ids:
            e = self.edges[eid]
            if relation and e["relation"] != relation:
                continue
            other_id = e["target"] if e["source"] == id else e["source"]
            result.append(self.nodes[other_id])
        return result

    def bfs(
        self, start_id: str, depth: int = 2, relation: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        if start_id not in self.nodes:
            return []
        visited = set([start_id])
        queue = [(start_id, 0)]
        result = []
        while queue:
            node_id, d = queue.pop(0)
            if d == 0:
                pass
            if d >= depth:
                continue
            # expand out edges
            for eid in self.out_index.get(node_id, []):
                e = self.edges[eid]
                if relation and e["relation"] != relation:
                    continue
                nxt = e["target"]
                if nxt not in visited:
                    visited.add(nxt)
                    result.append(self.nodes[nxt])
                    queue.append((nxt, d + 1))
            # also consider in edges to follow undirected-style
            for eid in self.in_index.get(node_id, []):
                e = self.edges[eid]
                if relation and e["relation"] != relation:
                    continue
                nxt = e["source"]
                if nxt not in visited:
                    visited.add(nxt)
                    result.append(self.nodes[nxt])
                    queue.append((nxt, d + 1))
        return result

    def save(self, path: str):
        data = {"nodes": list(self.nodes.values()), "edges": list(self.edges.values())}
        if path.endswith(".gz"):
            with gzip.open(path, "wt", encoding="utf-8") as f:
                json.dump(data, f)
        else:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f)

    @classmethod
    def load(cls, path: str) -> "GraphStore":
        if path.endswith(".gz"):
            with gzip.open(path, "rt", encoding="utf-8") as f:
                data = json.load(f)
        else:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        g = cls()
        for n in data.get("nodes", []):
            g.nodes[n["id"]] = n
        for e in data.get("edges", []):
            g.edges[e["id"]] = e
            g.out_index[e["source"]].append(e["id"])
            g.in_index[e["target"]].append(e["id"])
        return g


# ---------- Simple embedding (replaceable) ----------
def simple_text_vector(text: str, dim: int = 128) -> List[float]:
    """
    Deterministic, dependency-free embedding:
    - character hashing into a fixed-size histogram
    - lowercased, simple tokenization by whitespace and characters
    Notes: not semantically rich; swap for a real embedder later.
    """
    vec = [0.0] * dim
    if not text:
        return vec
    text = text.lower()
    # char-level counts
    for ch in text:
        idx = ord(ch) % dim
        vec[idx] += 1.0
    # word-level bonus (hash words into vector to provide more signal)
    for w in text.split():
        h = 0
        for c in w:
            h = (h * 31 + ord(c)) & 0xFFFFFFFF
        idx = h % dim
        vec[idx] += 2.0
    # normalize (L2)
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


# ---------- Example usage (small step) ----------
def example_workflow():
    print("=== example workflow: build tiny music branch ===")
    # create stores
    vdim = 128
    vs = VectorStore(dim=vdim)
    g = GraphStore()

    # add artists
    queen_id = g.add_node(label="Queen", type_="artist")
    bowie_id = g.add_node(label="David Bowie", type_="artist")

    # album
    hotspace_id = g.add_node(label="Hot Space", type_="album")
    g.add_edge(queen_id, hotspace_id, relation="created")
    g.add_edge(bowie_id, hotspace_id, relation="created")

    # song
    up_id = g.add_node(
        label="Under Pressure", type_="song", metadata={"media_ref": "yt:xyz123"}
    )
    g.add_edge(hotspace_id, up_id, relation="contains")
    # link song artists
    g.add_edge(queen_id, up_id, relation="performed")
    g.add_edge(bowie_id, up_id, relation="performed")

    # create vector for the song (simple embed)
    v = simple_text_vector("Under Pressure Queen David Bowie")
    vec_id = vs.add(v, id=up_id, meta={"label": "Under Pressure", "type": "song"})
    print("added vector for song id:", vec_id)

    # add another song
    song2_id = g.add_node(
        label="Bohemian Rhapsody",
        type_="song",
        metadata={"media_ref": "local:/music/bohemian.mp3"},
    )
    g.add_edge(hotspace_id, song2_id, relation="contains")  # demo; real album different
    v2 = simple_text_vector("Bohemian Rhapsody Queen")
    vs.add(v2, id=song2_id, meta={"label": "Bohemian Rhapsody", "type": "song"})

    # search by text query
    qv = simple_text_vector("queen pressure")
    results = vs.search(qv, top_k=5)
    print("search results (id, score, meta):")
    for id, score, meta in results:
        print(f"  {id[:8]} score={score:.4f} label={meta.get('label')}")

    # graph exploration: neighbors and BFS
    print(
        "neighbors of album Hot Space:", [n["label"] for n in g.neighbors(hotspace_id)]
    )
    print("bfs from Queen (depth=2):", [n["label"] for n in g.bfs(queen_id, depth=2)])

    # save both stores
    vs.save("vectors.json.gz")
    g.save("graph.json.gz")
    print("saved vectors.json.gz and graph.json.gz")


if __name__ == "__main__":
    example_workflow()
