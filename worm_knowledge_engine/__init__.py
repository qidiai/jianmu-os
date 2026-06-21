"""
蠕虫知识引擎 v2.0 — 生物体

知识树=身体  蠕虫群=大脑  蚁群=感觉  爬虫=触角
自主循环=心跳 — 不用人戳，自己活着

模块:
  - organism          生物体: 自主循环的智能体
  - worm_swarm        蠕虫群: 激活扩散引擎(群体思维)
  - worm_brain        蠕虫大脑: 感知→思考→决策→反思
  - knowledge_tree    记忆数据库: 多级记忆+树形结构+语义检索
  - ant_crawler       蚁群爬虫: 信息素驱动+蚁后调度
  - mycelial_network  菌丝网络: TCP/UDP分布式通信
  - main              主入口: 交互/命令行/自主循环

使用:
  python -m worm_knowledge_engine              # 交互模式
  python -m worm_knowledge_engine live          # 自主循环(活着)
  python -m worm_knowledge_engine live 10       # 活10轮
  python -m worm_knowledge_engine crawl         # 爬虫模式
  python -m worm_knowledge_engine serve         # 服务节点
"""
from .organism import Organism, Goal
from .worm_swarm import WormSwarm, Worm
from .worm_brain import WormBrain
from .knowledge_tree import KnowledgeTree
from .ant_crawler import AntCrawler
from .mycelial_network import MycelialNode
from .v9v3_embed import V9v3Embedding, get_embedding_engine
from .knowledge_tree import set_embed_engine, smart_embedding
from .self_evolve import SelfEvolve, CodeChange
from .teacher import Teacher, LLMBackend, OpenAIBackend, LocalBackend, MockBackend
from .webui import OrganismWebUI
from .main import WormKnowledgeEngine, interactive_mode, main

__all__ = [
    'Organism', 'Goal',
    'WormSwarm', 'Worm',
    'WormBrain',
    'KnowledgeTree',
    'AntCrawler',
    'MycelialNode',
    'Dialogue',
    'SelfEvolve', 'CodeChange',
    'Teacher', 'LLMBackend', 'OpenAIBackend', 'LocalBackend', 'MockBackend',
    'WormKnowledgeEngine', 'interactive_mode', 'main',
]
