# 关系卡数据规范

## 原则

把关系卡视为写作偏好摘要，不要把它变成人物档案。只保存能持续改善书信质量、且用户明确确认的信息。使用代称作为界面标识，使用哈希作为文件名。

## 允许字段

```json
{
  "relationship_type": "朋友",
  "address_terms": ["阿岚"],
  "closeness": "亲密但平时很少煽情",
  "power_dynamic": "平等",
  "voice_preferences": {
    "tone": ["自然", "克制", "有一点冷幽默"],
    "sentence_style": "短句为主，不使用连续排比",
    "common_phrases": ["回头见"],
    "avoid": ["亲爱的", "永远永远", "小作文腔"]
  },
  "shared_memories": [
    {
      "summary": "毕业前一起在空教室收拾社团材料",
      "sensitivity": "low",
      "confirmed": true
    }
  ],
  "boundaries": ["不写对方没有答应过的未来计划"],
  "literary_preferences": {
    "themes": ["日常细节", "留白"],
    "avoid": ["直接堆砌古诗词"]
  },
  "notes": ["结尾不要要求回复"]
}
```

脚本会补充 `schema_version`、不可读的 `card_id`、`alias`、`created_at` 和 `updated_at`。不要让用户手工提供这些系统字段。

## 字段约束

| 字段 | 类型 | 约束 |
|---|---|---|
| `relationship_type` | string | 使用关系类别，不写单位、职位全称和真实身份组合 |
| `address_terms` | string[] | 最多 8 个；优先昵称或代称 |
| `closeness` | string | 不超过 200 字；描述互动距离，不做心理诊断 |
| `power_dynamic` | string | 如平等、长辈、老师、上级；不记录组织秘密 |
| `voice_preferences` | object | 只记录可观察的表达特征 |
| `shared_memories` | object[] | 最多 20 条；每条必须 `confirmed: true`，只允许 low 或 moderate |
| `boundaries` | string[] | 对方禁区、压力边界和用户不愿表达的内容 |
| `literary_preferences` | object | 记录主题和避免项，不记录受版权保护的长文本 |
| `notes` | string[] | 只放其他低敏写作规则 |

## 禁止字段

不要增加或变相保存：

- 真实姓名、生日、手机号、邮箱、身份证件、详细地址；
- 原始聊天、完整旧信、照片、音视频或云端链接；
- 账号、密码、验证码、API 凭证；
- 健康、财务、性经历、政治、宗教等敏感画像；
- 未经证实的性格判断；
- 对方不知情或没有同意披露的秘密；
- 为“以后可能有用”而收集的额外信息。

## 更新规则

- 把用户的明确修改视为最高优先级证据。
- 保存新版本前展示发生变化的字段。
- 不把“这次想写得浪漫一点”永久推断为长期偏好。
- 记忆过时或关系变化时，先询问是否更新，不自动改写历史。
- 不在不同对象的关系卡之间复制记忆或称呼。

## 存储边界

`relationship_card.py` 只提供最小化本地 JSON、哈希文件名、权限收紧和删除操作，不提供静态加密。若用户需要高安全等级：

1. 不保存高敏信息；
2. 将数据目录放在用户控制的加密磁盘或企业存储；
3. 使用操作系统钥匙串或经审计的成熟加密工具；
4. 不把密钥写入聊天、脚本参数、仓库或关系卡。
