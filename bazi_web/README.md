# 八字解读 Web 应用（极简版）

只保留最必要的文件。

## 文件

```
bazi_web/
├── app.py              # Flask 后端：排盘 + prompt 包生成 + 调用 LLM
├── llm_bridge.js       # Node 脚本：调用 LLM Agent SDK
├── package.json
└── static/
    └── index.html      # 前端表单和结果展示
```

## 启动

```bash
cd bazi_web
npm install
python app.py
```

访问 http://localhost:3001

## 说明

- 后端调用本地 `.venv/bin/python` 执行 `chart.py` 和 `generate_reading.py`。
- LLM 通过 `llm_bridge.js` 调用 Agent SDK 进行解读。
- 首次运行需要已登录对应 IDE，SDK 会复用登录态。
