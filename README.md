# 同你写 · Dear, We Write

> 不替你制造感情，只陪你把真心写出来。

**同你写**是一套面向私人书信与祝福的深度共笔 Skill。它像一位耐心的人类书信作者：先理解真实关系、共同记忆、表达分寸和你的说话方式，再与你一起完成一封只有这段关系才成立的信。

灵感接近电影《Her》中“替人写信”的职业设定，但这里不是替用户虚构感情，而是让 AI 成为可审阅、可追问、保护隐私的共同作者。

English name: **Dear, We Write**
Skill ID: `dear-we-write`

## 它能写什么

- 情书、周年信、异地结束或重逢信
- 给父母、长辈、兄弟姐妹的家书与祝福
- 朋友生日、留学问候、毕业与告别信
- 给老师或导师的感谢、毕业与退休文字
- 道歉、和解、慰问、悼念与鼓励
- 婚礼誓言、纪念文字，以及没有特殊节日但想联系感情的一封信

## 为什么不只是“给 Chatbot 一段指令”

普通生成常把“对象 + 场景 + 风格 + 长度”填进模板；同你写把质量控制做成一套稳定流程：

| 普通一次性生成 | 同你写 |
|---|---|
| 一开始要求很多参数 | 只从“写给谁、为什么写”开始 |
| 信息不足时容易补故事 | 用事实账本区分已确认、推断与未知 |
| 用形容词制造感动 | 优先寻找真实动作、瞬间、物件和说话习惯 |
| 风格选项决定全文 | 用户的原话与修改反馈优先于文学性 |
| 搜到名句就直接套用 | 先用原创结构卡，再按需使用可追溯公版语料 |
| 只检查通顺 | 同时检查编造、套话、情感压力、隐私与引文来源 |
| 默认得到一个“完成品” | 得到可继续共写、可解释选择的草稿 |

深度定制不是一张长表单。基础版本可以立即生成；如果用户愿意深入，Skill 每轮只问一个信息增益最高的问题，例如一个共同瞬间、一句没说出口的话，或一段用户自己的文字。

## 一次共笔怎样发生

1. 建立最小坐标：对象、契机与核心意图。
2. 立即给出不虚构事实的基础版本。
3. 用户选择“深度共笔”后，逐轮补充最关键的一点。
4. 从 25 张原创结构卡中选择合适骨架。
5. 如确有需要，从 80 条公版文学种子中检索意象或短引文。
6. 以用户声音起草，并检查事实、分寸、隐私和可发送性。
7. 根据用户修改继续共写，而不是反复随机重生成。

## 快速使用

将仓库放入支持 `SKILL.md` 的 Agent 的 Skills 目录，重新加载 Skills 后即可使用。不同宿主的安装方式可能不同；仓库本身不依赖某个特定模型。

在支持显式 Skill 调用的环境中，可以这样开始：

```text
用 $dear-we-write 写给一位在欧洲留学的朋友。我们会隔一段时间视频，
分享各自最近的生活、心境和变化；虽然相隔很远，但一直保持同频。
```

也可以直接说：

```text
给爸妈写一封新年信。过去一年他们在精神和物质上支持了我的重大决定，
我很感动，但我们家不太会直接说“我爱你”。深度共笔。
```

隐私控制示例：

```text
只用本次
隐私状态
保存关系卡
查看关系卡
忘记这件事
删除关系卡
```

## 内容资源

### 80 条文学种子

[`references/literary-seed.jsonl`](references/literary-seed.jsonl) 收录中文古典原文与英文公版原文的短句或短段。每条记录包含作者、作品、篇章、主题、适用关系、场景、语气、俗套风险、转化建议与使用警告；新增英文条目均保留来源链接。

文学库不是“金句池”。默认使用优先级是：

1. 结构启发
2. 意象转化
3. 思想呼应
4. 极少量、可追溯的短引文

不收录来源不明的网络金句、现代畅销书摘抄、电影台词、歌词或无法定位篇章的流行转述。原作公版也不代表任意中文译本公版；中文输出如翻译英文原文，应明确标为自译。

### 25 张原创结构卡

[`references/writing-structure-cards.jsonl`](references/writing-structure-cards.jsonl) 提供叙事骨架、可选追问与风险提醒，覆盖父母支持、老师影响、远距离同频、异地结束、幽默转认真、道歉和解、慰问、退休与自我书信等场景。

结构卡不包含可直接套用的“标准答案”，也不模仿在世作者。它们帮助模型决定怎样组织用户已经确认的真实材料。

离线检索示例：

```bash
python3 scripts/search_writing_structures.py \
  --query "父母 感谢 重大决定 含蓄" --limit 5

python3 scripts/search_literary_corpus.py \
  --query "父母 支持 感谢 克制" --limit 5
```

检索词必须是抽象主题，不应包含姓名、地址、学校、公司、聊天原文或具体私事。

## 隐私边界

本 Skill 的设计原则是数据最小化，而不是无法兑现的“绝对隐私”承诺。

- 默认只在当前会话共笔，不主动创建长期记忆。
- 允许使用“妈妈”“朋友 A”等代称，不主动索取真实姓名、电话或地址。
- 不主动读取聊天记录、邮件、日记、网盘或历史文件；读取前应说明范围与目的并取得同意。
- 私人材料不得被发送到外部搜索或第三方服务；文学与结构检索均可完全离线运行。
- 用户文本不会被加入公共语料、示例或评估集。
- 关系卡只有在用户明确选择后才保存，并只保留确认过的最小摘要。
- 本地关系卡脚本会限制文件权限并创建忽略规则，但不提供静态加密；高敏感内容不应保存。
- Skill 能约束自身工作流，但无法替宿主平台承诺对话不被记录。实际数据保留、训练与访问权限仍以当前平台政策为准。

详细规则见 [`references/privacy-policy.md`](references/privacy-policy.md)。

## 质量评估

项目不以“读起来很顺”作为唯一标准。单篇按以下七项评分：

- 真实性
- 关系识别度
- 用户声音
- 情感分寸
- 具体性
- 文学融合
- 可发送性

推荐将通用基线、快速共笔、深度共笔、禁用资源库、只用结构卡和完整版本匿名盲评，并额外统计编造率、引文准确率、隐私违规率与检索 `Precision@5`。

完整方案见 [`references/evaluation.md`](references/evaluation.md)。

## 仓库结构

```text
dear-we-write/
├── SKILL.md
├── agents/
│   └── openai.yaml
├── references/
│   ├── evaluation.md
│   ├── literary-corpus-guide.md
│   ├── literary-seed.jsonl
│   ├── privacy-policy.md
│   ├── relationship-card-schema.md
│   └── writing-structure-cards.jsonl
└── scripts/
    ├── audit_letter.py
    ├── privacy_guard.py
    ├── relationship_card.py
    ├── search_literary_corpus.py
    └── search_writing_structures.py
```

## 本地校验

```bash
python3 scripts/search_literary_corpus.py --validate-only
python3 scripts/search_writing_structures.py --validate-only
python3 scripts/privacy_guard.py scan --text "给朋友 A 的匿名测试文本"
python3 scripts/audit_letter.py --text "待检查的信件草稿"
```

## A short English introduction

**Dear, We Write** is a privacy-conscious co-writing Skill for deeply personal letters and blessings. It starts with minimal context, asks one high-value question at a time, separates confirmed facts from assumptions, adapts to the user's voice, and uses original writing structures plus traceable public-domain literature. Its goal is not to manufacture emotion, but to help users express what is already true.

## 版权与许可说明

文学种子保留各自来源与公版判断信息；不同司法辖区可能适用不同规则，正式出版或商业使用前请再次核对。原创结构卡、脚本与项目文档目前未附开源许可证，默认保留权利。
