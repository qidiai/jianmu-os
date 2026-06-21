"""
WebUI — 生物体的可视化界面

一个页面看到所有:
  - 跟它说话
  - 看它在想什么(思维链实时显示)
  - 看它做梦
  - 看状态(饥饿/成功率/概念数)
  - 设目标
  - 看进化记录

纯Python实现，不依赖前端框架
用 http.server + SSE(服务器推送) 实时更新
"""
import asyncio
import json
import time
import os
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from datetime import datetime


class OrganismWebUI:
    """生物体Web界面"""

    def __init__(self, organism, teacher=None, dialogue=None, evolve=None, port=8080):
        self.organism = organism
        self.teacher = teacher
        self.dialogue = dialogue
        self.evolve = evolve
        self.port = port
        self._server = None
        self._thread = None
        self._events = []  # SSE事件队列

    def _add_event(self, event_type, data):
        self._events.append({
            'type': event_type,
            'data': data,
            'time': datetime.now().isoformat(),
        })
        if len(self._events) > 100:
            self._events = self._events[-100:]

    def start(self):
        """启动Web服务器"""
        handler = _make_handler(self)
        self._server = HTTPServer(('0.0.0.0', self.port), handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self.port

    def stop(self):
        if self._server:
            self._server.shutdown()


def _make_handler(webui):
    """动态创建handler，捕获webui引用"""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path = urlparse(self.path).path

            if path == '/' or path == '/index.html':
                self._send_html()
            elif path == '/api/status':
                self._send_json(webui.organism.get_status())
            elif path == '/api/brain':
                self._send_json({
                    'active': [(n, round(a, 3)) for n, a, v, c in webui.organism.brain.swarm.get_active()[:20]],
                    'stats': webui.organism.brain.swarm.get_stats(),
                    'hunger': round(webui.organism.brain.hunger, 3),
                })
            elif path == '/api/body':
                self._send_json(webui.organism.body.get_stats())
            elif path == '/api/history':
                self._send_json(webui.organism.history[-20:])
            elif path == '/api/dreams':
                self._send_json(webui.organism.dream_log[-10:])
            elif path == '/api/events':
                self._send_json(webui._events[-20:])
            elif path == '/api/evolve':
                if webui.evolve:
                    self._send_json(webui.evolve.get_stats())
                else:
                    self._send_json({})
            else:
                self.send_error(404)

        def do_POST(self):
            path = urlparse(self.path).path
            length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(length).decode('utf-8') if length > 0 else ''

            try:
                data = json.loads(body) if body else {}
            except json.JSONDecodeError:
                data = {'text': body}

            if path == '/api/say':
                # 对话
                text = data.get('text', '')
                if webui.dialogue:
                    reply = asyncio.run(webui.dialogue.say(text))
                else:
                    reply = f'收到: {text}'
                webui._add_event('dialogue', {'user': text, 'reply': reply})
                self._send_json({'reply': reply})

            elif path == '/api/goal':
                # 设目标
                desc = data.get('text', '')
                goal = webui.organism.set_goal(desc)
                webui._add_event('goal', {'description': desc})
                self._send_json({'ok': True, 'goal': desc})

            elif path == '/api/teach':
                # 教学
                topic = data.get('text', '')
                if webui.teacher:
                    result = webui.teacher.teach(topic)
                    webui._add_event('teach', {'topic': topic, 'result': result})
                    self._send_json(result or {})
                else:
                    self._send_json({'error': 'no teacher'})

            elif path == '/api/evolve':
                # 进化
                if webui.evolve:
                    results = webui.evolve.evolve()
                    webui._add_event('evolve', {'results': results})
                    self._send_json(results)
                else:
                    self._send_json({'error': 'no evolve'})

            elif path == '/api/live':
                # 启动自主循环
                cycles = data.get('cycles', 10)
                def run_live():
                    asyncio.run(webui.organism.live(max_cycles=cycles))
                t = threading.Thread(target=run_live, daemon=True)
                t.start()
                self._send_json({'ok': True, 'cycles': cycles})

            elif path == '/api/stop':
                webui.organism.die()
                self._send_json({'ok': True})

            else:
                self.send_error(404)

        def _send_html(self):
            html = _get_html()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(html.encode('utf-8'))

        def _send_json(self, data):
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps(data, ensure_ascii=False, default=str).encode('utf-8'))

        def log_message(self, format, *args):
            pass  # 静默日志

    return Handler


def _get_html():
    """内置HTML — 单文件，不依赖外部资源"""
    return '''<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8">
<title>蠕虫知识引擎</title>
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<style>
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:system-ui,sans-serif;background:#0a0a0a;color:#e0e0e0;padding:12px;
-webkit-tap-highlight-color:transparent;-webkit-text-size-adjust:100%}
h1{color:#00ff88;margin-bottom:12px;font-size:20px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:12px;max-width:1200px}
@media(max-width:700px){.grid{grid-template-columns:1fr}#chat{grid-column:1}}
.card{background:#1a1a1a;border:1px solid #333;border-radius:8px;padding:12px}
.card{background:#1a1a1a;border:1px solid #333;border-radius:8px;padding:16px}
.card h2{color:#00cc66;font-size:16px;margin-bottom:10px}
.card h3{color:#00aa55;font-size:14px;margin:8px 0 4px}
#chat{grid-column:1/3}
#chat-log{height:300px;overflow-y:auto;background:#111;border-radius:4px;padding:10px;margin:10px 0}
.chat-msg{margin:4px 0;padding:4px 8px;border-radius:4px}
.chat-user{background:#1a3a1a;text-align:right}
.chat-bot{background:#1a2a3a}
.chat-dream{background:#2a1a2a;font-style:italic}
#input-row{display:flex;gap:8px}
#input-row input{flex:1;padding:8px;background:#222;border:1px solid #444;color:#e0e0e0;border-radius:4px;font-size:14px}
#input-row button{padding:8px 16px;background:#00aa55;color:#000;border:none;border-radius:4px;cursor:pointer;font-weight:bold}
.stat-row{display:flex;justify-content:space-between;padding:2px 0;border-bottom:1px solid #222}
.stat-val{color:#00ff88;font-family:monospace}
.concept{display:inline-block;background:#1a3a2a;padding:2px 8px;margin:2px;border-radius:3px;font-size:12px}
.concept strong{color:#00ff88}
.dream-event{padding:2px 0;color:#aa88cc;font-size:13px}
.history-item{padding:3px 0;border-bottom:1px solid #1a1a1a;font-size:13px}
.btn-row{display:flex;gap:8px;margin-top:10px;flex-wrap:wrap}
.btn-row button{padding:6px 12px;background:#333;color:#e0e0e0;border:1px solid #555;border-radius:4px;cursor:pointer;font-size:13px}
.btn-row button:hover{background:#444}
.bar{height:8px;background:#222;border-radius:4px;overflow:hidden;margin:4px 0}
.bar-fill{height:100%;border-radius:4px;transition:width 0.3s}
.bar-hunger .bar-fill{background:#ff6644}
.bar-success .bar-fill{background:#00cc66}
</style>
</head>
<body>
<h1>🧬 蠕虫知识引擎</h1>
<div class="grid">

<div id="chat" class="card">
<h2>💬 对话</h2>
<div id="chat-log"></div>
<div id="input-row">
<input id="msg-input" placeholder="说点什么..." onkeydown="if(event.key==='Enter')sendMsg()">
<button onclick="sendMsg()">发送</button>
</div>
<div class="btn-row">
<button onclick="sendCmd('/api/live','{&quot;cycles&quot;:20}')">▶ 活20轮</button>
<button onclick="sendCmd('/api/stop','{}')">⏹ 停止</button>
<button onclick="sendCmd('/api/evolve','{}')">🧬 进化</button>
</div>
</div>

<div class="card">
<h2>🧠 大脑</h2>
<div id="brain-stats"></div>
<h3>活跃概念</h3>
<div id="active-concepts"></div>
</div>

<div class="card">
<h2>💓 状态</h2>
<div id="status"></div>
</div>

<div class="card">
<h2>🌙 做梦</h2>
<div id="dreams"></div>
</div>

<div class="card">
<h2>📜 历史</h2>
<div id="history" style="max-height:200px;overflow-y:auto"></div>
</div>

<div class="card">
<h2>🧬 进化</h2>
<div id="evolve-stats"></div>
</div>

</div>

<script>
function sendMsg(){
  const input=document.getElementById('msg-input');
  const text=input.value.trim();
  if(!text)return;
  input.value='';
  addChat('user',text);
  fetch('/api/say',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text})})
    .then(r=>r.json()).then(d=>{addChat('bot',d.reply||'...');refreshAll()});
}
function sendCmd(url,body){
  fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body})
    .then(r=>r.json()).then(d=>{addChat('bot',JSON.stringify(d));refreshAll()});
}
function addChat(type,text){
  const log=document.getElementById('chat-log');
  const cls=type==='dream'?'chat-dream':type==='user'?'chat-user':'chat-bot';
  log.innerHTML+=`<div class="chat-msg ${cls}">${esc(text)}</div>`;
  log.scrollTop=log.scrollHeight;
}
function esc(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;')}
function refreshAll(){
  fetch('/api/status').then(r=>r.json()).then(d=>{
    const s=document.getElementById('status');
    s.innerHTML=`
      <div class="stat-row"><span>活着</span><span class="stat-val">${d.alive?'✓':'✗'}</span></div>
      <div class="stat-row"><span>循环</span><span class="stat-val">${d.cycle}</span></div>
      <div class="stat-row"><span>饥饿</span><span class="stat-val">${(d.hunger*100).toFixed(0)}%</span></div>
      <div class="bar bar-hunger"><div class="bar-fill" style="width:${d.hunger*100}%"></div></div>
      <div class="stat-row"><span>成功率</span><span class="stat-val">${(d.success_rate*100).toFixed(0)}%</span></div>
      <div class="bar bar-success"><div class="bar-fill" style="width:${d.success_rate*100}%"></div></div>
      <div class="stat-row"><span>知识节点</span><span class="stat-val">${d.body?.total_nodes||0}</span></div>
      <div class="stat-row"><span>蠕虫数</span><span class="stat-val">${d.brain?.swarm?.total_worms||0}</span></div>
      <div class="stat-row"><span>目标</span><span class="stat-val">${d.goals_done||0}/${d.goals_total||0}</span></div>
    `;
  });
  fetch('/api/brain').then(r=>r.json()).then(d=>{
    const bs=document.getElementById('brain-stats');
    bs.innerHTML=`
      <div class="stat-row"><span>总概念</span><span class="stat-val">${d.stats?.total_worms||0}</span></div>
      <div class="stat-row"><span>总连接</span><span class="stat-val">${d.stats?.total_links||0}</span></div>
      <div class="stat-row"><span>当前活跃</span><span class="stat-val">${d.stats?.active_now||0}</span></div>
      <div class="stat-row"><span>模式</span><span class="stat-val">${d.stats?.mode||'fused'}</span></div>
    `;
    const ac=document.getElementById('active-concepts');
    ac.innerHTML=(d.active||[]).map(([n,a])=>`<span class="concept"><strong>${n}</strong> ${a.toFixed(2)}</span>`).join('');
  });
  fetch('/api/history').then(r=>r.json()).then(d=>{
    const h=document.getElementById('history');
    h.innerHTML=d.map(x=>{
      if(x.phase==='dream')return`<div class="history-item">🌙 做梦</div>`;
      const mark=x.outcome>0.5?'✓':'✗';
      return`<div class="history-item">${mark} [${x.cycle||'?'}] ${x.decision||'?'} → ${(x.outcome||0).toFixed(2)}</div>`;
    }).join('');
  });
  fetch('/api/dreams').then(r=>r.json()).then(d=>{
    const dm=document.getElementById('dreams');
    dm.innerHTML=d.map(x=>`<div class="dream-event">${(x.events||[]).join(', ')}</div>`).join('')||'(还没做过梦)';
  });
  fetch('/api/evolve').then(r=>r.json()).then(d=>{
    const es=document.getElementById('evolve-stats');
    if(d.total_changes!==undefined){
      es.innerHTML=`
        <div class="stat-row"><span>修改次数</span><span class="stat-val">${d.total_changes}</span></div>
        <div class="stat-row"><span>采纳</span><span class="stat-val">${d.adopted}</span></div>
        <div class="stat-row"><span>回滚</span><span class="stat-val">${d.rejected}</span></div>
      `;
    }else{es.innerHTML='(未启用)'}
  });
}
setInterval(refreshAll,2000);
refreshAll();
</script>
</body>
</html>'''
