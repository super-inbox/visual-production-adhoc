# 换装与换装后优化

[开衫 S01 实测](../daily_reports/2026-12-20/report.md) · [任务清单](../daily_reports/2026-12-20/cardigan-e2e/tasks.json) · [逐步结果](../daily_reports/2026-12-20/cardigan-e2e/)

在仓库根目录执行。依赖 Python 3.9+、Pillow 10.1+ 和 NumPy。请保留日报中的原图目录。

## 离线验收

```sh
python3 production/pipeline.py audit daily_reports/2026-12-20/cardigan-e2e
python3 -m unittest discover -s production
```

打开结果目录的 inspection.html，逐步放大对照、填写判定和备注，导出 JSON 保存。页面内嵌原图，可单独发送。离线验收重新生成 audit.json 和页面，不调用模型。测试覆盖完整回放、图片损坏、改题或漏题、海报照片框错位。

## 从原图出题并重新生成

```sh
python3 production/pipeline.py prepare /tmp/cardigan-run --spec production/cardigan.json
python3 production/pipeline.py run /tmp/cardigan-run --through tryon
python3 production/pipeline.py run /tmp/cardigan-run
python3 production/pipeline.py audit /tmp/cardigan-run
```

用新目录出题。在线 run 需要环境变量 GEMINI_API_KEY，会把输入图发送给 Google，完整执行通常产生三次计费请求。可省略带 --through 的命令直接全跑。重入会核对任务、输入和输出哈希，复用已完成步骤。改题后请新建目录，重新生成的画面可能不同。

| 环节 | 代码与行为 |
|---|---|
| 出题 | [cardigan.json](cardigan.json) 指定相对配置文件的素材路径、指令、保留项和海报文案。[prepare](pipeline.py) 按 CHAIN 展开为 A 换装和 B 光影、背景、海报。换品类时同步修改 CHAIN 中的验收目标和版式色卡 |
| 做题 | [process](pipeline.py) 先送人物和商品，再依次只送上一步成图。每步保存图像、绑定信息、耗时与用量。[layout](layout.py) 将照片原尺寸贴入画布。字体随系统变化，空间不足时需调整画布 |
| 验收 | [audit](inspection.py) 检查尺寸、宽高比偏差小于 1%、非原样输出、修图网格和海报照片像素。技术失败返回非零状态。通过后仍需在[验收页](sheet.html)判断商品、身份和审美 |

当前为固定顺序的开衫基线。保留项用于展示和人工复核，模型实际收到的约束由各步指令写明。自动选图、主体分割、语义评分、返修回滚尚待实现。
