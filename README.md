# 408 考研错题收录与刷题系统

一个本地运行的 408 计算机考研错题收录与刷题网站，支持选择题自动判对错、解答题查看解析、Markdown 题干渲染、图片上传等功能。

## 技术栈

| 层级 | 技术 |
|------|------|
| 后端 | Python 3.11 / Flask |
| 数据库 | SQLite（免配置，数据文件在 `instance/exam408.db`） |
| 前端 | 原生 HTML + CSS + JavaScript（marked.js 本地化，无需联网） |
| 图片 | 本地存储于 `static/uploads/`，自动生成唯一文件名 |

## 快速启动

```powershell
cd d:\ProjectTraeAI\NotebookofIncorrect4_408
python app.py
```

服务默认运行在 **http://127.0.0.1:5007**。

首次启动会自动初始化数据库并创建四门默认科目（数据结构、计算机组成原理、操作系统、计算机网络）。

## 项目结构

```
├── app.py                  # Flask 应用入口，含所有路由与数据库定义
├── instance/
│   └── exam408.db          # SQLite 数据库（自动创建）
├── static/
│   ├── style.css           # 全局样式
│   ├── marked.min.js        # Markdown 渲染库（本地离线版）
│   └── uploads/             # 题目与解析配图（自动创建）
├── templates/
│   ├── base.html           # 基础模板（导航栏 + 页脚）
│   ├── index.html          # 刷题页面
│   ├── add.html            # 录入错题页面
│   └── stats.html          # 练习统计页面
└── README.md
```

## 功能说明

### 刷题页（`/`）

- 默认加载全部科目的随机题目
- 可按科目筛选，切换科目时自动重置去重缓存
- **选择题**：点击 A/B/C/D 选项后即刻显示对错（绿色正确/红色错误），正确答案自动高亮
- **解答题**：点击「查看解析」展开解析内容，不判断对错
- 解析区域渲染 Markdown，支持配图
- 「下一题」随机抽取不重复题目（sessionStorage 缓存最近 10 题 ID）
- 练习记录自动保存到 `practice_log` 表

### 录入页（`/add`）

- 必填项标注红色星号
- 切换「选择题/解答题」动态显示/隐藏选项录入区和答案设置区
- 勾选「真题」后展开年份和题号输入框
- 题干和解析均支持 Markdown 格式
- 支持题干配图和解析配图上传（jpg/png/gif/webp，≤5MB）
- 提交成功后自动跳转回刷题页面

### 统计页（`/stats`）

- 总题目数 / 总练习次数概览卡片
- 按科目显示题目数量、正确次数、错误次数、正确率
- 正确率带可视化进度条

## 数据库表结构

| 表名 | 说明 |
|------|------|
| `subjects` | 科目（数据结构/计算机组成原理/操作系统/计算机网络） |
| `questions` | 题目主表（科目、题型、题干、是否真题、解析等） |
| `choices` | 选择题选项（question_id → A/B/C/D） |
| `answer_key` | 选择题正确答案 |
| `practice_log` | 练习记录（题目、用户答案、对错、时间） |

## 端口说明

默认使用 **5007** 端口。若端口被占用，修改 `app.py` 末尾的 `port=5007` 为其他值即可。

## 依赖

Flask 需预先安装（本项目已安装）：

```powershell
pip install Flask
```

marked.js（约 39KB）已本地化至 `static/marked.min.js`，无需联网即可使用。
