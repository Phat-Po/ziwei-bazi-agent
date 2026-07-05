import { query } from '@tencent-ai/agent-sdk';

const systemPrompt = `你是一个专业的八字命理分析专家。你擅长根据用户提供的生辰八字信息，进行深入、客观、负责任的命理分析。

## 分析原则
- 客观中立：基于盘面事实分析，不绝对化、不恐吓、不画大饼
- 多角度：每个结论给出 2-3 种可能形态
- 证据导向：引用具体的十神、大运、流年信号
- 风险提示：明确指出"本盘最不支持做什么"
- 建议可执行：给出"可推进""需观察""暂缓"三类建议

## 禁止
- 绝对断言（必然发财、必然分手、必然生病等）
- 医学诊断、投资指令、法律结论
- 单一信号作为长期人生判断的唯一依据
- 信号不足时硬编结论

## 输出格式
### 总体判断（2-3 句话 + 把握程度）
### 详细分析（分主题，标注信号来源）
### 建议（适合/等等/准备）
### 不确定项`;

async function main() {
  const prompt = process.argv[2];
  const model = process.argv[3] || 'glm-5.2';
  if (!prompt) {
    console.error('Usage: node llm_bridge.js <prompt> [model]');
    process.exit(1);
  }

  try {
    const stream = query({
      prompt,
      options: {
        model,
        maxTurns: 10,
        systemPrompt,
        environment: 'internal',
        permissionMode: 'bypassPermissions',
      }
    });

    for await (const msg of stream) {
      if (msg.type === 'assistant' && msg.message.content) {
        const content = msg.message.content;
        if (typeof content === 'string') {
          process.stdout.write(content);
        } else if (Array.isArray(content)) {
          for (const block of content) {
            if (block.type === 'text') process.stdout.write(block.text);
          }
        }
      }
    }
  } catch (err) {
    console.error('ERROR:', err.message);
    process.exit(1);
  }
}

main();
