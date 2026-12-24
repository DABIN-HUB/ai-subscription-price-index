# Contributing / 参与维护

Create small changes against `develop/price-index`. Explain the input, observed result, and version impact. Use the same Python environment for installation and checks:

```sh
python -m pip install -r requirements.txt
python -B -m unittest discover -s tests -v
```

Format changes require an explicit compatibility decision and downstream review. Snapshot changes must trace to the storefront’s public observation; do not submit duplicate retailer lists, changed timestamps without changed facts, credentials, or customer records. Use synthetic or empty inputs in public reports, and never include a live account identifier.

请基于开发分支提交小范围变更，说明实际输入、观察结果和下游版本影响。先在同一 Python 虚拟环境安装依赖并执行以上现有检查。可公开数据来源、兼容性和许可证须分别审查，仓库可见性不是授权声明。
