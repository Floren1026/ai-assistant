"""Small OpenAI-compatible chat client; no external dependencies."""
import json
from urllib import request, error, parse

PRESETS = {
    'DeepSeek': ('https://api.deepseek.com', 'deepseek-flash'),
    'Ollama（本地）': ('http://localhost:11434/v1', ''),
    '自定义兼容 API': ('', ''),
}


def validate(config):
    url = parse.urlsplit(config['base_url'])
    if url.scheme not in ('http', 'https') or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError('请输入有效的 API 基础地址，不要包含账号、查询参数或片段。')
    if url.scheme == 'http' and url.hostname not in ('localhost', '127.0.0.1', '::1'):
        raise ValueError('远程接口必须使用 HTTPS，本机接口可以使用 HTTP。')
    if not config['model'].strip():
        raise ValueError('请输入服务商支持的模型名称。')


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def chat(config, messages):
    validate(config)
    url = config['base_url'].rstrip('/')
    if not url.endswith('/chat/completions'):
        url += '/chat/completions'
    headers = {'Content-Type': 'application/json'}
    if config.get('api_key'):
        headers['Authorization'] = 'Bearer ' + config['api_key']
    body = json.dumps({'model': config['model'], 'messages': messages, 'stream': False}).encode('utf-8')
    req = request.Request(url, data=body, headers=headers, method='POST')
    try:
        handlers = [NoRedirect()]
        if parse.urlsplit(url).hostname in ('localhost', '127.0.0.1', '::1'):
            handlers.append(request.ProxyHandler({}))
        with request.build_opener(*handlers).open(req, timeout=90) as response:
            result = json.load(response)
    except error.HTTPError as exc:
        hints = {401: '密钥无效或未填写', 403: '没有访问权限', 404: '地址或模型不存在', 429: '额度不足或请求过于频繁'}
        raise ValueError('API 请求失败（HTTP %s）：%s' % (exc.code, hints.get(exc.code, '请检查服务商状态和接口配置'))) from None
    except (error.URLError, TimeoutError, OSError):
        raise ValueError('连接失败或超时，请检查网络、API 地址及本地模型服务。') from None
    except (ValueError, UnicodeError):
        raise ValueError('接口返回了无效 JSON，请检查是否为兼容聊天接口。') from None
    try:
        content = result['choices'][0]['message']['content']
        if not isinstance(content, str) or not content.strip():
            raise ValueError()
        return content
    except (KeyError, IndexError, TypeError, ValueError):
        raise ValueError('接口未返回文本回答，请检查模型是否支持 Chat Completions。') from None
