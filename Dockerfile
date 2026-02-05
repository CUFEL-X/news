FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /app

# 启用 uv 的编译模式
ENV UV_COMPILE_BYTECODE=1

# 复制依赖文件
COPY pyproject.toml uv.lock ./

RUN uv lock

# 同步依赖
RUN uv sync --frozen --no-install-project

# 复制项目代码
COPY . .

# 安装项目本身
RUN uv sync --frozen

CMD ["uv", "run", "main.py"]
