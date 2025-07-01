# 🧰 toolbox

## 🚀 快速开始

1. 根据 [官方文档](https://docs.astral.sh/uv/getting-started/installation/) 安装 uv
2. 运行以下命令, 安装 pre-commit
   ```
   uv tool install pre-commit
   pre-commit install
   ```

3. 部署环境
   ```
   uv sync
   ```

4. 启动
   ```
   uv run uvicorn toolbox.app:app --reload
   ```
