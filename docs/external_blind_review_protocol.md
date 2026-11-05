# 外部独立盲评协议

## 目的

同模型盲评（docs/blind_review_direct_latest.json）只能证明“文本契约与直接性”，
不能证明答案真实性。需要一个人工/外部模型盲评，且评审者不知道系统、路线与过程。

## 评审对象

当前答案来自：

    outputs/20261105_150202_如何理解创造与秩序的关系.packed.json
    问题：如何理解创造与秩序的关系？

评审时必须只看到“问题 + 答案文本”，不得看到 packed、路线、App、对话记录或本文件中的系统信息。

## 评审输出

写入一个 JSON 文件，例如 review.json：

    {
      "reviewer": "评审者姓名或外部模型名",
      "independent": true,
      "blind": true,
      "answer_sha256": "<脚本会提示当前 SHA256>",
      "scores": {
        "direct_answer": 1-5,
        "falsifier_specific": 1-5,
        "residual_risks": 1-5,
        "unknowns_marked": 1-5,
        "process_not_answer": 1-5
      },
      "verdict": "一句话评语",
      "falsifier_quote": "答案中的证伪条件原文；没有则空字符串"
    }

## 导入

    python scripts/import_external_blind_review.py review.json

导入成功生成：

    docs/external_blind_review_latest.json

## 边界

- 外部模型必须与 DGTF 生成模型不同；同模型不算独立。
- 评审者可见的信息越少，独立性越高。
- 该文件不是自动生成的；没有真实评审就不要创建。
