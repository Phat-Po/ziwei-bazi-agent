"""极简八字解读 Web 应用。

运行：
  cd bazi_web
  npm install
  python app.py

访问：http://localhost:3001
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

ROOT = Path(__file__).parent
PROJECT_ROOT = ROOT.parent
PYTHON_BIN = str(PROJECT_ROOT / ".venv" / "bin" / "python")
if not Path(PYTHON_BIN).exists():
    PYTHON_BIN = "python3.12"

app = Flask(__name__, static_folder=str(ROOT / "static"))


def run_python(script: str, *args: str) -> tuple[str, str, int]:
    cmd = [PYTHON_BIN, str(PROJECT_ROOT / script), *args]
    result = subprocess.run(cmd, cwd=str(PROJECT_ROOT), capture_output=True, text=True, timeout=30)
    return result.stdout, result.stderr, result.returncode


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/api/bazi", methods=["POST"])
def bazi():
    data = request.json or {}
    date = data.get("date")
    time = data.get("time")
    gender = data.get("gender")

    if not date or not time or gender not in ("男", "女"):
        return jsonify({"error": "缺少必填字段"}), 400

    stdout, stderr, code = run_python("chart.py", "bazi", "--date", date, "--time", time, "--gender", gender)
    if code != 0:
        return jsonify({"error": "排盘失败", "detail": stderr or stdout}), 500

    return jsonify({"markdown": stdout})


@app.route("/api/interpret", methods=["POST"])
def interpret():
    data = request.json or {}
    date = data.get("date")
    time = data.get("time")
    gender = data.get("gender")
    question = data.get("question", "")
    topic = data.get("topic", "总体")
    target = data.get("target", "")
    use_hexagram = bool(data.get("useHexagram"))
    name = data.get("name", "匿名")

    if not date or not time or gender not in ("男", "女") or not question or not target:
        return jsonify({"error": "缺少必填字段"}), 400

    # 生成 prompt 包
    question_obj = {
        "birth": {"date": date, "time": time, "gender": gender},
        "name": name,
        "question": question,
        "topic": topic,
        "target": target,
        "use_hexagram": use_hexagram,
    }

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(question_obj, f, ensure_ascii=False, indent=2)
        question_path = f.name

    try:
        stdout, stderr, code = run_python("generate_reading.py", "--input", question_path)
        if code != 0:
            return jsonify({"error": "生成 prompt 包失败", "detail": stderr or stdout}), 500

        result = json.loads(stdout.strip())
        package = Path(result["package_path"]).read_text(encoding="utf-8")
        facts = json.loads(Path(result["facts_path"]).read_text(encoding="utf-8"))
    finally:
        try:
            os.unlink(question_path)
        except OSError:
            pass

    # 八字四柱
    bazi_stdout, _, _ = run_python("chart.py", "bazi", "--date", date, "--time", time, "--gender", gender)

    # 构造给 LLM 的完整提示
    llm_prompt = f"""## 命主信息
- 姓名：{name}
- 性别：{gender}
- 出生：{date} {time}
- 问题：{question}
- 主题：{topic}
- 目标时刻：{target}

## 八字排盘
{bazi_stdout}

## 紫微斗数 + 规则匹配 Prompt 包
{package}

## 任务
请你作为八字命理分析专家，基于以上排盘数据和盘面事实，针对问题"{question}"进行深入解读。
按 总体判断 → 详细分析 → 建议 → 不确定项 输出，每个结论标注把握程度。"""

    # 调用 LLM bridge
    node_script = str(ROOT / "llm_bridge.js")
    model = data.get("model", "glm-5.2")
    llm_result = subprocess.run(
        ["node", node_script, llm_prompt, model],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=120,
    )

    if llm_result.returncode != 0:
        return jsonify({
            "error": "AI 解读失败",
            "detail": llm_result.stderr,
            "package": package,
            "facts": facts,
        }), 500

    return jsonify({
        "interpretation": llm_result.stdout,
        "package": package,
        "facts": facts,
    })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "3001"))
    print(f"八字解读 Web 应用已启动：http://localhost:{port}")
    app.run(host="0.0.0.0", port=port, debug=True)
