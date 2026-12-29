# 面试准备进度 · Customer Education Specialist · 虚构示例

模式 · Custom    /    剩余分钟 · 4

已准备 2 · 自行准备 0 · 待核实 0 · 未处理 0 · 已跳过 0 · 已练习 2

接下来 — 先重答 Q02，讲清楚观察到什么、自己改了什么。Q01 留作选练。

**已准备**　Q01, Q02

## 换对话时直接上传这份文件

```json
{
  "role": "Customer Education Specialist · 虚构示例",
  "mode": "Custom",
  "lang": "zh",
  "policy": "normal",
  "brief": "虚构场景。软件培训、帮助中心内容与学习效果检查。",
  "next": "先重答 Q02，讲清楚观察到什么、自己改了什么。Q01 留作选练。",
  "items": [
    {
      "id": "Q01",
      "question": "How do you know when someone can use a new tool on their own?",
      "label": "JD-based",
      "priority": "High",
      "status": "ready",
      "story": "E03",
      "cue_story": "E03",
      "facts": "E03 · During a practice session for new front desk staff, I demonstrated how to reschedule a booking. A trainee said the steps made sense. I gave her a different booking and watched without prompting. She changed the date but closed the window before saving. I asked her to reopen the booking. It still showed the old date. The screenshot in my guide cut off the Save button. I replaced it and added a final step to reopen the booking to check the date. On a second attempt she saved and verified the new date without a reminder. No team-wide results were collected.",
      "answer": "I give them a fresh task and see where they get stuck. I was training new front desk staff on how to reschedule a booking. After my demo, one trainee said the steps made sense, so I gave her a different booking and let her work through it without any hints. She changed the date, then closed the window without saving. I asked her to reopen the booking, and we could both see the old date. After I updated the guide, she tried again. This time she saved the change and checked the new date on her own. That second attempt told me much more than a yes after the demo.",
      "intent": "如何验证学员能独立操作",
      "structure": "判断标准 → 独立尝试 → 观察 → 再验证",
      "opening": "I give them a fresh task and see where they get stuck.",
      "cues": [
        "After the demo… / a different booking, no hints",
        "When she reopened it… / old date",
        "On the second try… / saved and checked on her own"
      ],
      "reminder": "讲到这位学员的第二次操作就收尾。没有团队层面的数据。",
      "evidence_ref": "E03 / S04",
      "angle": "如何验证学员能独立操作",
      "focus": "独立复做与结果验证",
      "probes": [
        {
          "id": "Q01.1",
          "question": "What would you do if she got stuck again?"
        }
      ],
      "why": "让学员独立完成另一笔改期，再检查保存结果，能说明你怎样判断对方真的会操作。",
      "evidence_versions": {
        "E03": 1
      },
      "self_check": "blocked",
      "attempts": [
        {
          "kind": "main",
          "result": "hit",
          "support": "none"
        },
        {
          "kind": "main",
          "result": "hit",
          "support": "none"
        }
      ]
    },
    {
      "id": "Q02",
      "question": "Tell me about a time you improved training materials after watching someone use them.",
      "label": "JD-based",
      "priority": "High",
      "status": "ready",
      "story": "E03",
      "cue_story": "E03",
      "facts": "E03 · During a practice session for new front desk staff, I demonstrated how to reschedule a booking. A trainee said the steps made sense. I gave her a different booking and watched without prompting. She changed the date but closed the window before saving. I asked her to reopen the booking. It still showed the old date. The screenshot in my guide cut off the Save button. I replaced it and added a final step to reopen the booking to check the date. On a second attempt she saved and verified the new date without a reminder. No team-wide results were collected.",
      "answer": "I changed a screenshot after watching a trainee miss the Save button. This was the booking exercise I mentioned. When I went back to my guide, I noticed the screenshot ended just above the Save button. If you followed the picture exactly, it looked like you were done as soon as you picked a date. I replaced it with a screenshot that showed the button and added one final check. Reopen the booking and make sure the new date is there. When the trainee tried again, she did both steps without a reminder.",
      "intent": "如何依据用户行为改进材料",
      "structure": "观察失误 → 找到缺口 → 修改 → 复查",
      "opening": "I changed a screenshot after watching a trainee miss the Save button.",
      "cues": [
        "When I checked the guide… / screenshot cut off Save",
        "I replaced it… / full button visible",
        "One last check… / reopen and verify the date"
      ],
      "reminder": "同场已经讲过背景，直接切到截图。没有证据说明截图是唯一原因。",
      "evidence_ref": "E03 / S05",
      "angle": "如何依据用户行为改进材料",
      "focus": "截图边界与新增的核对步骤",
      "probes": [
        {
          "id": "Q02.1",
          "question": "How would you check whether the new guide works for other users?"
        }
      ],
      "why": "截图遗漏了保存按钮，具体解释了你观察到什么、改了什么，以及怎样复查。",
      "evidence_versions": {
        "E03": 1
      },
      "self_check": "solid",
      "attempts": [
        {
          "kind": "main",
          "result": "miss",
          "support": "none",
          "issue": "只讲了培训过程，漏掉具体的材料改动。"
        },
        {
          "kind": "main",
          "result": "miss",
          "support": "full",
          "issue": "只讲了培训过程，漏掉具体的材料改动。"
        }
      ]
    }
  ],
  "minutes": 4,
  "events": {
    "E03": {
      "revision": 1,
      "source": "虚构示例 S04 与 S05",
      "me": "观察学员操作，换掉截图并加上重新打开预约核对日期这一步。",
      "others": "学员复练时独立完成操作。",
      "unknown": "未测量长期效果。"
    }
  }
}
```
