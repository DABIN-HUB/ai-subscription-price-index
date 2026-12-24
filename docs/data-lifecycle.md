# Data lifecycle / 数据维护

1. Update and review the single storefront input using actual observations. Keep the product ID stable and distinguish observed prices, official prices, and entitlements.
2. Build the storefront static outputs. Use `validate.py` with `--site-dist` to confirm the catalog and its links. Pin the schema and consumer inputs by version or commit.
3. If the reviewed observation differs materially, use `snapshot.py` with its actual Beijing observation date. Save no duplicate or time-only snapshot. Use `history.py` without merging incompatible terms or inferring movement from a single record.
4. Publish only the allowlisted fields after approval. Invalid data is a failure; a missing validity date or unknown stock must not be promoted to current availability.

流程：维护唯一的商城源 → 静态构建 → 校验格式和路径 → 按实际观测日冻结有变化的记录 → 同口径生成历史。未发布的构件不能当成线上接口。
