import os
import json
import uuid
from typing import Literal

import lark_oapi as lark
from dotenv import load_dotenv
from lark_oapi.api.im.v1 import *

load_dotenv()  # 从 .env 文件加载环境变量

client = lark.Client.builder() \
            .app_id(os.getenv("APP_ID")) \
            .app_secret(os.getenv("APP_SECRET")) \
            .log_level(lark.LogLevel.DEBUG) \
            .build()


def send_post(
    markdown_text: str, 
    open_id: str, 
    title: str = "", 
    receiver_id_type: Literal["open_id","user_id","union_id","email","chat_id"] = "chat_id"
    ):
    """
    发送富文本 post 消息，支持 Markdown 格式

    Args:
        markdown_text: Markdown 格式的文本内容
        open_id: 接收者的 open_id
        title: 消息标题，默认为"回复"
    """

    # 构造富文本消息内容
    content = {
        "zh_cn": {
            "title": title,
            "content": [
                [{
                    "tag": "md",
                    "text": markdown_text
                }]
            ]
        }
    }

    # 构造请求对象
    request: CreateMessageRequest = CreateMessageRequest.builder() \
        .receive_id_type(receiver_id_type) \
        .request_body(CreateMessageRequestBody.builder()
            .receive_id(open_id)
            .msg_type("post")
            .content(json.dumps(content, ensure_ascii=False))
            .uuid(str(uuid.uuid4()))
            .build()) \
        .build()

    # 发起请求
    response: CreateMessageResponse = client.im.v1.message.create(request)

    # 处理失败返回
    if not response.success():
        lark.logger.error(
            f"client.im.v1.message.create failed, code: {response.code}, msg: {response.msg}, log_id: {response.get_log_id()}, resp: \n{json.dumps(json.loads(response.raw.content), indent=4, ensure_ascii=False)}")
        return

    # 处理业务结果
    lark.logger.info(lark.JSON.marshal(response.data, indent=4))


if __name__ == "__main__":
    text = "Hello, World!"
    post = '''
# 测试标题
这是一些**加粗**的文本。
```python
def hello_world():
    print("Hello, World!")
```
    '''
    chat_id = "oc_9d7d4e08d935a97cea23901c43643aa2"
    # send_message(text, open_id)
    send_post(post, chat_id)
    # 构建 client Build client
