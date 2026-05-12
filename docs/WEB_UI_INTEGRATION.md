# VDIAgent Web UI 集成指南

本指南介绍如何将 VDIAgent 的 Web 聊天界面集成到您的现有系统中。

## 1. 认证机制 (JWT)

Web UI 不维护独立的账户系统，而是通过 **JWT 身份透传** 来识别用户。您的主系统需要为当前登录用户生成一个 JWT Token。

### JWT Payload 结构
```json
{
  "user_id": "your_user_unique_id",
  "exp": 1712736000 // 过期时间戳
}
```

### 生成 Token (Python 示例)
```python
import jwt
import datetime

# 必须与 VDIAgent 环境变量中的 JWT_SECRET 一致
SECRET = "vdi-secret-key" 

def generate_vdi_token(user_id):
    payload = {
        "user_id": user_id,
        "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=24)
    }
    return jwt.encode(payload, SECRET, algorithm="HS256")
```

---

## 2. 集成方式

### 方式 A：使用 Iframe 嵌入 (最简单)
适用于任何 Web 系统。通过 URL 参数传递 Token。

```html
<!-- 全屏管理模式 -->
<iframe 
  src="https://vdi-agent-api.com/web/portal?token=YOUR_JWT_TOKEN" 
  style="width: 100%; height: 600px; border: none;"
></iframe>

<!-- 悬浮挂件模式 -->
<iframe 
  src="https://vdi-agent-api.com/web/widget?token=YOUR_JWT_TOKEN" 
  style="position: fixed; bottom: 20px; right: 20px; width: 400px; height: 500px; border: none; z-index: 999;"
></iframe>
```

### 方式 B：React 组件集成 (原生体验)
如果您使用 React 开发主系统，可以直接引入我们的组件。

```tsx
import { ChatPortal } from './vdiagent/web/src/components/ChatPortal';

function MyDashboard() {
  const vdiToken = useGetToken(); // 从您的后端获取

  return (
    <div className="dashboard">
      <h1>VDI 管理后台</h1>
      <ChatPortal token={vdiToken} />
    </div>
  );
}
```

---

## 3. 后端配置要求

确保 VDIAgent 服务的环境变量已正确配置：

| 变量名 | 说明 | 示例 |
| :--- | :--- | :--- |
| `JWT_SECRET` | 用于签名校验的密钥 | `your-secure-secret` |
| `CORS_ORIGINS` | 允许跨域访问的父系统域名 | `https://your-admin-panel.com` |

---

## 4. 开发与预览

1. **编译前端**:
   ```bash
   cd src/vdiagent/web
   npm install
   npm run build # 结果将输出到 dist 目录
   ```

2. **访问地址**:
   - 独立门户: `http://localhost:8000/web/`
   - API 接口: `http://localhost:8000/api/v1/sessions`
