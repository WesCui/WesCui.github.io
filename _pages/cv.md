---
layout: default
title: 简历
section: cv
permalink: /cv/
redirect_from: [/resume]
---
<article class="reading cv">
  <div class="cv-head">
    <img src="{{ site.author.avatar }}" width="84" height="105" alt="崔文帅">
    <div><h1>崔文帅</h1><p>Go 后端开发 · AI Agent 工程</p><a href="mailto:{{ site.author.email }}">{{ site.author.email }}</a></div>
    <button type="button" class="button" id="print-cv" hidden>{% include icon.html name="print" %}打印简历</button>
  </div>
  <h2>工作经历</h2>
  <div class="role"><h3>腾讯科技（深圳）有限公司</h3><span>2026.04 — 至今</span></div>
  <p>后端开发工程师</p>
  <ul>
    <li>负责多智能体系统的服务接入，处理跨协议的事件转换、任务挂起和断线恢复。</li>
    <li>开发内容同步与审批服务，处理并发编辑、版本冲突和跨系统发布失败。</li>
  </ul>
  <h2>项目经历</h2>
  {% assign projects = site.portfolio | sort: "order" %}
  {% for project in projects %}
  <p class="cv-project"><a href="{{ project.url }}"><strong>{{ project.title }}</strong></a>{{ project.cv }}</p>
  {% endfor %}
  <h2>教育经历</h2>
  <div class="role"><h3>西北工业大学</h3><span>2024.09 — 至今</span></div>
  <p>网络空间安全学院 · 网络与信息安全硕士在读</p>
  <p>太仓智汇港学生创新基金项目负责人，结题评定为优秀。</p>
  <div class="role"><h3>河南大学</h3><span>2020.09 — 2024.06</span></div>
  <p>软件学院 · 网络工程本科</p>
  <h2>常用技术</h2>
  <p>Go、Java、Python、tRPC、Spring Boot、MySQL、Redis、Docker、Kubernetes、Google ADK、A2A、AG-UI、MCP。</p>
</article>
