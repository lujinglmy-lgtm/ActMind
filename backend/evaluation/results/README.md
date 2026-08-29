# 路由评测结果索引

本目录保存 M1 路由验收的原始 JSON 结果。

## 正式结果

- `deepseek_calibration_probe_v5.json`：DeepSeek 最终校准探测；
- `qwen_calibration_probe_v5.json`：通义千问最终校准探测；
- `shared_threshold_calibration_frozen.json`：双模型共享阈值搜索与冻结结果；
- `deepseek_locked_test_final.json`：DeepSeek 锁定测试最终结果；
- `qwen_locked_test_final.json`：通义千问锁定测试最终结果；
- `mock_calibration_baseline.json`：Mock 评测链路基线。

各轮校准的汇总指标和变化原因记录在结果文档中；本目录只保留正式基线与最终逐条结果，避免提交大量重复的中间 JSON。

人工可读方案和结论分别见：

- `docs/M1路由验收测试方案.md`
- `docs/M1路由验收测试结果.md`
