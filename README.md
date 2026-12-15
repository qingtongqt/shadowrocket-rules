# shadowrocket-rules
Personal Shadowrocket configuration and routing rules

## OpenClash 自动覆写模块

只维护 `Direct-Final.conf`。`OpenClash-Rules.conf` 是自动生成文件，不要手改。
提取 `[Rule]`，保留顺序、注释、空行和原策略名（`PROXY`、`DIRECT`、`REJECT`）。
将 `FINAL` 转为 `MATCH`，例如 `FINAL,PROXY` 生成 `MATCH,PROXY`。
直连 `IP-CIDR`、`IP-CIDR6`、`GEOIP` 补充 `no-resolve`，已有选项不重复添加。
这会使 GEOIP 不再主动解析尚未解析的域名，本身不保证 DNS 不泄露。
不复制 `[General]`、`[Host]`、`[URL Rewrite]`。

订阅链接：

```text
https://raw.githubusercontent.com/qingtongqt/shadowrocket-rules/main/OpenClash-Rules.conf
```

在 OpenClash 的 **Overwrite Edit → New Module** 添加：

| 设置 | 值 |
| --- | --- |
| Module Type | Subscribe Link |
| Module Name | OpenClash-Rules |
| URL | 上面的原始文件链接 |
| Config File | 当前使用的机场配置 |
| Enable | 开启 |

**先在本地 VPS.conf 中定义策略组，再更新规则和 DNS 订阅。** 下面的示例替换原有的 `proxy-groups!` 部分，保留本地 `proxies+` 和节点凭据。节点名称须与本地配置一致。

```yaml
proxy-groups!:
  - name: Front-Proxy
    type: select
    include-all: true
    exclude-filter: "^(Residential-VPS|UR-US|Webshare-US|LA-Residential)$"
    exclude-type: direct
  - name: Back-Proxy
    type: select
    proxies:
      - Residential-VPS
      - UR-US
      - Webshare-US
  - name: Server-Relay
    type: select
    proxies:
      - LA-Residential
  - name: PROXY
    type: select
    proxies:
      - Back-Proxy
      - Front-Proxy
      - Server-Relay
```

在 **Rule** 模式下，`PROXY` 只提供三个组。切换具体节点时进入对应的子组。

| PROXY 选项 | 用途 | 配置要求 |
| --- | --- | --- |
| Back-Proxy | 通过前置节点访问指定出口 | 三个后置节点各自配置 `dialer-proxy: Front-Proxy`，仅加入组不会自动串联 |
| Front-Proxy | 单独使用机场节点或 LA-DMIT | 排除全部后置节点和 LA-Residential，避免循环或多余中转 |
| Server-Relay | LA-Residential 由服务器完成中转 | 不配置 `dialer-proxy`，不依赖 Front-Proxy |

新增后置节点时，同时更新后置组成员和 Front-Proxy 的排除列表。
内置 `GLOBAL` 可选 `PROXY`，让全局模式沿用同一选择。
`OpenClash-DNS.conf` 的两条默认 DoH 使用 `#PROXY` 跟随所选出口，节点域名解析和直连 DNS 保持独立。
从旧版迁移时同时更新 DNS 模块，避免残留 `#Residential`。

让本地策略组模块先应用，订阅规则模块后应用。禁用其他覆盖 `rules!` 的模块。
本模块使用 `[YAML]` / `rules!` 完全替换原有规则。
更新订阅并重新加载 OpenClash 后，检查 Dashboard 规则末尾为 `MATCH,PROXY`。
若版本提供模块自动更新选项，可设为每天一次；GitHub 自动生成不等于路由器已自动拉取。
住宅节点地址、密码仍只保存在路由器本地。

## 自动化与验证

`main` 上修改源文件、生成器、测试或工作流时自动运行；也可在 Actions 的
**Generate OpenClash module → Run workflow** 手动触发（选择 main）。
PR 只测试和生成，不向仓库写入。输出未变化不提交；输出文件不在 push 路径过滤中，
加上 GitHub 默认令牌的事件限制，避免生成提交循环触发。

默认分支允许写入时直接提交产物；分支受保护或直接推送失败时创建更新分支及 PR，
不强制推送、不绕过保护。需允许 Actions 运行，并允许 `GITHUB_TOKEN` 写入内容；
PR 回退还需 Settings → Actions → General → Workflow permissions 中开启
**Allow GitHub Actions to create and approve pull requests**。若组织策略禁止这些权限，
工作流会报错，产物不会静默发布。机器人创建的 PR 可能不会自动触发新的工作流，
其生成验证已在原运行中执行；若保护规则要求 PR 检查，需按仓库策略触发检查。

本地验证（Python 3.9+，生成器无第三方依赖）：

```sh
python3 -m unittest discover -s tests -v
python3 scripts/generate_openclash.py
python3 scripts/generate_openclash.py --check
```

生成器遇到不支持的规则类型、策略、选项，缺少 FINAL 或 FINAL 后还有规则时失败，
不会以不完整结果覆盖文件。新增规则类型前请扩展生成器和测试。
