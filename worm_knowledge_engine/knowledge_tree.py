"""
记忆数据库 -- 多级记忆 + 树形结构 + 语义检索
嵌入引擎: v9v3(优先) → 词袋哈希(降级)
"""
import json
import time
import math
import hashlib
import os
from pathlib import Path

SP_DIM = 128  # V9v3 pool dimension

# ============ 嵌入引擎 ============

_embed_engine = None  # 全局嵌入引擎, 需外部 set_embed_engine() 设置

def set_embed_engine(engine):
    """设置嵌入引擎(外部调用)"""
    global _embed_engine
    _embed_engine = engine

def smart_embedding(text, dim=128):
    """
    智能嵌入 — 使用已设置的嵌入引擎
    手表端默认使用 V9v3 C 库 (需先 set_embed_engine)
    """
    if _embed_engine is not None:
        vec = _embed_engine.embed(text)
        if len(vec) >= dim:
            return vec[:dim]
        return vec + [0.0] * (dim - len(vec))
    return _bag_hash_embed(text, dim)

def smart_embedding_with_pools(text):
    """
    语义嵌入 + 三池状态
    返回: {'embedding': [...], 'fast_pool': [...], 'medium_pool': [...], 'slow_pool': [...]}
    """
    if _embed_engine is not None:
        result = _embed_engine.embed_with_pools(text)
        for key in ('fast_pool', 'medium_pool', 'slow_pool'):
            v = result[key]
            if len(v) >= SP_DIM:
                result[key] = v[:SP_DIM]
            else:
                result[key] = v + [0.0] * (SP_DIM - len(v))
        return result
    # 降级: 词袋哈希 + 模拟池
    emb = _bag_hash_embed(text, SP_DIM)
    return {
        'embedding': emb,
        'fast_pool': list(emb),
        'medium_pool': [v * 0.5 for v in emb],
        'slow_pool': [v * 0.1 for v in emb],
    }

def _bag_hash_embed(text, dim=128):
    """词袋哈希嵌入 — 降级方案"""
    emb = [0.0] * dim
    words = []
    for w in text.lower().split():
        words.append(w)
    for ch in text:
        if '\u4e00' <= ch <= '\u9fff':
            words.append(ch)
    for w in words:
        h = hashlib.md5(w.encode('utf-8')).hexdigest()
        idx = int(h[:8], 16) % dim
        emb[idx] += 1.0
    norm = math.sqrt(sum(x * x for x in emb))
    if norm > 1e-9:
        emb = [x / norm for x in emb]
    return emb


def _cosine_similarity(a, b):
    """余弦相似度"""
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if norm_a < 1e-9 or norm_b < 1e-9:
        return 0.0
    return dot / (norm_a * norm_b)

# 向后兼容
cosine_similarity = _cosine_similarity
simple_embedding = smart_embedding


class KnowledgeNode:
    """记忆数据库节点 — 多级记忆"""

    def __init__(self, node_id, topic, content='', parent_id=None, depth=0):
        self.id = node_id
        self.parent_id = parent_id
        self.children_ids = []
        self.topic = topic
        self.content = content
        self.fast_pool = [0.0] * SP_DIM
        self.medium_pool = [0.0] * SP_DIM
        self.slow_pool = [0.0] * SP_DIM
        self.embedding = None
        self.depth = depth
        self.hit_count = 0
        self.is_dying = False
        self.created_at = time.time()
        self.last_accessed = time.time()

    def update_pools(self, signal, decay_fast=0.5, decay_medium=0.9, decay_slow=0.999):
        """Pool EMA update"""
        for i in range(min(len(signal), SP_DIM)):
            self.fast_pool[i] = decay_fast * self.fast_pool[i] + (1 - decay_fast) * signal[i]
            self.medium_pool[i] = decay_medium * self.medium_pool[i] + (1 - decay_medium) * signal[i]
            self.slow_pool[i] = decay_slow * self.slow_pool[i] + (1 - decay_slow) * signal[i]

    def fusion_read(self):
        """三池融合读取 — 深度加权"""
        depth_decay = 0.8 ** self.depth
        result = [0.0] * SP_DIM
        for i in range(SP_DIM):
            result[i] = (
                0.6 * self.fast_pool[i] +
                0.3 * self.medium_pool[i] +
                0.1 * self.slow_pool[i]
            ) * depth_decay
        return result

    def to_dict(self):
        return {
            'id': self.id, 'parent_id': self.parent_id,
            'children_ids': self.children_ids, 'topic': self.topic,
            'content': self.content, 'depth': self.depth,
            'hit_count': self.hit_count, 'is_dying': self.is_dying,
            'embedding': self.embedding,
            'fast_pool': self.fast_pool, 'medium_pool': self.medium_pool,
            'slow_pool': self.slow_pool,
            'created_at': self.created_at, 'last_accessed': self.last_accessed,
        }


class KnowledgeTree:
    """记忆数据库 — 树形记忆 + 语义检索"""

    def __init__(self, storage_path='data/knowledge_tree.json'):
        self.nodes = {}
        self.root = None
        self._id_counter = 0
        self.storage_path = Path(storage_path)
        self._load()

    def _gen_id(self):
        self._id_counter += 1
        return f'kn_{self._id_counter}_{int(time.time()*1000)%100000}'

    def _load(self):
        """从文件加载"""
        if not self.storage_path.exists():
            self.root = KnowledgeNode('root', '知识根节点', 'root', depth=0)
            self.nodes['root'] = self.root
            return
        try:
            data = json.loads(self.storage_path.read_text('utf-8'))
            for nd in data.get('nodes', []):
                node = KnowledgeNode(
                    nd['id'], nd['topic'], nd.get('content', ''),
                    nd.get('parent_id'), nd.get('depth', 0)
                )
                node.children_ids = nd.get('children_ids', [])
                node.hit_count = nd.get('hit_count', 0)
                node.is_dying = nd.get('is_dying', False)
                node.embedding = nd.get('embedding')
                node.fast_pool = nd.get('fast_pool', [0.0]*SP_DIM)
                node.medium_pool = nd.get('medium_pool', [0.0]*SP_DIM)
                node.slow_pool = nd.get('slow_pool', [0.0]*SP_DIM)
                self.nodes[node.id] = node
            root_id = data.get('rootId', 'root')
            self.root = self.nodes.get(root_id)
            if not self.root:
                self.root = KnowledgeNode('root', '知识根节点', 'root', depth=0)
                self.nodes['root'] = self.root
            logger_msg = f'已加载 {len(self.nodes)} 个节点'
            print(f'[KnowledgeTree] {logger_msg}')
        except Exception as e:
            print(f'[KnowledgeTree] 加载失败: {e}，创建新树')
            self.root = KnowledgeNode('root', '知识根节点', 'root', depth=0)
            self.nodes['root'] = self.root

    def save(self):
        """持久化到文件"""
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            'version': '1.0.0',
            'updatedAt': time.time(),
            'rootId': self.root.id,
            'nodes': [n.to_dict() for n in self.nodes.values()],
            'metadata': {
                'totalNodes': len(self.nodes),
                'totalHits': sum(n.hit_count for n in self.nodes.values()),
            }
        }
        self.storage_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), 'utf-8')

    def learn(self, topic, content, parent_id=None):
        """学习新知识 — 创建节点 + 语义嵌入 + v9v3池"""
        if parent_id is None:
            parent_id = self.root.id
        parent = self.nodes.get(parent_id)
        depth = (parent.depth + 1) if parent else 0

        node = KnowledgeNode(self._gen_id(), topic, content, parent_id, depth)

        # 用v9v3生成语义嵌入 + 池状态
        pools = smart_embedding_with_pools(topic + ' ' + content[:200])
        node.embedding = pools['embedding']
        node.fast_pool = pools['fast_pool']
        node.medium_pool = pools['medium_pool']
        node.slow_pool = pools['slow_pool']

        self.nodes[node.id] = node
        if parent:
            parent.children_ids.append(node.id)

        self.save()
        return node

    def recall(self, query, top_k=5):
        """检索知识 — 语义相似度 + 深度加权"""
        query_emb = smart_embedding(query)
        results = []
        for node in self.nodes.values():
            if node.id == 'root':
                continue
            node_emb = node.embedding or smart_embedding(node.topic + ' ' + node.content[:200])
            sim = _cosine_similarity(query_emb, node_emb)
            depth_weight = 1.0 / (1.0 + node.depth * 0.2)
            hit_weight = 1.0 + math.log1p(node.hit_count) * 0.1
            score = sim * depth_weight * hit_weight
            results.append({
                'node_id': node.id, 'topic': node.topic,
                'content': node.content, 'similarity': sim,
                'score': score, 'depth': node.depth,
                'hit_count': node.hit_count,
            })
        results.sort(key=lambda x: x['score'], reverse=True)
        for r in results[:top_k]:
            n = self.nodes.get(r['node_id'])
            if n:
                n.hit_count += 1
                n.last_accessed = time.time()
        self.save()
        return results[:top_k]

    def get_stats(self):
        return {
            'total_nodes': len(self.nodes),
            'total_hits': sum(n.hit_count for n in self.nodes.values()),
            'max_depth': max((n.depth for n in self.nodes.values()), default=0),
            'dying_nodes': sum(1 for n in self.nodes.values() if n.is_dying),
        }
