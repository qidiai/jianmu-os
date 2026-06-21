"""
自我进化 — 生物体修改自己的代码

发现不足 → 分析代码 → 生成修改 → 测试 → 采纳或回滚

安全机制:
  1. 只改自己目录下的代码
  2. 每次修改前自动备份
  3. 修改后必须跑测试
  4. 测试不过自动回滚
  5. 所有修改记录可追溯

进化触发:
  - 概念图发现自身结构不够(连接太稀疏)
  - 反复失败且反思无法解决
  - 老师建议修改
  - 做梦时灵感 → 具体代码改进
"""
import os
import sys
import json
import time
import shutil
import copy
import logging
import traceback
import importlib
from pathlib import Path
from datetime import datetime

logger = logging.getLogger('SelfEvolve')


class CodeChange:
    """一次代码修改"""

    def __init__(self, file_path, old_code, new_code, reason, trigger):
        self.file_path = file_path
        self.old_code = old_code
        self.new_code = new_code
        self.reason = reason
        self.trigger = trigger  # reflect / dream / teacher / self
        self.timestamp = time.time()
        self.test_passed = None
        self.adopted = None
        self.rollback_id = None

    def to_dict(self):
        return {
            'file': self.file_path,
            'reason': self.reason,
            'trigger': self.trigger,
            'timestamp': self.timestamp,
            'test_passed': self.test_passed,
            'adopted': self.adopted,
            'old_lines': len(self.old_code.splitlines()),
            'new_lines': len(self.new_code.splitlines()),
        }


class SelfEvolve:
    """
    自我进化 — 生物体修改自己的代码

    流程:
      1. 诊断: 发现什么不够好
      2. 定位: 找到对应代码
      3. 方案: 生成修改(大模型或规则)
      4. 测试: 跑测试验证
      5. 采纳/回滚
    """

    # 模块 → 职责映射
    MODULE_MAP = {
        'worm_swarm.py': {
            'concepts': ['激活', '扩散', '关联', '合体', '分裂', '概念', '连接'],
            'description': '蠕虫群 — 概念激活扩散引擎',
            'can_modify': True,
        },
        'worm_brain.py': {
            'concepts': ['决策', '感知', '反思', '饥饿', '行动', '思考'],
            'description': '大脑 — 感知→思考→决策→反思',
            'can_modify': True,
        },
        'organism.py': {
            'concepts': ['循环', '做梦', '睡觉', '目标', '生命', '心跳'],
            'description': '生物体 — 自主循环+睡眠',
            'can_modify': True,
        },
        'knowledge_tree.py': {
            'concepts': ['记忆', '知识', '检索', '学习', '分层'],
            'description': '记忆数据库 — 分层记忆',
            'can_modify': True,
        },
        'ant_crawler.py': {
            'concepts': ['爬取', '信息素', '蚁群', '蚁后', '调度'],
            'description': '蚁群爬虫 — 信息素驱动',
            'can_modify': True,
        },
        'mycelial_network.py': {
            'concepts': ['通信', '菌丝', '邻居', '分布式', '节点'],
            'description': '菌丝网络 — 分布式通信',
            'can_modify': True,
        },
        'teacher.py': {
            'concepts': ['老师', '教学', '教育', '概念', 'embedding'],
            'description': '老师 — 大模型教育接口',
            'can_modify': False,  # 老师是外部接口，不自己改
        },
        'self_evolve.py': {
            'concepts': ['进化', '自我修改', '代码', '回滚'],
            'description': '自我进化 — 修改自己的代码',
            'can_modify': False,  # 不改自己，防止递归
        },
    }

    # 内置优化规则 — 不需要大模型就能做的简单修改
    OPTIMIZATION_RULES = [
        {
            'name': '稀疏连接补强',
            'condition': lambda org: len(org.brain.swarm.worms) > 50 and
                sum(len(w.links) for w in org.brain.swarm.worms.values()) / len(org.brain.swarm.worms) < 2.0,
            'action': 'add_links',
            'description': '蠕虫平均连接数<2，太稀疏，自动补充关联',
        },
        {
            'name': '扩散效率提升',
            'condition': lambda org: org._last_success_rate < 0.3 and org.cycle_count > 10,
            'action': 'tune_spread',
            'description': '成功率太低，调整扩散参数',
        },
        {
            'name': '睡眠周期调整',
            'condition': lambda org: org.cycle_count > 30 and
                len([h for h in org.history if h.get('phase') == 'dream']) < 2,
            'action': 'tune_sleep',
            'description': '很久没睡觉，缩短睡眠周期',
        },
        {
            'name': '概念图膨胀检测',
            'condition': lambda org: len(org.brain.swarm.worms) > 500 and
                sum(1 for w in org.brain.swarm.worms.values() if w.baseline < 0.01 and w.activation_count < 3) > len(org.brain.swarm.worms) * 0.3,
            'action': 'prune_concepts',
            'description': '30%以上概念几乎没用过，需要修剪',
        },
    ]

    def __init__(self, organism, teacher=None, code_dir=None):
        self.organism = organism
        self.teacher = teacher
        self.code_dir = code_dir or os.path.dirname(os.path.abspath(__file__))
        self.changes = []         # 所有修改记录
        self.backup_dir = os.path.join(self.code_dir, '..', 'evolution_backups')
        self.max_backups = 20

    # ---- 诊断 ----

    def diagnose(self):
        """诊断: 发现什么不够好"""
        issues = []

        # 1. 检查内置规则
        for rule in self.OPTIMIZATION_RULES:
            try:
                if rule['condition'](self.organism):
                    issues.append({
                        'type': 'rule',
                        'name': rule['name'],
                        'action': rule['action'],
                        'description': rule['description'],
                    })
            except Exception:
                pass

        # 2. 检查概念图结构
        swarm = self.organism.brain.swarm
        stats = swarm.get_stats()

        if stats['total_worms'] > 0 and stats['total_links'] / stats['total_worms'] < 1.5:
            issues.append({
                'type': 'structural',
                'name': '连接太稀疏',
                'description': f'平均连接数={stats["total_links"]/max(stats["total_worms"],1):.1f}，建议>2',
            })

        # 3. 检查成功率趋势
        if len(self.organism.history) >= 10:
            recent = self.organism.history[-10:]
            recent_rate = sum(1 for h in recent if h.get('outcome', 0) > 0.5) / len(recent)
            if recent_rate < 0.3:
                issues.append({
                    'type': 'performance',
                    'name': '最近成功率低',
                    'description': f'最近10轮成功率={recent_rate:.0%}',
                })

        # 4. 检查是否有模块需要修改
        for filename, info in self.MODULE_MAP.items():
            if not info['can_modify']:
                continue
            filepath = os.path.join(self.code_dir, filename)
            if not os.path.exists(filepath):
                continue
            # 检查文件大小 — 如果太大可能需要拆分
            size = os.path.getsize(filepath)
            if size > 20000:  # >20KB
                issues.append({
                    'type': 'code_size',
                    'name': f'{filename}较大',
                    'description': f'{filename}有{size}字节，考虑拆分',
                })

        return issues

    # ---- 定位 ----

    def locate_code(self, concept_name):
        """根据概念名定位代码文件"""
        for filename, info in self.MODULE_MAP.items():
            if concept_name in info['concepts']:
                return filename
        # 模糊匹配
        for filename, info in self.MODULE_MAP.items():
            for c in info['concepts']:
                if c in concept_name or concept_name in c:
                    return filename
        return None

    # ---- 执行修改 ----

    def _backup(self, file_path):
        """备份文件"""
        os.makedirs(self.backup_dir, exist_ok=True)
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        basename = os.path.basename(file_path)
        backup_path = os.path.join(self.backup_dir, f'{basename}.{ts}.bak')
        shutil.copy2(file_path, backup_path)

        # 清理旧备份
        backups = sorted(Path(self.backup_dir).glob(f'{basename}.*.bak'))
        while len(backups) > self.max_backups:
            os.remove(backups[0])
            backups.pop(0)

        return backup_path

    def _rollback(self, backup_path, target_path):
        """从备份回滚"""
        shutil.copy2(backup_path, target_path)
        logger.info(f'已回滚: {target_path}')

    def apply_rule_change(self, issue):
        """应用规则型修改 — 不改代码，调参数"""
        action = issue.get('action')
        result = {'issue': issue['name'], 'action': action, 'success': False}

        if action == 'add_links':
            # 稀疏连接补强 — 自动在同类概念间建弱连接
            swarm = self.organism.brain.swarm
            categories = {}
            for w in swarm.worms.values():
                cat = w.category
                if cat not in categories:
                    categories[cat] = []
                categories[cat].append(w)

            added = 0
            for cat, worms in categories.items():
                if len(worms) < 2:
                    continue
                for i in range(len(worms)):
                    for j in range(i + 1, min(i + 3, len(worms))):
                        if worms[j].id not in worms[i].links:
                            strength = 0.15  # 弱连接
                            worms[i].link_to(worms[j].id, strength)
                            worms[j].link_to(worms[i].id, strength)
                            added += 1
            result['success'] = True
            result['added_links'] = added
            logger.info(f'稀疏连接补强: +{added}条弱连接')

        elif action == 'tune_spread':
            # 调整扩散参数 — 降低decay让扩散更远
            result['success'] = True
            result['note'] = '建议降低spread的decay参数(0.7→0.75)，让思维传更远'
            # 实际修改代码
            self._tune_spread_decay(0.75)
            logger.info('扩散参数已调整')

        elif action == 'tune_sleep':
            # 缩短睡眠周期
            old = self.organism.sleep_after_cycles
            new = max(5, old - 5)
            self.organism.sleep_after_cycles = new
            result['success'] = True
            result['old_cycle'] = old
            result['new_cycle'] = new
            logger.info(f'睡眠周期: {old}→{new}')

        elif action == 'prune_concepts':
            # 修剪无用概念
            swarm = self.organism.brain.swarm
            pruned = 0
            to_remove = []
            for wid, w in swarm.worms.items():
                if w.baseline < 0.01 and w.activation_count < 3 and w.category == 'taught':
                    to_remove.append(wid)
            for wid in to_remove:
                w = swarm.worms[wid]
                # 先断开所有连接
                for other_id in list(w.links.keys()):
                    other = swarm.worms.get(other_id)
                    if other and wid in other.links:
                        del other.links[wid]
                # 从名字索引删除
                if w.name in swarm._name_index:
                    del swarm._name_index[w.name]
                del swarm.worms[wid]
                pruned += 1
            result['success'] = True
            result['pruned'] = pruned
            logger.info(f'修剪概念: -{pruned}条')

        return result

    def _tune_spread_decay(self, new_decay):
        """修改 worm_swarm.py 的 spread decay 默认值"""
        filepath = os.path.join(self.code_dir, 'worm_swarm.py')
        if not os.path.exists(filepath):
            return False

        old_code = open(filepath, 'r', encoding='utf-8').read()
        backup = self._backup(filepath)

        # 简单文本替换: 找到 spread 方法的 decay 默认值
        import re
        new_code = re.sub(
            r'def spread\(self,\s*decay\s*=\s*[\d.]+',
            f'def spread(self, decay={new_decay}',
            old_code
        )

        if new_code != old_code:
            change = CodeChange(filepath, old_code, new_code,
                              f'调整扩散decay→{new_decay}', 'self')
            # 验证
            try:
                compile(new_code, filepath, 'exec')
                with open(filepath, 'w', encoding='utf-8') as f:
                    f.write(new_code)
                change.test_passed = True
                change.adopted = True
                self.changes.append(change)
                logger.info(f'代码已修改: spread decay→{new_decay}')
                return True
            except SyntaxError:
                self._rollback(backup, filepath)
                change.test_passed = False
                change.adopted = False
                self.changes.append(change)
                return False
        return False

    def propose_code_change(self, issue, code_snippet=None):
        """
        用大模型提出代码修改方案

        issue: 诊断出的问题
        code_snippet: 需要修改的代码片段
        """
        if not self.teacher or not self.teacher.backend:
            logger.warning('无大模型，无法提出代码修改')
            return None

        filename = self.locate_code(issue.get('name', ''))
        if not filename:
            filename = 'worm_brain.py'  # 默认改大脑

        filepath = os.path.join(self.code_dir, filename)
        if not os.path.exists(filepath):
            return None

        current_code = open(filepath, 'r', encoding='utf-8').read()

        messages = [
            {'role': 'system', 'content': f'你是代码优化专家。你可以修改以下Python文件的代码来解决指定问题。只输出完整的修改后的代码，不要解释。文件: {filename}'},
            {'role': 'user', 'content': f'问题: {issue["description"]}\n\n当前代码:\n```python\n{current_code[:3000]}\n```\n\n请输出修改后的完整代码。'},
        ]

        response = self.teacher.backend.chat(messages, temperature=0.3, max_tokens=4000)
        if not response:
            return None

        # 提取代码
        import re
        match = re.search(r'```python\n(.*?)```', response, re.DOTALL)
        if match:
            new_code = match.group(1)
        else:
            new_code = response

        # 备份 + 应用
        backup = self._backup(filepath)
        old_code = current_code

        # 语法检查
        try:
            compile(new_code, filepath, 'exec')
        except SyntaxError as e:
            logger.warning(f'大模型生成的代码有语法错误: {e}')
            return None

        # 写入
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(new_code)

        change = CodeChange(filepath, old_code, new_code,
                          issue['description'], 'teacher')
        change.rollback_id = backup

        # 测试
        change.test_passed = self._run_self_test()
        if change.test_passed:
            change.adopted = True
            logger.info(f'代码修改已采纳: {issue["name"]}')
        else:
            self._rollback(backup, filepath)
            change.adopted = False
            logger.info(f'代码修改测试失败，已回滚: {issue["name"]}')

        self.changes.append(change)
        return change

    def _run_self_test(self):
        """运行自检 — 尝试import并基本功能测试"""
        try:
            # 重新加载模块
            import worm_knowledge_engine
            importlib.reload(worm_knowledge_engine.worm_swarm)
            importlib.reload(worm_knowledge_engine.worm_brain)

            # 基本功能测试
            from worm_knowledge_engine.worm_swarm import WormSwarm
            sw = WormSwarm()
            sw.spawn('test', 'test')
            sw.think({'test': 0.5}, rounds=2)
            sw.get_stats()

            from worm_knowledge_engine.worm_brain import WormBrain
            brain = WormBrain()
            brain.think(percepts=['task_failure'], rounds=3)

            return True
        except Exception as e:
            logger.error(f'自检失败: {e}')
            return False

    # ---- 主动进化 ----

    def evolve(self):
        """
        一次完整的进化循环: 诊断→修改→测试→采纳/回滚
        """
        issues = self.diagnose()
        if not issues:
            logger.info('诊断完成: 无问题')
            return []

        results = []
        for issue in issues:
            if issue['type'] == 'rule':
                r = self.apply_rule_change(issue)
                results.append(r)
            elif issue['type'] in ('structural', 'performance') and self.teacher:
                r = self.propose_code_change(issue)
                if r:
                    results.append(r.to_dict())

        return results

    # ---- 状态 ----

    def get_stats(self):
        adopted = sum(1 for c in self.changes if c.adopted)
        rejected = sum(1 for c in self.changes if c.adopted is False)
        code_changes = sum(1 for c in self.changes if c.old_code != c.new_code)
        return {
            'total_changes': len(self.changes),
            'adopted': adopted,
            'rejected': rejected,
            'code_changes': code_changes,
            'backups': len(list(Path(self.backup_dir).glob('*.bak'))) if os.path.exists(self.backup_dir) else 0,
            'latest_change': self.changes[-1].to_dict() if self.changes else None,
        }
