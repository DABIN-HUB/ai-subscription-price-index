# AI 订阅价格数据库

[English](README.md)

本项目提供版本化的订阅价格格式、离线验证、按日期冻结快照及同口径历史统计。首期以[星核 AI 商城商品目录](https://www.reisun.cn/ai/products)的已记录快照为来源，不另维护一份手填价格，也不把历史标价当作实时结算价。

当前为开发分支，不代表已发布安装包或部署接口。参见[数据维护](docs/data-lifecycle.md)、[空目录示例](examples/README.md)、[贡献指南](CONTRIBUTING.md)、[安全报告](SECURITY.md)及[变更记录](CHANGELOG.md)。

## 快速开始

使用 Python 3.11 或更新版本。激活虚拟环境后，执行：

```sh
python -m pip install -r requirements.txt
python validate.py /path/to/ai-catalog.json
python validate.py /path/to/ai-catalog.json --site-dist /path/to/site/dist
```

输入是商城静态构建导出的 JSON。`/ai-catalog.json` 为计划公开路径，开发分支存在不代表已部署。提供 `--site-dist` 后同时离线验证站内详情路径和锚点；错误导致非零退出，未知库存和已过期参考价以警告说明。

## 一条记录怎么看

按 [V1 JSON Schema](schema/catalog.v1.schema.json) 读取 `dataVersion`、`items`；`{"dataVersion":1,"items":[]}` 表示空数据，不是实际商品样例。用 `id` 区分商品，不要按名称或价格自动合并。`price` 是整数最小货币单位（CNY 按分计）。`verifiedAt` 表示实际观测时间；`priceValidUntil: null` 表示有效期未知，`UNKNOWN` 库存不代表有货。第三方商城报价、官方定价和官方订阅权益是不同类型；首期数据仅覆盖商城参考价。请以商品所在地区、购买资格与交付方式为准，不要混用不同条件的条目。

## 生成快照与读取历史

```sh
python snapshot.py /path/to/ai-catalog.json YYYY-MM-DD /path/to/snapshots
python history.py /path/to/snapshots
```

`YYYY-MM-DD` 必须填写实际观测的北京时间日期，不是构建日期。工具拒绝同日重写、乱序日期和只修改时间戳的刷新；目标目录需位于支持硬链接的本地文件系统。历史仅比较最新快照中每个商品的最近同口径记录；单次观测或报价无变化不输出价格变化，原价为零不计算百分比。不得向公开数据写入未公开购买链接、商家后台信息或顾客数据。
